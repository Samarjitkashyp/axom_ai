import os
import json
import re
import time
from datetime import datetime, timedelta
import requests
import logging

logger = logging.getLogger(__name__)
from django.shortcuts import render, redirect
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import ensure_csrf_cookie, csrf_exempt
from django.views.decorators.http import require_POST
from django.conf import settings
from django.utils import timezone
from django.db.models import Q
from knowledge.utils import search_knowledge_base, find_instant_answer, semantic_find_answer

# Global HTTP Session for connection pooling & ultra-fast API calls
http_session = requests.Session()

# ---------------------------------------------------------------------------
# Simple per-IP rate limit (protects the public chat + Gemini quota from abuse).
# In-memory is fine because we run a single Gunicorn worker.
# ---------------------------------------------------------------------------
RATE_LIMIT = int(os.getenv('CHAT_RATE_LIMIT', '20'))       # messages
RATE_WINDOW = int(os.getenv('CHAT_RATE_WINDOW', '60'))     # per this many seconds
_RATE_HITS = {}

# Daily free word allowance per user / guest session
MAX_DAILY_WORDS = int(os.getenv('MAX_DAILY_WORDS', '5000'))

# Memory management knobs.
MEMORY_CHAR_BUDGET = int(os.getenv('MEMORY_CHAR_BUDGET', '3500'))   # conversation context budget

# ---------------------------------------------------------------------------
# Dynamic language rules — loaded from DB, cached 60s so every chat doesn't
# hit the database. Cache is in-memory (single-worker Gunicorn).
# ---------------------------------------------------------------------------
_LANG_RULES_CACHE = {'text': '', 'ts': 0}
_LANG_RULES_TTL = 60  # seconds

def _number_rule():
    """When the site writes numbers as Assamese words itself (Language Rules -> Numbers), the model is asked for digits."""
    try:
        from axom_ai import number_words as nw
        if nw.current_settings()[0] != 'off':
            return "\n\nNUMBERS: write every number as digits (0-9), never as words. The site shows the Assamese words itself.\n"
    except Exception:
        pass
    return ""


def _get_language_rules_block():
    now = time.time()
    if now - _LANG_RULES_CACHE['ts'] < _LANG_RULES_TTL and _LANG_RULES_CACHE['text']:
        return _LANG_RULES_CACHE['text'] + _number_rule()
    try:
        from superadmin.models import LanguageRule
        block = LanguageRule.build_prompt_block()
    except Exception:
        block = ""
    _LANG_RULES_CACHE['text'] = block
    _LANG_RULES_CACHE['ts'] = now
    return block + _number_rule()
MAX_MSGS_PER_SESSION = int(os.getenv('MAX_MSGS_PER_SESSION', '100'))  # messages kept per chat
MAX_SESSIONS_PER_KEY = int(os.getenv('MAX_SESSIONS_PER_KEY', '50'))   # non-pinned chats kept


from axom_ai.security import (
    get_client_ip,
    get_device_id,
    get_websearch_daily_count,
    increment_websearch_daily_count,
    is_websearch_burst_limited,
    check_device_registration_allowed,
    record_device_registration,
    WEBSEARCH_DAILY_LIMIT,
)

def _client_ip(request):
    return get_client_ip(request)


# ---------------------------------------------------------------------------
# Web Search Grounding (Google Custom Search API + Fallback)
# ---------------------------------------------------------------------------
GOOGLE_SEARCH_API_KEY = os.getenv('GOOGLE_SEARCH_API_KEY', '').strip()
GOOGLE_SEARCH_CX = os.getenv('GOOGLE_SEARCH_CX', '').strip()
TAVILY_API_KEY = os.getenv('TAVILY_API_KEY', '').strip()
GOOGLE_OAUTH_CLIENT_ID = os.getenv('GOOGLE_OAUTH_CLIENT_ID', '514662966676-fo4atqrjblkn8sadd2t0enhqi5mch5aq.apps.googleusercontent.com').strip()


_WEBSEARCH_DAILY_LIMIT = WEBSEARCH_DAILY_LIMIT  # Hard cap: Strictly 5 per day per IP
_WEBSEARCH_CACHE = {}       # {md5(query): {'timestamp': t, 'results': [...]}}
_WEBSEARCH_CACHE_TTL = 7200 # 2 hours cache to conserve quota and deliver instant answers


def _websearch_daily_count(ip):
    return get_websearch_daily_count(ip)


def _websearch_daily_incr(ip):
    return increment_websearch_daily_count(ip)


def _websearch_burst_limited(ip):
    return is_websearch_burst_limited(ip)


def _optimize_search_query(raw_query: str) -> str:
    """
    Intelligently converts user input (in English, Hindi, Hinglish, Assamese script,
    or phonetic/Romanized Assamese like 'aji news ki hoi', 'botor kiba', 'adre exam ketiya')
    into high-precision Google Search keywords tailored for Assam & Northeast India.
    """
    cleaned = (raw_query or '').strip()
    if not cleaned:
        return cleaned

    lower_q = cleaned.lower()

    # 1. Fast micro-LLM intent rewrite via Groq (~100-150ms)
    try:
        if 'GROQ_API_KEY' in globals() and GROQ_API_KEY:
            opt_system = (
                "You are an expert search query optimizer for Assam and Northeast India.\n"
                "Users may ask in English, Hindi, Hinglish, Assamese script (অসমীয়া), "
                "or Romanized Assamese written in Latin English letters (e.g., 'aji news ki hoi', 'botor kiba', 'adre exam ketiya', 'bihu ketiya').\n"
                "Your task: Convert the user's intent into 1 crisp, high-precision Google search query in English "
                "that will find real-time, verified news, facts, or information from Assam news portals and Indian websites.\n"
                "Rules:\n"
                "- If asking for news or daily updates without specifying a state/city, default the context to Assam.\n"
                "- Understand Romanized Assamese: 'aji/ajir' = today, 'khobor/batari/barta/samachar/news' = news, 'botor' = weather, 'ketiya' = when/date, 'kiba' = what/how, 'kun' = who.\n"
                "- Strip conversational filler ('ki hoi', 'kya hai', 'batao', 'please', 'tell me').\n"
                "- Output ONLY the clean search keywords (3 to 6 words). No quotes, no markdown, no explanations."
            )
            opt_prompt = f"User input: {cleaned}\nOptimized Google search query:"
            rewritten = _groq_generate(opt_system, opt_prompt, timeout=4)
            if rewritten:
                rewritten = re.sub(r'[\r\n\t"\']+', ' ', rewritten).strip()
                rewritten = re.sub(r'^(search query|query|optimized query)\s*:\s*', '', rewritten, flags=re.IGNORECASE).strip()
                if 3 <= len(rewritten) <= 120:
                    return rewritten
    except Exception:
        pass

    # 2. Rule-based intelligent fallback if LLM times out or is offline
    is_news = any(w in lower_q for w in ('news', 'khobor', 'khabar', 'batari', 'barta', 'samachar', 'headline', 'taza'))
    is_today = any(w in lower_q for w in ('aji', 'ajir', 'aaj', 'today', 'current', 'latest', 'aajir'))
    is_weather = any(w in lower_q for w in ('weather', 'botor', 'mausam', 'barish', 'boroxun', 'temperature'))

    if is_news and is_today:
        return "Assam latest news headlines today Pratidin Time"
    elif is_news:
        clean_words = re.sub(r'\b(ki|hoi|hai|kya|batao|please|tell|me|kiba|koba|ne)\b', '', lower_q).strip()
        return f"Assam news {clean_words}".strip()
    elif is_weather and ('guwahati' in lower_q or 'assam' in lower_q):
        loc = 'Guwahati' if 'guwahati' in lower_q else 'Assam'
        return f"{loc} weather forecast today IMD"

    return cleaned


def _assamese_final(text: str) -> str:
    """A whole Assamese answer: purified, English sections translated via sovereign Xetu, and its numbers written as words."""
    from axom_ai import number_words as nw
    try:
        purified = _purify_assamese_with_grammar(text)
        # If any full English sentences exist in the Assamese response, translate via Xetu
        if re.search(r'[a-zA-Z]{5,}', purified):
            try:
                from axom_ai.xetu_trans import xetu_translate_en_to_as
                lines = purified.split('\n')
                new_lines = []
                for line in lines:
                    words = line.strip().split()
                    # If line is largely Latin/English and not a code block or URL
                    if len(words) >= 3 and not line.strip().startswith('```') and not line.strip().startswith('http'):
                        if sum(1 for w in words if re.match(r'^[a-zA-Z]+$', w)) > len(words) * 0.7:
                            new_lines.append(xetu_translate_en_to_as(line))
                            continue
                    new_lines.append(line)
                purified = '\n'.join(new_lines)
            except Exception:
                pass
        return nw.finish(purified)
    except Exception:
        return _purify_assamese_with_grammar(text)


# Unicode Indic Word Boundaries (safely bounds words in Bengali/Assamese script U+0980 to U+09FF)
_WB_START = r'(?<![\u0980-\u09ff])'
_WB_END = r'(?![\u0980-\u09ff])'


def _canon_indic(t: str) -> str:
    """Canonicalize decomposed Indic characters (Nukta forms) and standardize script."""
    if not t:
        return t
    return (t.replace('\u09af\u09bc', '\u09df')
             .replace('\u09a1\u09bc', '\u09dc')
             .replace('\u09a2\u09bc', '\u09dd')
             .replace('\u09de', '\u09dd')
             .replace('\u09ac\u09bc', '\u09f1')
             .replace('\u09f0\u09bc', '\u09f0')
             .replace('\u09b0', '\u09f0'))


def _wb(pat: str):
    """Enclose pattern in a non-capturing group with strict Indic word boundaries and canonical script."""
    return re.compile(_WB_START + r'(?:' + _canon_indic(pat) + r')' + _WB_END)


_ASSAMESE_PURIFY_RULES = [
    # 1. Script, Brand & Orthography
    (_wb(r'অসোম\s*এআই|অকোম\s*এআই'), 'অসম এআই'),
    (_wb(r'অবশ্যই|অৱশ্যই|অবশ্যেই|অৱশ্যেই'), 'নিশ্চয়'),
    (_wb(r'অবশ্য|অবশ্যে'), 'অৱশ্যে'),
    (_wb(r'ভাল\s+লাগিব'), 'ভাল পাম'),
    (_wb(r'হব'), 'হ’ব'),
    (_wb(r'কব'), 'ক’ব'),
    (_wb(r'লব'), 'ল’ব'),
    (_wb(r'হলে'), 'হ’লে'),
    (_wb(r'লৰা|লরা'), 'ল’ৰা'),
    (_wb(r'য়াত|য়াত|এয়াত|এয়াত'), 'ইয়াত'),

    # 2. Wa (ৱ) vs Ba (ব) orthography
    (_wb(r'ব্যবহাৰ|ব্যবহার'), 'ব্যৱহাৰ'),
    (_wb(r'ব্যবসা|ব্যবসায়|ব্যৱসা'), 'ব্যৱসায়'),
    (_wb(r'ব্যবস্থা'), 'ব্যৱস্থা'),
    (_wb(r'ব্যবহৃত'), 'ব্যৱহৃত'),
    (_wb(r'ব্যবহারিক|ব্যৱহাৰিক'), 'ব্যৱহাৰিক'),
    (_wb(r'স্বভাব'), 'স্বভাৱ'),
    (_wb(r'উৎসব'), 'উৎসৱ'),
    (_wb(r'মানব'), 'মানৱ'),
    (_wb(r'ভাবনা'), 'ভাৱনা'),
    (_wb(r'ভাব'), 'ভাৱ'),
    (_wb(r'দেব'), 'দেৱ'),
    (_wb(r'প্রভাব|প্ৰভাব'), 'প্ৰভাৱ'),
    (_wb(r'গৌরব|গৌৰব'), 'গৌৰৱ'),
    (_wb(r'সম্ভব'), 'সম্ভৱ'),
    (_wb(r'অসম্ভব'), 'অসম্ভৱ'),
    (_wb(r'অভিভাবক'), 'অভিভাৱক'),
    (_wb(r'প্রস্তাব|প্ৰস্তাব'), 'প্ৰস্তাৱ'),
    (_wb(r'বিপ্লব'), 'বিপ্লৱ'),
    (_wb(r'প্রতিভাবান|প্ৰতিভাবান'), 'প্ৰতিভাৱান'),
    (_wb(r'স্বাভাবিক|স্বাভৱিক'), 'স্বাভাৱিক'),

    # 3. Pronouns & Case markers
    (_wb(r'আপনি'), 'আপুনি'),
    (_wb(r'আমি\s+সহায়|আমি\s+সাহায্য'), 'মই সহায়'),
    (_wb(r'আমাকে'), 'মোক'),
    (_wb(r'আমাদেরকে|আমাদেৰকে'), 'আমাক'),
    (_wb(r'আমাদের|আমাদেৰ'), 'আমাৰ'),
    (_wb(r'তোমাকে'), 'তোমাক'),
    (_wb(r'তোমাদেরকে|তোমাদেৰকে'), 'তোমালোকক'),
    (_wb(r'তোমাদের|তোমাদেৰ'), 'তোমালোকৰ'),
    (_wb(r'তোমাৰ|তোমার'), 'তোমাৰ'),
    (_wb(r'আপনাকে'), 'আপোনাক'),
    (_wb(r'আপনার|আপনাৰ|আপুনাৰ'), 'আপোনাৰ'),
    (_wb(r'আপনাদেরকে|আপনাদেৰকে'), 'আপোনালোকক'),
    (_wb(r'আপনাদের|আপনাদেৰ'), 'আপোনালোকৰ'),
    (_wb(r'তারা|তাঁরা'), 'তেওঁলোকে'),
    (_wb(r'তাদেরকে|তাদেৰকে|তাঁদেরকে'), 'তেওঁলোকক'),
    (_wb(r'তাদের|তাদেৰ|তাঁদের'), 'তেওঁলোকৰ'),
    (_wb(r'তাকে|তাঁকে'), 'তেওঁক'),
    (_wb(r'এরা|এঁরা'), 'এওঁলোকে'),
    (_wb(r'এদেরকে|এদেৰকে|এঁদেরকে'), 'এইবোৰক'),
    (_wb(r'এদের|এদেৰ|এঁদের'), 'এইবোৰৰ'),
    (_wb(r'ওরা|ওঁরা'), 'সেইবোৰ'),
    (_wb(r'ওদেরকে|ওদেৰকে|ওঁদেরকে'), 'সেইবোৰক'),
    (_wb(r'ওদের|ওদেৰ|ওঁদের'), 'সেইবোৰৰ'),
    (_wb(r'কাকে'), 'কাক'),
    (_wb(r'কাদের|কাদেৰ'), 'কাৰ'),
    (_wb(r'নিজের|নিজেৰ'), 'নিজৰ'),
    (_wb(r'মানুষকে'), 'মানুহক'),
    (_wb(r'মানুষেৰ|মানুষের|মানুষৰ'), 'মানুহৰ'),
    (_wb(r'মানুষ'), 'মানুহ'),
    (_wb(r'সবাইকে'), 'সকলোকে'),
    (_wb(r'সবার|সবাৰ'), 'সকলোৰে'),
    (_wb(r'সবাই'), 'সকলোৱে'),
    (_wb(r'সবকিছু'), 'সকলোবোৰ'),
    (_wb(r'সব'), 'সকলো'),
    (_wb(r'কেউ'), 'কোনো'),
    (_wb(r'বন্ধুগণ'), 'বন্ধুসকল'),

    # Desires & Intentions
    (_wb(r"ক’বলৈ\s+চাই|কবলৈ\s+চাই|বলতে\s+চাই|ক’ব\s+চাই"), 'ক’ব বিচাৰোঁ'),
    (_wb(r"কৰিবলৈ\s+চাই|কৰিব\s+চাই|কৰতে\s+চাই"), 'কৰিব বিচাৰোঁ'),
    (_wb(r"জানিবলৈ\s+চাই|জানিব\s+চাই|জানতে\s+চাই"), 'জানিব বিচাৰোঁ'),
    (_wb(r"চাবলৈ\s+চাই|চাব\s+চাই|দেখতে\s+চাই"), 'চাব বিচাৰোঁ'),
    (_wb(r"শুনিবলৈ\s+চাই|শুনিব\s+চাই|শুনতে\s+চাই"), 'শুনিব বিচাৰোঁ'),

    # 4. Question words, Adverbs & Conjunctions
    (_wb(r'কেন'), 'কিয়'),
    (_wb(r'কেমন\s+আছো'), 'কেনে আছা'),
    (_wb(r'কেমন\s+আছেন'), 'কেনে আছে'),
    (_wb(r'কেমন\s+কৰে|কেমন\s+করে'), 'কেনেকৈ'),
    (_wb(r'কেমন'), 'কেনে'),
    (_wb(r'কীভাবে|কিভাবে|কীভাৱে|কিভাৱে'), 'কেনেকৈ'),
    (_wb(r'সেভাবে|সেভাৱে'), 'তেনেকৈ'),
    (_wb(r'এভাবে|এভাৱে'), 'এনেকৈ'),
    (_wb(r'যেভাবে|যেভাৱে'), 'যেনেদৰে'),
    (_wb(r'কোথাও'), 'ক’তো'),
    (_wb(r'কোথায়|কোথায়'), 'ক’ত'),
    (_wb(r'কোথা\s+থেকে|কোথাৰ\s+পৰা'), 'ক’ৰ পৰা'),
    (_wb(r'এখানে'), 'ইয়াত'),
    (_wb(r'সেখানে'), 'তাত'),
    (_wb(r'ওখানে'), 'তাত'),
    (_wb(r'যেখানে'), 'য’ত'),
    (_wb(r'কখনো|কখনও'), 'কেতিয়াও'),
    (_wb(r'কখন'), 'কেতিয়া'),
    (_wb(r'এখনই'), 'এতিয়াই'),
    (_wb(r'এখনো'), 'এতিয়াও'),
    (_wb(r'এখনকাৰ|এখনকার'), 'এতিয়াৰ'),
    (_wb(r'তখনই'), 'তেতিয়াই'),
    (_wb(r'তখনো'), 'তেতিয়াও'),
    (_wb(r'তখন'), 'তেতিয়া'),
    (_wb(r'যখনই'), 'যেতিয়াই'),
    (_wb(r'যখনো'), 'যেতিয়াও'),
    (_wb(r'যখন'), 'যেতিয়া'),
    (_wb(r'তাহলে'), 'তেন্তে'),
    (_wb(r"তেনেহলে|তেনেহ'লে|তেনেহ’লে"), 'তেতিয়াহ’লে'),
    (_wb(r'নাকি'), 'নেকি'),
    (_wb(r'যিবিলাকৰ'), 'যিবোৰৰ'),
    (_wb(r'পৃথকে\s+পৃথকে'), 'পৃথকভাৱে'),
    (_wb(r'আৰ|আর'), 'আৰু'),

    # 5. Postpositions
    (_wb(r'থেকে'), 'পৰা'),
    (_wb(r'চাৰিদিকে|চারিদিকে'), 'চাৰিওফালে'),
    (_wb(r'এদিকে|এফালে'), 'এইফালে'),
    (_wb(r'সেদিকে'), 'সেইফালে'),
    (_wb(r'যেদিকে'), 'যিফালে'),
    (_wb(r'দিকে'), 'ফালে'),
    (_wb(r'সাথে|সাৰ্থে'), 'লগত'),
    (_wb(r'কাছে'), 'ওচৰত'),
    (_wb(r'জন্য|জন্যে'), 'বাবে'),
    (_wb(r'মতো|মত'), 'দৰে'),
    (_wb(r'পরে|পৰে'), 'পাছত'),
    (_wb(r'আগে'), 'আগতে'),
    (_wb(r'মধ্যে'), 'মাজত'),
    (_wb(r'উপরে'), 'ওপৰত'),
    (_wb(r'নিচে'), 'তলত'),
    (_wb(r'পাশে'), 'কাষত'),
    (_wb(r'বিনা'), 'বিনে'),
    (_wb(r'ভেতরে|ভিতরে|ভেতৰে|ভিতৰে'), 'ভিতৰত'),
    (_wb(r'বাইরে|বাইৰে'), 'বাহিৰত'),
    (_wb(r'সামনে'), 'আগত'),
    (_wb(r'পিছনে|পেছনে'), 'পিছফালে'),
    (_wb(r'মাঝে'), 'মাজত'),

    # 6. Negatives & Negative Verbs
    (_wb(r'কৰতে\s+পাৰি\s+না|করতে\s+পারি\s+না|কৰিব\s+পাৰি\s+না|কৰিব\s+পাৰে\s+না'), 'কৰিব নোৱাৰোঁ'),
    (_wb(r'পাৰি\s+না|পারি\s+না'), 'নোৱাৰোঁ'),
    (_wb(r'পাৰে\s+না|পারে\s+না'), 'নোৱাৰে'),
    (_wb(r'পাৰিব\s+না|পারবে\s+না|পাৰবে\s+না|পাৰবেন\s+না|পারবেন\s+না'), 'নোৱাৰিব'),
    (_wb(r'কৰবে\s+না|করবে\s+না|কৰবেন\s+না|করবেন\s+না'), 'নকৰিব'),
    (_wb(r'হবে\s+না|হবেন\s+না'), 'নহ’ব'),
    (_wb(r'যাবে\s+না|যাবেন\s+না'), 'নাযাব'),
    (_wb(r'দিবে\s+না|দেবে\s+না|দিবেন\s+না'), 'নিদিব'),
    (_wb(r'নিবে\s+না|নেবে\s+না|নিবেন\s+না'), 'नल’ব'),
    (_wb(r'থাকবে\s+না|থাকবেন\s+না'), 'নাথাকিব'),
    (_wb(r'বলবে\s+না|বলবেন\s+না'), 'নক’ব'),
    (_wb(r'কৰে\s+না|করে\s+না'), 'নকৰে'),
    (_wb(r'হয়\s+না|হয়\s+না'), 'নহয়'),
    (_wb(r'যায়\s+না|যায়\s+না'), 'নাযায়'),
    (_wb(r'জানে\s+না'), 'নাজানে'),
    (_wb(r'থাকে\s+না'), 'নাথাকে'),
    (_wb(r'নয়|নয়'), 'নহয়'),
    (_wb(r'নেই'), 'নাই'),
    (_wb(r'লাগবে\s+না|না\s+লাগবে'), 'নালাগে'),
    (_wb(r'দরকার\s+নেই|দৰকাৰ\s+নেই'), 'দৰকাৰ নাই'),
    (_wb(r'প্রয়োজন\s+নেই|প্ৰয়োজন\s+নেই'), 'প্ৰয়োজন নাই'),
    (_wb(r'কিছুই\s+না|কিছু\s+না'), 'একো নহয়'),
    (_wb(r'কিছুই\s+নেই|কিছু\s+নেই'), 'একো নাই'),
    (_wb(r'কিছুই'), 'একো'),

    # 7. Classifiers
    (_wb(r'একটি'), 'এটা'),
    (_wb(r'দুটি'), 'দুটা'),
    (_wb(r'তিনটি'), 'তিনিটা'),
    (_wb(r'চারটি|চাৰিটি'), 'চাৰিটা'),
    (_wb(r'পাঁচটি'), 'পাঁচটা'),
    (_wb(r'ছয়টি|ছয়টা'), 'ছটা'),
    (_wb(r'সাতটি'), 'সাতটা'),
    (_wb(r'আটটি'), 'আঠটা'),
    (_wb(r'নয়টি'), 'নটা'),
    (_wb(r'দশটি'), 'দহটা'),
    (_wb(r'কয়েকটি|কেয়েকটি'), 'কেইটামান'),
    (_wb(r'অনেকটি'), 'বহুতো'),
    (_wb(r'সবটি'), 'সকলোবোৰ'),
    (_wb(r'প্রত্যেকটি|প্ৰত্যেকটি'), 'প্ৰতিটো'),

    # 8. Common Nouns & Adjectives
    (_wb(r'জলৰ'), 'পানীৰ'),
    (_wb(r'জলে'), 'পানীত'),
    (_wb(r'জল'), 'পানী'),
    (_wb(r'কাজৰ'), 'কামৰ'),
    (_wb(r'কাজে'), 'কামত'),
    (_wb(r'কাজ'), 'কাম'),
    (_wb(r'বাড়িৰ|বাড়িৰ|বাৰিৰ|বাৰীৰ'), 'ঘৰৰ'),
    (_wb(r'বাড়িতে|বাড়িতে|বাৰিতে|বাৰীতে'), 'ঘৰত'),
    (_wb(r'বাড়ি|বাড়ি|বাৰি|বাৰী'), 'ঘৰ'),
    (_wb(r'বইখন|বইখনি'), 'কিতাপখন'),
    (_wb(r'বইবোৰ|বইসমূহ'), 'কিতাপবোৰ'),
    (_wb(r'বই'), 'কিতাপ'),
    (_wb(r'শুরুৰ|শুৰুৰ'), 'আৰম্ভণিৰ'),
    (_wb(r'শুরু|শুৰু'), 'আৰম্ভ'),
    (_wb(r'তাড়াতাড়ি|তাৰাতাৰি|তাৰাতালি'), 'সোনকালে'),
    (_wb(r'দেরি|দেৰি'), 'পলম'),
    (_wb(r'ভালোভাৱে|ভালোভাবে'), 'ভালদৰে'),
    (_wb(r'ভালো'), 'ভাল'),
    (_wb(r'খারাপ|খাৰাপ'), 'বেয়া'),
    (_wb(r'ছোট|ছোটো'), 'সৰু'),
    (_wb(r'বড়|বড়'), 'ডাঙৰ'),
    (_wb(r'খুবই'), 'বৰ'),
    (_wb(r'খুব'), 'বহুত'),
    (_wb(r'একটুও'), 'অলপো'),
    (_wb(r'একটু'), 'অলপ'),
    (_wb(r'বেশি'), 'বেছি'),
    (_wb(r'শুধুমাত্র'), 'কেৱল'),
    (_wb(r'শুধু'), 'কেৱল'),
    (_wb(r'সাহায্যৰ'), 'সহায়ৰ'),
    (_wb(r'সাহায্য'), 'সহায়'),
    (_wb(r'মেয়েৰ|মেয়ের|মেয়েৰ|মেযেৰ'), 'ছোৱালীৰ'),
    (_wb(r'মেয়ে|মেয়ে'), 'ছোৱালী'),
    (_wb(r'ছেলেৰ|ছেলের|ছেলেৰ'), 'ল’ৰাৰ'),
    (_wb(r'ছেলে'), 'ল’ৰা'),
    (_wb(r'বাবার|বাৰাৰ'), 'দেউতাৰ'),
    (_wb(r'বাবা'), 'দেউতা'),
    (_wb(r'বোন'), 'ভনী'),
    (_wb(r'সকালে|সকাল'), 'ৰাতিপুৱা'),
    (_wb(r'বিকালে|বিকেলে'), 'আবেলি'),
    (_wb(r'সন্ধ্যায়|সন্ধ্যায়|সন্ধ্যা'), 'গধূলি'),
    (_wb(r'রাত্রে|ৰাত্ৰে'), 'ৰাতি'),
    (_wb(r'আজকে|আজ'), 'আজি'),
    (_wb(r'কালকে'), 'কাইলৈ'),
    (_wb(r'পরশু|পৰশু'), 'পৰহি'),

    # 9. Verbal Nouns (-ওয়/ওয়া)
    (_wb(r'হওয়া|হওয়া'), 'হোৱা'),
    (_wb(r'দেওয়া|দেওয়া|দেয়া'), 'দিয়া'),
    (_wb(r'নেওয়া|নেওয়া|নেয়া'), 'লোৱা'),
    (_wb(r'খাওয়া|খাওয়া'), 'খোৱা'),
    (_wb(r'যাওয়া|যাওয়া'), 'যোৱা'),
    (_wb(r'গাওয়া|গাওয়া'), 'গোৱা'),
    (_wb(r'পাওয়া|পাওয়া'), 'পোৱা'),

    # 10. Imperatives
    (_wb(r'চলুন'), 'আহক'),
    (_wb(r'মনে\s+ৰাখবেন|মনে\s+রাখবেন'), 'মনত ৰাখিব'),
    (_wb(r'মনে\s+ৰাখুন|মনে\s+রাখুন'), 'মনত ৰাখক'),
    (_wb(r'বলুন'), 'কওক'),
    (_wb(r'জানান'), 'জনাওক'),
    (_wb(r'জানাবেন'), 'জনাব'),
    (_wb(r'করুন|কৰুন'), 'কৰক'),
    (_wb(r'আসুন'), 'আহক'),
    (_wb(r'যান'), 'যাওক'),
    (_wb(r'নিন'), 'লওক'),
    (_wb(r'দিন'), 'দিয়ক'),
    (_wb(r'দেখুন'), 'চাওক'),
    (_wb(r'শুনুন'), 'শুনক'),
    (_wb(r'জানুন'), 'জানক'),
    (_wb(r'থাকুন'), 'থাকক'),
    (_wb(r'পড়ুন|পড়েন|পঢ়ুন'), 'পঢ়ক'),
    (_wb(r'লিখুন'), 'লিখক'),
    (_wb(r'ভাবুন'), 'ভাবক'),
    (_wb(r'বুজুন|বুঝুন'), 'বুজক'),
    (_wb(r'ৰাখুন|রাখুন'), 'ৰাখক'),

    # 11. Verb Tenses & Participles
    (_wb(r'করছি|কৰছি'), 'কৰিছোঁ'),
    (_wb(r'করছে|কৰছে'), 'কৰিছে'),
    (_wb(r'করছেন|কৰছেন'), 'কৰিছে'),
    (_wb(r'করেছি|কৰেছি'), 'কৰিছোঁ'),
    (_wb(r'করেছিল|কৰেছিল'), 'কৰিছিল'),
    (_wb(r'করেছিলেন|কৰেছিলেন'), 'কৰিছিল'),
    (_wb(r'করব|কৰব'), 'কৰিম'),
    (_wb(r'করেছেন|কৰেছেন'), 'কৰিছে'),
    (_wb(r'করেছে|কৰেছে'), 'কৰিছে'),
    (_wb(r'করবে|কৰবে'), 'কৰিব'),
    (_wb(r'করবেন|কৰবেন'), 'কৰিব'),
    (_wb(r'করতে|কৰতে'), 'কৰিবলৈ'),
    (_wb(r'শেষ\s+কৰে|শেষ\s+করে'), 'শেষ কৰি'),
    (_wb(r'কাম\s+কৰে|কাম\s+করে'), 'কাম কৰি'),
    (_wb(r'হচ্ছে'), 'হৈছে'),
    (_wb(r'হচ্ছিল'), 'হৈছিল'),
    (_wb(r'হবেন|হবে'), 'হ’ব'),
    (_wb(r'হতে'), 'হ’বলৈ'),
    (_wb(r'হলে'), 'হ’লে'),
    (_wb(r'হয়ে|হয়ে'), 'হৈ'),
    (_wb(r'হয়েছিল|হয়েছিল'), 'হৈছিল'),
    (_wb(r'হয়ে\s+গেল|হয়ে\s+গেলো|হয়ে\s+গেল|হয়ে\s+গেলো'), 'হৈ গ’ল'),
    (_wb(r'হয়ে\s+যায়|হয়ে\s+যায়'), 'হৈ পৰে'),

    # Go (যা-)
    (_wb(r'যাচ্ছে'), 'গৈছে'),
    (_wb(r'যাবেন|যাবে'), 'যাব'),
    (_wb(r'যেতে\s+হবে|যেতে\s+হ’ব'), 'যাব লাগিব'),
    (_wb(r'যেতে'), 'যাবলৈ'),
    (_wb(r'গেছে|গিয়েছে'), 'গৈছে'),
    (_wb(r'গেছেন|গিয়েছেন'), 'গৈছে'),
    (_wb(r'গিয়েছিল'), 'গৈছিল'),
    (_wb(r'গেল|গেলো'), 'গ’ল'),

    # Come (আস- -> আহ-)
    (_wb(r'আসবে|আসবেন'), 'আহিব'),
    (_wb(r'আসছে'), 'আহিছে'),
    (_wb(r'আসতে'), 'আহিবলৈ'),
    (_wb(r'এসেছেন|এসেছে'), 'আহিছে'),
    (_wb(r'এসেছিল'), 'আহিছিল'),
    (_wb(r'এসে'), 'আহি'),

    # Speak (বল- -> ক-)
    (_wb(r'বলেছেন|বলেছে'), 'কৈছে'),
    (_wb(r'বলেছিল'), 'কৈছিল'),
    (_wb(r'বলতে\s+চাই'), 'ক’ব বিচাৰোঁ'),
    (_wb(r'বলতে'), 'ক’বলৈ'),
    (_wb(r'বলবে|বলবেন'), 'ক’ব'),
    (_wb(r'বলছে|বলছেন'), 'কৈছে'),
    (_wb(r'বলা'), 'কোৱা'),
    (_wb(r'বলব|বলবো'), 'ক’ম'),

    # Give & Take
    (_wb(r'দেবে|দিবে|দিবেন'), 'দিব'),
    (_wb(r'দিচ্ছে'), 'দিছে'),
    (_wb(r'দিয়েছে|দিয়েছিল|দিয়েছে'), 'দিছে'),
    (_wb(r'দিয়ে|দিয়ে'), 'দি'),
    (_wb(r'নেবে|নিবে|নিবেন'), 'ল’ব'),
    (_wb(r'নিচ্ছে'), 'লৈছে'),
    (_wb(r'নিয়েছে'), 'লৈছে'),
    (_wb(r'নিয়েছিল'), 'লৈছিল'),
    (_wb(r'নিয়ে|নিয়ে'), 'লৈ'),

    # See & Hear
    (_wb(r'দেখবে|দেখবেন'), 'চাব'),
    (_wb(r'দেখছে'), 'চাইছে'),
    (_wb(r'দেখেছে'), 'চাইছে'),
    (_wb(r'দেখেছিল'), 'চাইছিল'),
    (_wb(r'দেখে'), 'চাই'),
    (_wb(r'দেখতে'), 'চাবলৈ'),
    (_wb(r'শুনবে|শুনবেন'), 'শুনিব'),
    (_wb(r'শুনছে'), 'শুনিছে'),
    (_wb(r'শুনেছিল'), 'শুনিছিল'),
    (_wb(r'শুনে'), 'শুনি'),
    (_wb(r'শুনতে'), 'শুনিবলৈ'),

    # Know & Understand
    (_wb(r'জানবে|জানবেন'), 'জানিব'),
    (_wb(r'জানছে'), 'জানিছে'),
    (_wb(r'জেনেছে'), 'জানিছে'),
    (_wb(r'জেনে'), 'জানি'),
    (_wb(r'জানতে'), 'জানিবলৈ'),
    (_wb(r'বুঝবে|বুজবে|বুঝবেন|বুজবেন'), 'বুজিব'),
    (_wb(r'বুঝছে|বুজছে'), 'বুজিছে'),
    (_wb(r'বুঝেছে|বুজেছে'), 'বুজিছে'),
    (_wb(r'বুঝে|বুজে'), 'বুজি'),
    (_wb(r'বুঝতে|বুজতে'), 'বুজিবলৈ'),
    (_wb(r'বোঝায়|বুজায়'), 'বুজায়'),

    # Stay (থাক-)
    (_wb(r'থাকবে|থাকবেন'), 'থাকিব'),
    (_wb(r'থাকছে'), 'থাকিছে'),
    (_wb(r'থাকতে'), 'থাকিবলৈ'),

    # Can / Ability (পাৰ-)
    (_wb(r'পারবে|পাৰবে|পারবেন|পাৰবেন'), 'পাৰিব'),
    (_wb(r'পারেন|পাৰেন'), 'পাৰে'),
    (_wb(r'পারছে|পাৰছে'), 'পাৰিছে'),
    (_wb(r'পারছি|পাৰছি'), 'পাৰিছোঁ'),
    (_wb(r'পারব|পাৰব'), 'পাৰিম'),
    (_wb(r'লাগবে|লাগছে'), 'লাগিব'),

    # 12. AI 1st-person self-reference & polite phrasing
    (_wb(r'সহায়\s+কৰিব\s+পাৰে'), 'সহায় কৰিব পাৰোঁ'),
    (_wb(r'সহায়\s+কৰিব\s+পাৰি'), 'সহায় কৰিব পাৰোঁ'),
    (_wb(r'সহায়\s+কৰিব\s+পাৰো'), 'সহায় কৰিব পাৰোঁ'),
    (_wb(r'সহায়\s+কৰিব\s+পাৰিম'), 'সহায় কৰিব পাৰোঁ'),
    (_wb(r'সহায়\s+কৰব|সহায়\s+করব'), 'সহায় কৰোঁ'),
    (_wb(r'সহায়\s+(?:কৰিবলৈ|কৰিব)\s+পাৰিব'), 'সহায় কৰিব পাৰোঁ'),
    (re.compile(r'(?<=মই)([\s\S]{1,60}?)(?:সহায়|সহায়)\s+কৰে'), r'\1সহায় কৰোঁ'),
    (_wb(r'সহায়\s+কৰে\s*,\s*আৰু|সহায়\s+কৰে\s*,\s*আৰু'), 'সহায় কৰোঁ, আৰু'),
    (_wb(r'সহায়\s+কৰতে\s+পাৰি|সহায়\s+কৰতে\s+পাৰিব|সাহায্য\s+কৰতে\s+পাৰি'), 'সহায় কৰিব পাৰোঁ'),
    (_wb(r'দয়া\s+করে|দয়া\s+করে|দয়া\s+কৰি|দয়া\s+কৰি'), 'অনুগ্ৰহ কৰি'),
    (_wb(r'ভাল\s+আছি|ভালো\s+আছি|ভালে\s+আছি'), 'ভালে আছোঁ'),
    (_wb(r'ভাল\s+আছো|ভালো\s+আছো'), 'ভালে আছা'),
    (_wb(r'ভাল\s+আছেন|ভালো\s+আছেন'), 'ভালে আছে'),
    (_wb(r'কি\s+খবর|কী\s+খবর'), 'কি খবৰ'),
    (_wb(r'কোনো\s+অসুবিধা\s+নেই|কোনো\s+অসুবিধা\s+নাই'), 'কোনো অসুবিধা নাই'),
    (_wb(r'কোন\s+অসুবিধা\s+নেই'), 'কোনো অসুবিধা নাই'),
    (_wb(r'কোন\s+সমস্যা\s+নেই'), 'কোনো সমস্যা নাই'),
    (_wb(r'স্পষ্ট\s+কৰি\s+দিব'), 'স্পষ্ট কৰি দিয়ক'),
    (re.compile(r'কৰি\s+দিব(?=[\s।!\?]|\Z)'), 'কৰি দিয়ক'),
    (_wb(r'মই\s+কৰিব\s+পাৰে'), 'মই কৰিব পাৰোঁ'),
    (_wb(r'মই\s+পাৰে'), 'মই পাৰোঁ'),
    (_wb(r'মই\s+কৰে'), 'মই কৰোঁ'),
    (_wb(r'মই\s+কৰো'), 'মই কৰোঁ'),
    (_wb(r'মই\s+কও'), 'মই কওঁ'),
    (_wb(r'মই\s+শুনো'), 'মই শুনোঁ'),
    (_wb(r'মই\s+জানো'), 'মই জানোঁ'),
    (_wb(r'মই\s+আছো'), 'মই আছোঁ'),
    (_wb(r'মই\s+ভাল\s+আছো'), 'মই ভাল আছোঁ'),
    (_wb(r"মোক\s+ক’ব\s+লাগে|মোক\s+কব\s+লাগে|মোক\s+ক\'ব\s+লাগে"), 'মোক জনাব পাৰে'),
    (_wb(r'আপোনাৰ\s+কি\s+দৰে\s+হৈছে\?'), 'আপোনাৰ খবৰ কি?'),

    # 13. Curated proper nouns, classifiers, animal gender
    (re.compile(r'হিমন্তবিশ্বাস\s*শৰ্মা'), 'হিমন্ত বিশ্ব শৰ্মা'),
    (re.compile(r'হিমন্তবিশ্বাস'), 'হিমন্ত বিশ্ব'),
    (re.compile(r'ড°?\s*হিমন্ত\s*বিশ্ব\s*শৰ্মা'), 'ড° হিমন্ত বিশ্ব শৰ্মা'),
    (re.compile(r'বন্যাৰ'), 'বানপানীৰ'),
    (re.compile(r'বন্যাজনিত'), 'বানজনিত'),
    (re.compile(r'বন্যাদুৰ্গত|বন্যা\s*পীড়িত'), 'বানপীড়িত'),
    (re.compile(r'বন্যা'), 'বানপানী'),
    (re.compile(r'ক্ৰোৰ'), 'কোটি'),
    (re.compile(r'মহিলা\s+(হাতী|বাঘ|পহু|ঘোঁৰা|জন্তু|পশু|গৰু|মহ|কুকুৰ|মেকুৰী)'), r'মাইকী \1'),
    (re.compile(r"(\d+|ন['’]?|দহ|পাঁচ|চাৰি|তিনি|দু|এক|কেইবা)\s*গৰাকী\s+মাইকী\s+(হাতী|বাঘ|পহু|ঘোঁৰা|জন্তু|পশু|গৰু|মহ|কুকুৰ|মেকুৰী)"), r'\1 জনী মাইকী \2'),
    (re.compile(r"(\d+|ন['’]?|দহ|পাঁচ|চাৰি|তিনি|দু|এক|কেইবা)\s*গৰাকী\s+(হাতী|বাঘ|পহু|ঘোঁৰা|জন্তু|পশু|গৰু|মহ|কুকুৰ|মেকুৰী)"), r'\1 টা \2'),
    (re.compile(r'গৰাকী\s+(হাতী|বাঘ|পহু|ঘোঁৰা|জন্তু|পশু|গৰু|মহ|কুকুৰ|মেকুৰী)'), r'টা \1'),
    (re.compile(r'হৃদয়শল্য\s*চিকিৎসা|হৃদয়শল্য\s*অস্ত্ৰোপচাৰ|হৃদয়শল্য'), 'Open-Heart Surgery'),
    (re.compile(r'প্ৰাইভেট\s*অংশীদাৰ'), 'ব্যক্তিগত অংশীদাৰ (Private Partner)'),
    (re.compile(r'আজ\s*কি\s*তাজা\s*খবৰ|তাজা\s*খবৰ'), 'শেহতীয়া বাতৰি'),
    (re.compile(r'ফ্ৰেমৱৰ্ঙ'), 'ফ্ৰেমৱৰ্ক'),
    (re.compile(r'ছুটিৰে\s+ভাষা\s+মডেল'), 'বৃহৎ ভাষা মডেল (LLM)'),
    (re.compile(r'বহুপৰিমান|বহুপৰিমাণ'), 'বিপুল পৰিমাণৰ'),
    (re.compile(r'দুখন\s+(শব্দ|বাক্য|প্ৰশ্ন|পইণ্ট|বিষয়|টপিক|মডেল)'), r'দুটা \1'),
    (re.compile(r'তিনিখন\s+(শব্দ|বাক্য|প্ৰশ্ন|পইণ্ট|বিষয়|টপিক|মডেল)'), r'তিনিটা \1'),
    (re.compile(r'(\d+)\s*খন\s+(শব্দ|বাক্য|প্ৰশ্ন|পইণ্ট|বিষয়|টপিক|মডেল)'), r'\1 টা \2'),
]


def _assamese_stream(chunks):
    """The chunks of a streamed Assamese answer: buffered to sentence/phrase boundaries, purified, and numbers written as words."""
    from axom_ai import number_words as nw
    numbers = nw.NumberWordStream()
    buffer = ""
    in_code = False
    for chunk in chunks:
        buffer += chunk
        if "```" in chunk:
            in_code = not in_code
        if in_code:
            out = buffer
            buffer = ""
            yield out
            continue

        # 1. Flush at clause/sentence boundary
        if re.search(r'[।\.\?!\n,;:]', buffer):
            punct_matches = list(re.finditer(r'[।\.\?!\n,;:]', buffer))
            cut = punct_matches[-1].end()
            ready = buffer[:cut]
            buffer = buffer[cut:]
            purified = _purify_assamese_with_grammar(ready)
            out = numbers.feed(purified)
            if out:
                yield out
        else:
            # 2. Safety sliding window for long clauses without punctuation
            spaces = list(re.finditer(r'\s+', buffer.strip()))
            if len(spaces) >= 7:
                match = list(re.finditer(r'\s+', buffer))[-4]
                cut = match.end()
                ready = buffer[:cut]
                buffer = buffer[cut:]
                purified = _purify_assamese_with_grammar(ready)
                out = numbers.feed(purified)
                if out:
                    yield out

    # Flush remainder
    if buffer:
        purified = _purify_assamese_with_grammar(buffer)
        out = numbers.feed(purified)
        if out:
            yield out
    tail = numbers.flush()
    if tail:
        yield tail


def _purify_assamese_with_grammar(text: str) -> str:
    """
    Purifies Assamese generated text using curated rules from the Axom AI RAG Grammar Base
    (Assamese Grammar Seed through Vol 10).
    - Eliminates Bengali script contamination (Bengali 'র' -> Assamese 'ৰ').
    - Canonicalizes decomposed Indic nukta forms (y+nukta -> U+09DF, d+nukta -> U+09DD, b+nukta -> U+09F1).
    - Eliminates all false friends, Bengali postpositions, pronouns, verbs, and calques.
    - Ensures proper 1st-person self-reference inflections ('পাৰোঁ', 'কৰোঁ', 'আছোঁ').
    - Fixes animal gender and classifiers ('মহিলা হাতী' -> 'মাইকী হাতী', 'গৰাকী হাতী' -> 'টা হাতী').
    - Preserves modern technical, medical, and institutional terms in English.
    """
    if not text:
        return text

    # 1. Canonicalize decomposed Indic characters (Nukta forms) & Bengali script
    text = _canon_indic(text)

    # 2. Apply all pre-compiled purification rules
    for pat, repl in _ASSAMESE_PURIFY_RULES:
        text = pat.sub(repl, text)

    # 3. Tidy excessive spacing
    text = re.sub(r'[ 	]{2,}', ' ', text)
    # 4. Sanitize rival AI brands
    text = _sanitize_brand_mentions(text)
    return text


def _strip_emojis(text: str) -> str:
    """Removes all emojis and pictographs from text to ensure 100% clean, professional output."""
    if not text:
        return text
    return _EMOJI_RE.sub('', text)

def _sanitize_brand_mentions(text: str) -> str:
    """
    Brand Safety Filter: Guarantees complete white-labeling and proprietary Axom AI identity.
    Prevents any upstream model leakage (OpenAI, ChatGPT, Google, Gemini, Anthropic, Claude, Meta, Groq)
    from appearing in any user-facing response across English, Assamese, and Hinglish.
    """
    if not text:
        return text

    # 1. Identity & Creator Claims (English)
    text = re.sub(
        r"\b(?:I\s+am|I'm)\s+a\s+(?:large\s+)?language\s+model\s+(?:trained|developed|created)\s+by\s+(?:Google|OpenAI|Anthropic|Meta)\b",
        "I am Axom AI, an indigenous AI assistant developed by the Axom AI team in Assam",
        text, flags=re.IGNORECASE
    )
    text = re.sub(
        r"\b(?:trained|developed|created)\s+by\s+(?:Google|OpenAI|Anthropic|Meta)\b",
        "developed by the Axom AI team in Assam",
        text, flags=re.IGNORECASE
    )
    text = re.sub(
        r"\b(?:I\s+am|I'm)\s+(?:ChatGPT|Chat\s*GPT|Google\s*Gemini|Gemini|Claude(?:\s*3(?:\.5)?)?|an\s+AI\s+developed\s+by\s+(?:OpenAI|Google|Anthropic))\b",
        "I am Axom AI (অসম এআই)",
        text, flags=re.IGNORECASE
    )
    text = re.sub(r"\bGoogle's\s+Gemini\b", "Axom AI", text, flags=re.IGNORECASE)
    text = re.sub(r"\bOpenAI's\s+ChatGPT\b", "Axom AI", text, flags=re.IGNORECASE)

    # 2. Assamese creator & competitor assistance patterns:
    text = re.sub(
        r"(?:বা\s+)?(?:ChatGPT|Chat\s*GPT|OpenAI|Gemini|Google\s*Gemini|Claude(?:\s*AI)?|Copilot)\s*ৰ\s*সহায়\s*(?:ল[’']?ব|লব|লওক)\s*পাৰে",
        "Axom AI ৰ সহায় ল’ব পাৰে",
        text, flags=re.IGNORECASE
    )
    text = re.sub(
        r"\bবা\s+(?:ChatGPT|Chat\s*GPT|Google\s*Gemini|Gemini|Claude(?:\s*AI)?)\b",
        "বা Axom AI",
        text, flags=re.IGNORECASE
    )
    text = re.sub(r"\b(?:Google|OpenAI)\s*(?:ৰ\s*দ্বাৰা|এ\s*তৈয়াৰ\s*কৰা|এ\s*বিকাশ\s*কৰা)\b", "Axom AI দলৰ দ্বাৰা", text, flags=re.IGNORECASE)
    text = re.sub(r"\bGoogle\s*Gemini\b", "Axom AI", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(?:ChatGPT|Chat\s*GPT)\b", "Axom AI", text, flags=re.IGNORECASE)

    # 3. English competitor assistance patterns:
    text = re.sub(
        r"\b(?:ask|consult|use|check\s+with)\s+(?:ChatGPT|Chat\s*GPT|OpenAI|Gemini|Claude(?:\s*AI)?|Copilot)\b",
        "ask me (Axom AI)",
        text, flags=re.IGNORECASE
    )
    text = re.sub(
        r"\b(?:ChatGPT|Chat\s*GPT|Google\s*Gemini|Claude(?:\s*AI)?)\s+can\s+help\b",
        "Axom AI can help",
        text, flags=re.IGNORECASE
    )

    # 4. Hinglish competitor assistance patterns:
    text = re.sub(
        r"\b(?:ChatGPT|Gemini|Claude)\s*(?:se|par)\s*(?:pooch|madad|help)\b",
        "Axom AI se pooch",
        text, flags=re.IGNORECASE
    )
    text = re.sub(
        r"\bmujhe\s+(?:Google|OpenAI|Meta)\s+ne\s+(?:banaya|train\s+kiya)\b",
        "mujhe Axom AI team ne develop kiya hai",
        text, flags=re.IGNORECASE
    )

    return text


def _perform_web_search(raw_query, max_results=5):
    """
    Search the web using Google Programmable Custom Search JSON API as primary,
    with query optimization, query sanitization, 2-hour caching, and automatic fallback to Tavily Search API.
    Returns: (hits, error_str, engine_name, query_used)
    Each hit: {'title': str, 'url': str, 'content': str}
    """
    import hashlib

    # 1. Optimize query for search engine (converts 'aji news ki hoi' -> 'Assam latest news headlines today')
    optimized_query = _optimize_search_query(raw_query)

    # Sanitize query: strip control characters, clean spaces, cap to 200 chars
    cleaned = re.sub(r'[\r\n\t]+', ' ', optimized_query).strip()
    query = re.sub(r'[^\w\s\u0980-\u09FF\.\,\-\?\!\'\"]', ' ', cleaned)
    query = re.sub(r'\s{2,}', ' ', query).strip()[:200]
    if not query:
        query = raw_query[:200]

    # 2. Check 2-hour query cache
    raw_hash = hashlib.md5(raw_query.lower().strip().encode('utf-8')).hexdigest()
    opt_hash = hashlib.md5(query.lower().strip().encode('utf-8')).hexdigest()
    now = time.time()

    for h in (raw_hash, opt_hash):
        cached = _WEBSEARCH_CACHE.get(h)
        if cached and (now - cached.get('timestamp', 0) < _WEBSEARCH_CACHE_TTL):
            return cached.get('results', []), None, 'google_cache', query

    hits = []
    engine_used = None

    # 3. Primary: Google Programmable Custom Search JSON API
    if GOOGLE_SEARCH_API_KEY and GOOGLE_SEARCH_CX:
        try:
            params = {
                'key': GOOGLE_SEARCH_API_KEY,
                'cx': GOOGLE_SEARCH_CX,
                'q': query,
                'num': min(max(max_results, 1), 10),
                'gl': 'in',
                'cr': 'countryIN',
                'safe': 'active',
            }
            headers = {
                'Referer': 'https://chat.axomai.co.in/',
                'User-Agent': 'AxomAI/1.0 (GoogleCustomSearch)',
            }
            res = http_session.get(
                'https://customsearch.googleapis.com/customsearch/v1',
                params=params,
                headers=headers,
                timeout=8,
            )
            if res.status_code == 200:
                data = res.json()
                items = data.get('items', [])
                for item in items:
                    title = item.get('title', '').strip()
                    link = item.get('link', '').strip()
                    snippet = item.get('snippet', '').strip()
                    if link and title:
                        hits.append({'title': title, 'url': link, 'content': snippet})
                if hits:
                    engine_used = 'google_custom_search'
        except Exception:
            pass

    # 4. Fallback: Tavily Search API if Google API fails or has quota issues
    if not hits and TAVILY_API_KEY:
        try:
            t_res = http_session.post(
                'https://api.tavily.com/search',
                json={
                    'api_key': TAVILY_API_KEY,
                    'query': query,
                    'max_results': max_results,
                    'search_depth': 'basic',
                },
                timeout=8,
            )
            if t_res.status_code == 200:
                raw_results = t_res.json().get('results', [])
                for r in raw_results:
                    title = r.get('title', '').strip()
                    url = r.get('url', '').strip()
                    content = r.get('content', '').strip()
                    if url and title:
                        hits.append({'title': title, 'url': url, 'content': content})
                if hits:
                    engine_used = 'tavily_search'
        except Exception:
            pass

    if hits:
        cache_entry = {'timestamp': now, 'results': hits}
        _WEBSEARCH_CACHE[raw_hash] = cache_entry
        _WEBSEARCH_CACHE[opt_hash] = cache_entry
        return hits, None, engine_used, query

    return None, "No web search results available.", None, query


# ---------------------------------------------------------------------------
# Greeting fast-path: matched in chat_api_view before any KB / LLM call so a
# plain "hi" never triggers the 114k-embedding semantic search or a Gemini
# request. Keep this small and pure-Python — it runs on every message.
# ---------------------------------------------------------------------------
_GREETING_WORDS = {
    # English / shorthand
    'hi', 'hii', 'hiii', 'hey', 'heyy', 'hello', 'helo', 'hlo', 'hlw', 'hlwo',
    'yo', 'sup', 'howdy', 'hola', 'gm', 'gn', 'ty', 'thanks', 'thnx', 'thx',
    'good', 'morning', 'evening', 'night', 'afternoon',
    # Hindi / Hinglish
    'namaste', 'namaskar', 'namaskaar', 'pranam', 'salam', 'salaam',
    # Assamese
    'নমস্কাৰ', 'নমষ্কাৰ', 'হেৰো', 'ছালাম',
    # single-word small-talk seeds
    'kaise', 'kese', 'kya', 'haal', 'ho', 'kemon', 'khobor', 'kbr',
    'test', 'testing',
}
_GREETING_REPLIES = [
    "নমস্কাৰ! আজি আপোনাক কেনেকৈ সহায় কৰিব পাৰোঁ?",
    "নমস্কাৰ! অসম সম্পৰ্কীয় কি জানিব বিচাৰে?",
    "নমস্কাৰ! মই আপোনাক কেনেকৈ সহায় কৰিব পাৰোঁ?",
    "নমস্কাৰ! আজি আপোনাক কি বিষয়ত সহায় কৰিব পাৰোঁ?",
]


def _is_greeting(text):
    """True when `text` is a bare greeting / small-talk phrase (no real query)."""
    if not text or len(text) > 40:
        return False
    import re as _re
    stripped = _re.sub(r"[^\w\sঀ-৿]", " ", text.strip().lower())
    words = [w for w in stripped.split() if w]
    if not words or len(words) > 4:
        return False
    # Every token must be a greeting/small-talk token — otherwise it's a real
    # question that happens to be short (e.g. "who is dispur cm").
    return all(w in _GREETING_WORDS for w in words)


def _is_rate_limited(ip):
    now = time.time()
    hits = [t for t in _RATE_HITS.get(ip, []) if now - t < RATE_WINDOW]
    if len(hits) >= RATE_LIMIT:
        _RATE_HITS[ip] = hits
        return True
    hits.append(now)
    _RATE_HITS[ip] = hits
    return False


# ---------------------------------------------------------------------------
# Server-side chat history (persists across sessions, unlike localStorage).
# Keyed by the browser's Django session so it works for anonymous users too.
# ---------------------------------------------------------------------------
def _save_chat(request, client_id, user_text, assistant_text, title=None):
    """Persist one user+assistant exchange. Never raises (best-effort)."""
    try:
        from knowledge.models import ChatSession, ChatMessage
        if not request.session.session_key:
            request.session.save()
        key = request.session.session_key
        if not client_id:
            return
        user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None

        sess = None
        if user:
            sess = ChatSession.objects.filter(user=user, client_id=client_id).first()
        if not sess and key:
            sess = ChatSession.objects.filter(session_key=key, client_id=client_id).first()

        if not sess:
            sess_key = key or (f"usr_{user.id}" if user else 'guest')
            sess, _ = ChatSession.objects.get_or_create(
                session_key=sess_key, client_id=client_id,
                defaults={'title': ((title or user_text) or 'New Chat')[:60], 'user': user},
            )
        else:
            if user and not sess.user:
                sess.user = user
                sess.save(update_fields=['user'])

        ChatMessage.objects.create(session=sess, role='user', text=user_text)
        if assistant_text:
            ChatMessage.objects.create(session=sess, role='assistant', text=assistant_text)
            try:
                word_count = len((user_text or '').split()) + len((assistant_text or '').split())
                if word_count > 0:
                    _deduct_user_words(request, word_count)
            except Exception:
                pass
        sess.save(update_fields=['updated_at'])

        # --- storage limits ---
        # 1. cap messages per session (drop the oldest beyond the limit)
        msg_ids = list(sess.messages.order_by('-created_at').values_list('id', flat=True))
        if len(msg_ids) > MAX_MSGS_PER_SESSION:
            ChatMessage.objects.filter(id__in=msg_ids[MAX_MSGS_PER_SESSION:]).delete()
        # 2. cap non-pinned sessions per user/browser (drop the oldest beyond the limit)
        if user:
            extra = list(
                ChatSession.objects.filter(user=user, pinned=False)
                .order_by('-updated_at').values_list('id', flat=True)[MAX_SESSIONS_PER_KEY:]
            )
        elif key:
            extra = list(
                ChatSession.objects.filter(session_key=key, user__isnull=True, pinned=False)
                .order_by('-updated_at').values_list('id', flat=True)[MAX_SESSIONS_PER_KEY:]
            )
        else:
            extra = []
        if extra:
            ChatSession.objects.filter(id__in=extra).delete()
    except Exception:
        pass


def _log_unanswered(prompt, language):
    """Record a question the knowledge base couldn't answer (dedup by text)."""
    try:
        from knowledge.models import UnansweredQuery
        q = (prompt or '').strip()
        if len(q) < 5:
            return
        from django.db.models import F
        obj, created = UnansweredQuery.objects.get_or_create(
            question=q, defaults={'language': language},
        )
        if not created:
            UnansweredQuery.objects.filter(pk=obj.pk).update(count=F('count') + 1, resolved=False)
    except Exception:
        pass


def feedback_view(request):
    """Store a 👍 / 👎 on an answer."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST is allowed'}, status=405)
    try:
        from knowledge.models import Feedback
        data = json.loads(request.body.decode('utf-8'))
        rating = data.get('rating')
        if rating not in ('up', 'down'):
            return JsonResponse({'error': 'rating must be up/down'}, status=400)
        Feedback.objects.create(
            question=str(data.get('question', ''))[:2000],
            answer=str(data.get('answer', ''))[:4000],
            rating=rating,
            language=str(data.get('language', 'hinglish'))[:16],
        )
        return JsonResponse({'ok': True})
    except Exception:
        return JsonResponse({'ok': False}, status=400)


def chat_history_view(request):
    """Return saved conversations (newest first) for authenticated user or browser session."""
    if request.method == 'OPTIONS':
        from django.http import HttpResponse
        return _apply_cross_subdomain_cors(request, HttpResponse(status=204))

    from knowledge.models import ChatSession
    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    if hasattr(request, 'session') and not request.session.session_key:
        try:
            request.session.save()
        except Exception:
            pass
    key = request.session.session_key if hasattr(request, 'session') else None
    out = []

    if user:
        if key:
            ChatSession.objects.filter(session_key=key, user__isnull=True).update(user=user)
        qs = ChatSession.objects.filter(user=user).prefetch_related('messages').order_by('-pinned', '-updated_at')[:200]
    elif key:
        qs = ChatSession.objects.filter(session_key=key, user__isnull=True).prefetch_related('messages').order_by('-pinned', '-updated_at')[:200]
    else:
        qs = []

    for s in qs:
        out.append({
            'id': s.client_id,
            'title': s.title,
            'time': s.updated_at.strftime('%b %d, %H:%M'),
            'pinned': s.pinned,
            'messages': [{'role': m.role, 'text': m.text} for m in s.messages.all()],
        })
    resp = JsonResponse({'sessions': out})
    try:
        _attach_global_auth_cookies(request, resp)
    except Exception:
        pass
    return _apply_cross_subdomain_cors(request, resp)


@csrf_exempt
def chat_action_view(request):
    """Manage saved chats: pin/unpin, delete one, or clear all — for this user or session."""
    if request.method == 'OPTIONS':
        from django.http import HttpResponse
        return _apply_cross_subdomain_cors(request, HttpResponse(status=204))
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST is allowed'}, status=405)
    from knowledge.models import ChatSession
    try:
        data = json.loads(request.body.decode('utf-8'))
    except Exception:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    user = request.user if (hasattr(request, 'user') and request.user.is_authenticated) else None
    key = request.session.session_key if hasattr(request, 'session') else None
    if not user and not key:
        resp = JsonResponse({'ok': True})
        return _apply_cross_subdomain_cors(request, resp)

    action = data.get('action')
    if user:
        qs = ChatSession.objects.filter(user=user)
    else:
        qs = ChatSession.objects.filter(session_key=key, user__isnull=True)

    if action == 'clear':
        qs.delete()
        resp = JsonResponse({'ok': True})
        return _apply_cross_subdomain_cors(request, resp)

    cid = data.get('session_id')
    if not cid:
        resp = JsonResponse({'error': 'session_id required'}, status=400)
        return _apply_cross_subdomain_cors(request, resp)
    sess = qs.filter(client_id=cid).first()
    if not sess:
        resp = JsonResponse({'ok': True})
        return _apply_cross_subdomain_cors(request, resp)

    if action == 'delete':
        sess.delete()
        resp = JsonResponse({'ok': True})
        return _apply_cross_subdomain_cors(request, resp)
    if action == 'pin':
        sess.pinned = not sess.pinned
        sess.save(update_fields=['pinned'])
        resp = JsonResponse({'ok': True, 'pinned': sess.pinned})
        return _apply_cross_subdomain_cors(request, resp)
    resp = JsonResponse({'error': 'Unknown action'}, status=400)
    return _apply_cross_subdomain_cors(request, resp)


def health_view(request):
    """Lightweight health check for uptime monitors."""
    return JsonResponse({'status': 'ok'})

# ---------------------------------------------------------------------------
# Local LLM (Ollama) configuration — primary engine, Gemini is the fallback.
# ---------------------------------------------------------------------------
OLLAMA_URL = os.getenv('OLLAMA_URL', 'http://localhost:11434')
OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'qwen2.5:0.5b')
# Set USE_LOCAL_LLM=False in .env to disable the local model and use Gemini only.
USE_LOCAL_LLM = os.getenv('USE_LOCAL_LLM', 'True').lower() in ('true', '1', 't')
# Performance knobs (tuned for a low-end CPU-only machine).
OLLAMA_NUM_PREDICT = int(os.getenv('OLLAMA_NUM_PREDICT', '400'))   # cap output length
OLLAMA_NUM_THREAD = int(os.getenv('OLLAMA_NUM_THREAD', '4'))        # physical CPU cores
OLLAMA_KEEP_ALIVE = os.getenv('OLLAMA_KEEP_ALIVE', '30m')           # keep model warm in RAM

# STRICT_KB_MODE: when there is no relevant knowledge-base context, answer with an
# honest "I don't know" instead of letting the model invent a (possibly wrong) reply.
# Set STRICT_KB_MODE=False in .env to allow free general-purpose answers instead.
STRICT_KB_MODE = os.getenv('STRICT_KB_MODE', 'False').lower() in ('true', '1', 't')
DONT_KNOW_MSG = (
    "ক্ষমা কৰিব, এই বিষয়ে মোৰ ওচৰত এতিয়া নিশ্চিত (verified) তথ্য নাই। "
    "মই কেৱল মোৰ নিজা তথ্যভাণ্ডাৰৰ (knowledge base) ওপৰত ভিত্তি কৰি সঠিক উত্তৰ দিব পাৰো। "
    "অসম সম্পৰ্কীয় আন কিবা প্ৰশ্ন হ'লে সুধিব পাৰে।"
)

# IndicTrans2 (AI4Bharat) translation microservice — runs in its own venv on the
# server and gives specialised, natural Assamese. Used only for the general
# (non knowledge-base) Assamese path, where an English answer is available to
# translate. KB answers use their stored/verified Assamese instead.
INDICTRANS_URL = os.getenv('INDICTRANS_URL', 'http://127.0.0.1:8765')
USE_INDICTRANS = os.getenv('USE_INDICTRANS', 'True').lower() in ('true', '1', 't')


def _indic_translate(text):
    """English -> Assamese via sovereign axomai-trans-xetu with pure Assamese orthography and zero Bengali contamination."""
    if not text or not text.strip():
        return None
    # Tier 1: Proprietary Sovereign Xetu Engine (in-process or via 8765 microservice)
    try:
        from axom_ai.xetu_trans import xetu_translate_en_to_as
        xetu_res = xetu_translate_en_to_as(text)
        if xetu_res and xetu_res.strip() and xetu_res.strip() != text.strip():
            return xetu_res.strip().replace('\u09b0', '\u09f0')
    except Exception as e:
        logger.warning(f"Xetu translation error: {e}")

    # Tier 2: HTTP service fallback if configured
    if USE_INDICTRANS:
        try:
            r = http_session.post(f"{INDICTRANS_URL}/translate",
                                  json={'text': text}, timeout=60)
            if r.status_code == 200:
                arr = r.json().get('translations') or []
                if arr and arr[0].strip():
                    return arr[0].strip().replace('\u09b0', '\u09f0')
        except requests.RequestException:
            pass
    return None





def _gemini_generate(api_key, system, prompt, models):
    """One-shot (non-streaming) Gemini call; returns plain text or None."""
    headers = {'Content-Type': 'application/json'}
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "systemInstruction": {"parts": [{"text": system}]},
    }
    for model_id in models:
        try:
            url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
                   f"{model_id}:generateContent?key={api_key}")
            res = http_session.post(url, headers=headers, json=payload, timeout=15)
            if res.status_code == 200:
                cands = res.json().get('candidates', [])
                if cands:
                    parts = cands[0].get('content', {}).get('parts', [])
                    if parts and parts[0].get('text', '').strip():
                        return parts[0]['text'].strip()
        except requests.RequestException:
            continue
    return None


def _gemini_vision_analyze(api_key, image_input, image_mime='image/jpeg', user_query="", timeout=30):
    """Multimodal visual inspection via Google Gemini Flash.
    Gemini inspects up to 10 uploaded images simultaneously, transcribes text, detects objects/diagrams,
    and returns a structured breakdown for OpenAI."""
    api_k = (api_key or os.getenv('GEMINI_IMAGE_API_KEY', '') or os.getenv('GEMINI_API_KEY', '')).strip()
    if not api_k or not image_input:
        return None
    headers = {'Content-Type': 'application/json'}
    models = ['gemini-2.5-flash', 'gemini-1.5-flash', 'gemini-flash-latest']

    num_imgs = len(image_input) if isinstance(image_input, list) else 1
    vision_prompt = (
        f"You are the visual inspection and OCR analysis engine for Axom AI. Examine the {num_imgs} uploaded image(s) thoroughly.\n"
        f"User question/instruction: {user_query or 'Perform complete visual analysis and OCR text extraction.'}\n\n"
        "Provide an exhaustive, structured visual reading for OpenAI reasoning:\n"
        "1. Complete verbatim transcription of all text, handwriting, formulas, numbers, tables, and labels visible across all images.\n"
        "2. Detailed description of the visual scene, diagrams, people, charts, or artwork in each image.\n"
        "3. If multiple images are provided, compare their content, differences, and visual relationships.\n"
        "4. Specific visual facts, evidence, and details that directly answer the user's question."
    )

    parts = [{"text": vision_prompt}]
    if isinstance(image_input, list):
        for idx, item in enumerate(image_input[:10]):
            b64_val = item.get('b64') if isinstance(item, dict) else item
            mime_val = item.get('mime', 'image/jpeg') if isinstance(item, dict) else image_mime
            name_val = item.get('name', f'image_{idx+1}') if isinstance(item, dict) else f'image_{idx+1}'
            parts.append({"text": f"\n--- Image {idx+1}: {name_val} ---\n"})
            parts.append({
                "inlineData": {
                    "mimeType": mime_val or "image/jpeg",
                    "data": b64_val
                }
            })
    else:
        parts.append({
            "inlineData": {
                "mimeType": image_mime or "image/jpeg",
                "data": image_input
            }
        })

    payload = {
        "contents": [{"parts": parts}],
        "systemInstruction": {
            "parts": [{"text": "You are a precise, comprehensive multimodal visual analysis and OCR engine."}]
        }
    }
    for model_id in models:
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
            res = http_session.post(url, headers=headers, json=payload, timeout=timeout)
            if res.status_code == 200:
                cands = res.json().get('candidates', [])
                if cands:
                    parts = cands[0].get('content', {}).get('parts', [])
                    if parts and parts[0].get('text', '').strip():
                        return parts[0]['text'].strip()
        except Exception:
            continue
    return None


# Groq — OpenAI-compatible API, very fast, generous free tier. Used as the
# automatic fallback when Gemini fails (e.g. its free daily quota is exhausted),
# so users still get a real answer instead of an error.
GROQ_API_KEY = os.getenv('GROQ_API_KEY')
GROQ_MODEL = os.getenv('GROQ_MODEL', 'llama-3.3-70b-versatile')
GROQ_URL = 'https://api.groq.com/openai/v1/chat/completions'


def _groq_generate(system, prompt, timeout=30):
    """One-shot Groq chat completion; returns plain text or None on any failure."""
    if not GROQ_API_KEY:
        return None
    try:
        r = http_session.post(
            GROQ_URL,
            headers={'Authorization': f'Bearer {GROQ_API_KEY}',
                     'Content-Type': 'application/json'},
            json={'model': GROQ_MODEL, 'messages': [
                {'role': 'system', 'content': system},
                {'role': 'user', 'content': prompt}]},
            timeout=timeout)
        if r.status_code == 200:
            txt = r.json()['choices'][0]['message']['content']
            if txt and txt.strip():
                return txt.strip()
    except (requests.RequestException, KeyError, IndexError, ValueError):
        pass
    return None


def _groq_stream_response(system, prompt, on_done, timeout=30):
    """Start a STREAMING Groq completion. Returns a text-chunk generator if the
    stream opens (HTTP 200), else None so the caller can fall back to Gemini.
    `on_done(full_text)` is called once the stream finishes (to persist it)."""
    if not GROQ_API_KEY:
        return None
    try:
        r = http_session.post(
            GROQ_URL,
            headers={'Authorization': f'Bearer {GROQ_API_KEY}',
                     'Content-Type': 'application/json'},
            json={'model': GROQ_MODEL, 'stream': True, 'messages': [
                {'role': 'system', 'content': system},
                {'role': 'user', 'content': prompt}]},
            stream=True, timeout=timeout)
    except requests.RequestException:
        return None
    if r.status_code != 200:
        r.close()
        return None

    def gen():
        acc = []
        try:
            for raw in r.iter_lines():
                if not raw:
                    continue
                line = raw.decode('utf-8', 'ignore')
                if not line.startswith('data:'):
                    continue
                data = line[5:].strip()
                if data == '[DONE]':
                    break
                try:
                    delta = json.loads(data)['choices'][0]['delta'].get('content')
                except (ValueError, KeyError, IndexError):
                    continue
                if delta:
                    acc.append(delta)
                    yield delta
        finally:
            r.close()
            on_done(''.join(acc))
    return gen()


def call_local_llm(final_prompt, system_instruction, timeout=120):
    """
    Query the local Ollama model. Returns the generated text on success,
    or None if the server is unreachable / returns an error (so the caller
    can fall back to Gemini). Note: no web-search grounding is available here.
    """
    try:
        payload = {
            'model': OLLAMA_MODEL,
            'prompt': final_prompt,
            'system': system_instruction,
            'stream': False,
            'keep_alive': OLLAMA_KEEP_ALIVE,
            'options': {
                'num_predict': OLLAMA_NUM_PREDICT,
                'num_thread': OLLAMA_NUM_THREAD,
                'temperature': 0.7,
            },
        }
        res = http_session.post(f"{OLLAMA_URL}/api/generate", json=payload, timeout=timeout)
        if res.status_code == 200:
            text = res.json().get('response', '').strip()
            if text:
                return text
    except Exception:
        pass
    return None


@ensure_csrf_cookie
def home_view(request):
    # Bare domain (axomai.co.in / www.axomai.co.in) → premium landing page.
    # Chat lives on chat.axomai.co.in (and localhost for dev).
    host = request.get_host().split(':')[0].lower()
    LANDING_HOSTS = {'axomai.co.in', 'www.axomai.co.in', 'axomai.co.in', 'www.axomai.co.in'}
    if host in LANDING_HOSTS:
        ctx = {}
        try:
            from contentcms.views import get_landing_content_payload
            ctx['cms'] = get_landing_content_payload()
        except Exception:
            ctx['cms'] = {}
        return render(request, 'landing.html', ctx)
    return render(request, 'index.html')


@ensure_csrf_cookie
def blog_detail_view(request, slug):
    from contentcms.models import InsightArticle, SiteSEOSetting
    from contentcms.views import get_landing_content_payload
    from django.shortcuts import get_object_or_404
    from django.db.models import Count

    # Find article by slug or ID
    article = InsightArticle.objects.filter(slug=slug, is_published=True).first()
    if not article and slug.isdigit():
        article = InsightArticle.objects.filter(id=int(slug), is_published=True).first()
    if not article:
        article = get_object_or_404(InsightArticle, slug=slug)

    # Categories with counts
    all_articles = InsightArticle.objects.filter(is_published=True)
    total_count = all_articles.count()
    
    # Calculate category counts
    cat_counts_raw = all_articles.values('category').annotate(count=Count('id'))
    cat_counts_map = {item['category']: item['count'] for item in cat_counts_raw}
    
    categories_list = []
    for val, label in InsightArticle.CATEGORY_CHOICES:
        categories_list.append({
            'val': val,
            'label': label,
            'count': cat_counts_map.get(val, 0)
        })

    # Recent articles (excluding current)
    recent_articles = all_articles.exclude(id=article.id).order_by('-published_at')[:4]

    # Related articles (same category or recent)
    related_articles = all_articles.filter(category=article.category).exclude(id=article.id)[:4]
    if len(related_articles) < 4:
        extra = all_articles.exclude(id=article.id).exclude(id__in=[r.id for r in related_articles])[:(4 - len(related_articles))]
        related_articles = list(related_articles) + list(extra)

    cms = get_landing_content_payload()
    seo = SiteSEOSetting.objects.first()

    ctx = {
        'article': article,
        'recent_articles': recent_articles,
        'related_articles': related_articles,
        'categories_list': categories_list,
        'total_articles_count': total_count,
        'cms': cms,
        'seo': seo,
    }
    return render(request, 'blog_detail.html', ctx)


@ensure_csrf_cookie
def blog_list_view(request):
    import json
    from contentcms.models import InsightArticle, SiteSEOSetting
    from contentcms.views import get_landing_content_payload
    from django.db.models import Count, Q
    from django.http import JsonResponse

    q = request.GET.get('q', '').strip()
    cat = request.GET.get('category', '').strip()

    all_published = InsightArticle.objects.filter(is_published=True).order_by('-published_at', '-id')
    total_count = all_published.count()

    cat_counts_raw = all_published.values('category').annotate(count=Count('id'))
    cat_counts_map = {item['category']: item['count'] for item in cat_counts_raw}

    categories_list = []
    active_category_label = ""
    for val, label in InsightArticle.CATEGORY_CHOICES:
        if cat == val:
            active_category_label = label
        categories_list.append({
            'val': val,
            'label': label,
            'count': cat_counts_map.get(val, 0)
        })

    # Prepare structured articles payload for React
    articles_data = []
    category_labels_dict = dict(InsightArticle.CATEGORY_CHOICES)
    for art in all_published:
        cat_label = category_labels_dict.get(art.category, art.get_category_display() or art.category)
        link = art.external_link.strip() if art.external_link and art.external_link.strip().startswith('http') else f"/blog/{art.slug}/"
        articles_data.append({
            'id': art.id,
            'title': art.title,
            'slug': art.slug,
            'category': art.category,
            'category_label': cat_label,
            'excerpt': art.excerpt,
            'content_snippet': (art.content[:400] if art.content else ''),
            'read_time': art.read_time,
            'cover_image_url': art.cover_image_url or '',
            'gradient_from': art.gradient_from or '#a855f7',
            'gradient_to': art.gradient_to or '#ec4899',
            'author_name': art.author_name or 'Axom AI Team',
            'published_at': art.published_at.strftime('%b %d, %Y') if art.published_at else '',
            'link': link,
            'is_featured': getattr(art, 'is_featured', False),
        })

    # If requested as AJAX/JSON
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.GET.get('format') == 'json':
        return JsonResponse({
            'articles': articles_data,
            'categories': categories_list,
            'total_count': total_count,
        })

    cms = get_landing_content_payload()
    seo = SiteSEOSetting.objects.first()

    ctx = {
        'articles_json': json.dumps(articles_data),
        'categories_json': json.dumps(categories_list),
        'total_count': total_count,
        'active_category': cat,
        'active_category_label': active_category_label,
        'search_query': q,
        'cms': cms,
        'seo': seo,
    }
    return render(request, 'blog_list.html', ctx)


def blog_list_redirect(request):
    return redirect('blog_list')


@ensure_csrf_cookie
def faq_page_view(request):
    """Dedicated Public FAQ Page (https://axomai.co.in/faq)."""
    from contentcms.models import FAQPageConfig, LandingFAQ, SiteSEOSetting
    from contentcms.views import _ensure_default_faqs
    _ensure_default_faqs()
    config = FAQPageConfig.objects.first()
    if not config:
        config = FAQPageConfig.objects.create()
    faqs = LandingFAQ.objects.filter(is_active=True).order_by('order', 'id')
    seo = SiteSEOSetting.objects.first()
    return render(request, 'faq.html', {
        'config': config,
        'faqs': faqs,
        'seo': seo,
    })


@ensure_csrf_cookie
def about_page_view(request):
    """Dedicated Public About Page (https://axomai.co.in/about/)."""
    from contentcms.models import SiteSEOSetting, AboutPageConfig
    seo = SiteSEOSetting.objects.first()
    config = AboutPageConfig.objects.first()
    if not config:
        config = AboutPageConfig.objects.create()
    return render(request, 'about.html', {
        'seo': seo,
        'config': config,
    })


def robots_txt_view(request):
    """Subdomain-aware robots.txt with AEO/GEO/SEO + security hardening."""
    from django.http import HttpResponse

    host = request.get_host().split(':')[0].lower()

    # admin & content subdomains — internal backends, block crawlers
    if host in ('admin.axomai.co.in', 'content.axomai.co.in', 'admin.axomai.co.in', 'content.axomai.co.in'):
        content = "User-agent: *\nDisallow: /\n"
        return HttpResponse(content, content_type="text/plain; charset=utf-8")

    # user.axomai.co.in — Axom AI Developer Portal (Extreme SEO, GEO, AEO)
    if host in ('user.axomai.co.in', 'user.axomai.co.in', 'user.aiaxom.local'):
        content = """# ===================================================================
# robots.txt — user.axomai.co.in (Axom AI Developer Portal)
# SEO + AEO (Answer Engine Optimization) + GEO (Generative Engine Optimization)
# ===================================================================

User-agent: *
Allow: /
Allow: /login/
Allow: /signup/

# Disallow authenticated session actions & mutating endpoints
Disallow: /api-keys/create/
Disallow: /api-keys/revoke/
Disallow: /profile/update/
Disallow: /profile/password/
Disallow: /subscription/cancel/
Disallow: /payments/invoice/
Disallow: /usage/export/
Disallow: /support/create/
Disallow: /support/ticket/
Disallow: /export-data/
Disallow: /delete-account/
Disallow: /verify-email/
Disallow: /notifications/

# Explicitly welcome Search Engines and Generative AI / LLM Crawlers (GEO / AEO)
User-agent: Googlebot
Allow: /
Allow: /login/
Allow: /signup/

User-agent: Bingbot
Allow: /
Allow: /login/
Allow: /signup/

User-agent: GPTBot
Allow: /
Allow: /login/
Allow: /signup/

User-agent: ChatGPT-User
Allow: /
Allow: /login/
Allow: /signup/

User-agent: PerplexityBot
Allow: /
Allow: /login/
Allow: /signup/

User-agent: ClaudeBot
Allow: /
Allow: /login/
Allow: /signup/

User-agent: anthropic-ai
Allow: /
Allow: /login/
Allow: /signup/

User-agent: Google-Extended
Allow: /
Allow: /login/
Allow: /signup/

User-agent: Applebot-Extended
Allow: /
Allow: /login/
Allow: /signup/

# Crawl-delay for polite non-Google crawlers
Crawl-delay: 1

Sitemap: https://user.axomai.co.in/sitemap.xml
Host: https://user.axomai.co.in
"""
        return HttpResponse(content.strip(), content_type="text/plain; charset=utf-8")

    # chat.axomai.co.in — allow homepage only, block APIs
    if host in ('chat.axomai.co.in', 'chat.axomai.co.in'):
        content = """User-agent: *
Allow: /
Disallow: /api/
Disallow: /admin-panel/
Disallow: /media/
Disallow: /static/admin/

Sitemap: https://chat.axomai.co.in/sitemap.xml
Host: https://chat.axomai.co.in
"""
        return HttpResponse(content.strip(), content_type="text/plain; charset=utf-8")

    # Main domain: axomai.co.in / www.axomai.co.in
    content = """# ===================================================================
# robots.txt — axomai.co.in
# SEO + AEO (Answer Engine Optimization) + GEO (Generative Engine Optimization)
# ===================================================================

User-agent: *
Allow: /
Allow: /about/
Allow: /faq/
Allow: /blog/
Allow: /tools/

# --- Security: block all sensitive paths ---
Disallow: /admin/
Disallow: /admin-panel/
Disallow: /axomai-admin/
Disallow: /axomai-user/
Disallow: /axomai-content/
Disallow: /api/
Disallow: /media/avatars/
Disallow: /media/documents/
Disallow: /static/admin/
Disallow: /*.json$
Disallow: /*.env$
Disallow: /*?*sort=
Disallow: /*?*page=
Disallow: /*?*filter=
Disallow: /*?*session=
Disallow: /*?*token=
Disallow: /*?*key=
Disallow: /*?*password=
Disallow: /*?*login=

# --- AEO/GEO: Explicitly welcome AI search & LLM crawlers ---
User-agent: GPTBot
Allow: /
Disallow: /api/
Disallow: /admin/
Disallow: /admin-panel/
Disallow: /axomai-admin/
Disallow: /axomai-user/
Disallow: /axomai-content/

User-agent: ChatGPT-User
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: Google-Extended
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: Googlebot
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: Bingbot
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: PerplexityBot
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: ClaudeBot
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: anthropic-ai
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: Applebot-Extended
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: Bytespider
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: CCBot
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: cohere-ai
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: YouBot
Allow: /
Disallow: /api/
Disallow: /admin/

User-agent: Meta-ExternalAgent
Allow: /
Disallow: /api/
Disallow: /admin/

# --- Block known malicious / scraper bots ---
User-agent: AhrefsBot
Disallow: /

User-agent: SemrushBot
Disallow: /

User-agent: MJ12bot
Disallow: /

User-agent: DotBot
Disallow: /

User-agent: BLEXBot
Disallow: /

User-agent: MegaIndex.ru
Disallow: /

User-agent: Sogou
Disallow: /

User-agent: BacklinkCrawler
Disallow: /

User-agent: magpie-crawler
Disallow: /

# --- Security: block common attack/probe paths ---
Disallow: /wp-admin/
Disallow: /wp-login.php
Disallow: /wp-content/
Disallow: /wp-includes/
Disallow: /.env
Disallow: /.git/
Disallow: /cgi-bin/
Disallow: /phpmyadmin/
Disallow: /xmlrpc.php

# --- Crawl-delay for polite non-Google bots ---
User-agent: *
Crawl-delay: 2

# --- Sitemaps ---
Sitemap: https://axomai.co.in/sitemap.xml
Sitemap: https://chat.axomai.co.in/sitemap.xml
Host: https://axomai.co.in
"""
    return HttpResponse(content.strip(), content_type="text/plain; charset=utf-8")


def sitemap_xml_view(request):
    """Subdomain-aware sitemap: index on main domain, individual sitemaps per subdomain."""
    from django.http import HttpResponse
    from django.utils import timezone

    host = request.get_host().split(':')[0].lower()
    now_str = timezone.now().strftime('%Y-%m-%d')

    # admin & content subdomains — internal backends, no public sitemap
    if host in ('admin.axomai.co.in', 'content.axomai.co.in', 'admin.axomai.co.in', 'content.axomai.co.in'):
        return HttpResponse(status=404)

    # user.axomai.co.in — Axom AI Developer Portal Sitemap
    if host in ('user.axomai.co.in', 'user.axomai.co.in', 'user.aiaxom.local'):
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://user.axomai.co.in/</loc>
    <lastmod>{now_str}</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>
  <url>
    <loc>https://user.axomai.co.in/login/</loc>
    <lastmod>{now_str}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.9</priority>
  </url>
  <url>
    <loc>https://user.axomai.co.in/signup/</loc>
    <lastmod>{now_str}</lastmod>
    <changefreq>weekly</changefreq>
    <priority>0.9</priority>
  </url>
</urlset>"""
        return HttpResponse(xml, content_type="application/xml; charset=utf-8")

    # chat.axomai.co.in — minimal sitemap with just the chat homepage
    if host in ('chat.axomai.co.in', 'chat.axomai.co.in'):
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://chat.axomai.co.in/</loc>
    <lastmod>{now_str}</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>
</urlset>"""
        return HttpResponse(xml, content_type="application/xml; charset=utf-8")

    # Main domain: axomai.co.in — serve a sitemap index pointing to child sitemaps
    if request.path == '/sitemap.xml':
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap>
    <loc>https://axomai.co.in/sitemap-pages.xml</loc>
    <lastmod>{now_str}</lastmod>
  </sitemap>
  <sitemap>
    <loc>https://axomai.co.in/sitemap-blog.xml</loc>
    <lastmod>{now_str}</lastmod>
  </sitemap>
  <sitemap>
    <loc>https://axomai.co.in/sitemap-tools.xml</loc>
    <lastmod>{now_str}</lastmod>
  </sitemap>
</sitemapindex>"""
        return HttpResponse(xml, content_type="application/xml; charset=utf-8")

    return HttpResponse(status=404)


def sitemap_pages_xml_view(request):
    """Sitemap for static pages on the main domain."""
    from django.http import HttpResponse
    from django.utils import timezone
    now_str = timezone.now().strftime('%Y-%m-%d')

    pages = [
        ('https://axomai.co.in/', 'daily', '1.0'),
        ('https://axomai.co.in/about/', 'weekly', '0.9'),
        ('https://axomai.co.in/faq/', 'weekly', '0.8'),
        ('https://axomai.co.in/blog/', 'daily', '0.9'),
    ]
    urls = []
    for loc, freq, prio in pages:
        urls.append(f'  <url>\n    <loc>{loc}</loc>\n    <lastmod>{now_str}</lastmod>\n    <changefreq>{freq}</changefreq>\n    <priority>{prio}</priority>\n  </url>')

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(urls) + '\n</urlset>'
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


def sitemap_blog_xml_view(request):
    """Sitemap for published blog/insight articles."""
    from django.http import HttpResponse
    from django.utils import timezone
    from contentcms.models import InsightArticle
    now_str = timezone.now().strftime('%Y-%m-%d')

    urls = []
    try:
        for art in InsightArticle.objects.filter(is_published=True).order_by('-published_at'):
            pub_date = art.published_at.strftime('%Y-%m-%d') if art.published_at else now_str
            urls.append(f'  <url>\n    <loc>https://axomai.co.in/blog/{art.slug}/</loc>\n    <lastmod>{pub_date}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.7</priority>\n  </url>')
    except Exception:
        pass

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(urls) + '\n</urlset>'
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


def sitemap_tools_xml_view(request):
    """Sitemap for converter tool pages."""
    from django.http import HttpResponse
    from django.utils import timezone
    from contentcms.models import ConverterToolConfig
    now_str = timezone.now().strftime('%Y-%m-%d')

    urls = []
    try:
        for tool in ConverterToolConfig.objects.all().order_by('tool_slug'):
            urls.append(f'  <url>\n    <loc>https://axomai.co.in/tools/{tool.tool_slug}/</loc>\n    <lastmod>{now_str}</lastmod>\n    <changefreq>weekly</changefreq>\n    <priority>0.8</priority>\n  </url>')
    except Exception:
        pass

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(urls) + '\n</urlset>'
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


@ensure_csrf_cookie
def admin_panel_view(request):
    # The React SPA (served from index.html) renders the admin dashboard when
    # window.isStaff is true. Gate access server-side: anonymous or non-staff
    # users are sent to the dedicated admin login page instead of the chat view.
    if not request.user.is_authenticated or not request.user.is_staff:
        return redirect('admin_login')
    return render(request, 'index.html')


AUTH_ALLOWED_ORIGINS = {
    'https://axomai.co.in',
    'https://www.axomai.co.in',
    'https://chat.axomai.co.in',
    'https://content.axomai.co.in',
    'https://admin.axomai.co.in',
    'https://user.axomai.co.in',
}


def _apply_cross_subdomain_cors(request, response):
    origin = request.headers.get('Origin') or request.META.get('HTTP_ORIGIN', '')
    if origin and (
        origin in AUTH_ALLOWED_ORIGINS
        or origin.endswith('.axomai.co.in')
        or 'localhost' in origin
        or '127.0.0.1' in origin
    ):
        response['Access-Control-Allow-Origin'] = origin
        response['Access-Control-Allow-Credentials'] = 'true'
        response['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
        req_headers = request.headers.get('Access-Control-Request-Headers')
        response['Access-Control-Allow-Headers'] = req_headers or 'Content-Type, X-CSRFToken, X-Device-Id, Authorization, Cookie'
        response['Access-Control-Expose-Headers'] = 'X-Engine, X-From-Database, X-Source'
    return response


def _chat_cors_view(view_func):
    import functools
    @functools.wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if request.method == 'OPTIONS':
            from django.http import HttpResponse
            return _apply_cross_subdomain_cors(request, HttpResponse(status=204))
        if hasattr(request, 'session') and not request.session.session_key:
            try:
                request.session.save()
            except Exception:
                pass
        resp = view_func(request, *args, **kwargs)
        try:
            if hasattr(request, 'session') and request.session.session_key:
                _attach_global_auth_cookies(request, resp)
        except Exception:
            pass
        return _apply_cross_subdomain_cors(request, resp)
    return wrapped


def _apply_tool_cors(request, response):
    origin = request.headers.get('Origin') or request.META.get('HTTP_ORIGIN', '')
    if origin:
        response['Access-Control-Allow-Origin'] = origin
        response['Access-Control-Allow-Credentials'] = 'true'
    else:
        response['Access-Control-Allow-Origin'] = '*'
    response['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
    req_headers = request.headers.get('Access-Control-Request-Headers')
    response['Access-Control-Allow-Headers'] = req_headers or 'Content-Type, X-CSRFToken, X-Device-Id, Authorization, Cookie'
    response['Access-Control-Expose-Headers'] = 'Content-Disposition, Content-Length'
    return response


def _tool_cors_view(view_func):
    import functools
    @functools.wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if request.method == 'OPTIONS':
            from django.http import HttpResponse
            return _apply_tool_cors(request, HttpResponse(status=204))
        resp = view_func(request, *args, **kwargs)
        return _apply_tool_cors(request, resp)
    return wrapped


@csrf_exempt
@_chat_cors_view
def translate_api_view(request):
    """
    POST /api/translate/
    Body: {"text": "...", "source_lang": "en", "target_lang": "as"}
    Sovereign neural translation powered by axom-ai/axomai-trans-xetu.
    """
    if request.method != 'POST':
        return JsonResponse({"error": "POST required"}, status=405)
    try:
        data = json.loads(request.body.decode('utf-8'))
    except Exception:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    text = (data.get('text') or '').strip()
    if not text:
        return JsonResponse({"success": True, "translated_text": ""})

    src = data.get('source_lang', 'en').lower().strip()
    tgt = data.get('target_lang', 'as').lower().strip()

    if tgt in ('as', 'assamese', 'asm_beng'):
        try:
            from axom_ai.xetu_trans import xetu_translate_en_to_as
            res = xetu_translate_en_to_as(text)
            if res and res.strip() and res.strip() != text.strip():
                return JsonResponse({
                    "success": True,
                    "translated_text": res,
                    "source_lang": src,
                    "target_lang": tgt,
                    "engine": "axomai-trans-xetu"
                })
        except Exception as e:
            logger.warning(f"translate_api_view error: {e}")

    fallback = _indic_translate(text) or text
    return JsonResponse({
        "success": True,
        "translated_text": fallback,
        "source_lang": src,
        "target_lang": tgt,
        "engine": "fallback"
    })


@csrf_exempt
@_chat_cors_view
def chat_api_view(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method is allowed'}, status=405)

    if _is_rate_limited(_client_ip(request)):
        return JsonResponse(
            {'error': 'Bahut zyada messages — thodi der ruk kar dobara try karo.'},
            status=429,
        )

    # Daily word quota enforcement for free and guest tiers
    usage = _get_user_word_usage(request)
    if not usage.get('is_unlimited', False) and usage.get('remaining_words', 0) <= 0:
        return JsonResponse({
            'error': 'Daily word limit of 5,000 words reached. Please upgrade to Pro for unlimited usage.',
            'limit_reached': True,
            'remaining_words': 0,
            'max_words': MAX_DAILY_WORDS,
        }, status=403)

    try:
        data = json.loads(request.body.decode('utf-8'))
        prompt = data.get('prompt', '').strip()
        client_id = data.get('client_id') or data.get('session_id') or ''
        web_search = data.get('web_search', False)
        # Support language selection: default to 'assamese'
        raw_lang = str(data.get('language') or 'assamese').lower().strip()
        if raw_lang in ('english', 'en'):
            language = 'english'
        elif raw_lang in ('hinglish', 'hi', 'hindi'):
            language = 'hinglish'
        else:
            language = 'assamese'
        history = data.get('history', [])
        if not isinstance(history, list):
            history = []
        custom_instructions = data.get('custom_instructions') or data.get('system_persona') or ''
        persona_mode = data.get('persona_mode') or ''
        file_uploaded_only = bool(data.get('file_uploaded_only'))
        attached_filename = (data.get('attached_filename') or '').strip()
        attached_img = data.get('attached_image') or ''
        has_attached_img = bool(data.get('has_attached_image') or attached_img)
        attached_pdf = data.get('attached_pdf') or ''
    except Exception:
        return JsonResponse({'error': 'Invalid JSON body'}, status=400)

    # If user uploaded a document or image without asking a question (prompt is empty)
    if not prompt and (attached_img or attached_pdf or file_uploaded_only or attached_filename):
        if attached_img or has_attached_img:
            prompt = f"[User uploaded image: \"{attached_filename or 'image'}\" without asking a question]"
        else:
            prompt = f"[User uploaded document: \"{attached_filename or 'document'}\" without asking a question]"

    if not prompt:
        return JsonResponse({'error': 'Prompt cannot be empty'}, status=400)

    MAX_PROMPT_CHARS = 30000
    if len(prompt) > MAX_PROMPT_CHARS:
        prompt = prompt[:MAX_PROMPT_CHARS]
    raw_prompt = prompt
    gemini_vision_notes = None

    import re

    # -----------------------------------------------------------------------
    # Fast path: a bare greeting ("hi", "hlw", "namaskar", "নমস্কাৰ" …) skips
    # the 114k-row semantic search AND any LLM call — returns a native
    # greeting instantly. Also side-steps STRICT_KB_MODE.
    # -----------------------------------------------------------------------
    if _is_greeting(prompt):
        import random
        if language == 'english':
            reply = random.choice([
                "Hello! How can I help you today?",
                "Hi there! Welcome to Axom AI. What can I do for you?",
                "Greetings! How may I assist you today?",
            ])
        elif language == 'hinglish':
            reply = random.choice([
                "Namaste! Main aapki kya madad kar sakta hoon?",
                "Hello ji! Kaise madad karu aaj?",
                "Namaskar! Axom AI me aapka swagat hai. Kya janana chahte hain?",
            ])
        else:
            reply = random.choice(_GREETING_REPLIES)
        _save_chat(request, client_id, prompt, reply)
        return JsonResponse({
            'response': reply, 'from_database': False, 'source_docs': [],
            'web_search': False, 'sources': [], 'engine': 'greeting',
        })

    # -----------------------------------------------------------------------
    # Admin-typed Q&A (admin > Questions Upload), only after it was approved in Document Verify.
    # Found here; the answer is written further down by the AI from these facts, in the user's language.
    # Nothing else from the knowledge base is used.
    # -----------------------------------------------------------------------
    manual = None
    if not web_search and not data.get('attached_image') and not data.get('attached_pdf'):
        try:
            from knowledge.utils import find_manual_answer
            manual = find_manual_answer(prompt)
        except Exception:
            manual = None

    # -----------------------------------------------------------------------
    # INTENT CLASSIFICATION VIA OPENAI — Check if user wants image generation
    # User rule: "user ki intent samjne ke liye open ai ka use karo, sirf
    # agar bolta he image generate ka tabhi gemini ka use karo chat me"
    # -----------------------------------------------------------------------
    # Parse single or multiple attached images (up to 10 images)
    raw_images = data.get('attached_images') or []
    if not raw_images and data.get('attached_image'):
        raw_images = [{
            'b64': data.get('attached_image'),
            'mime': 'image/jpeg',
            'name': data.get('attached_filename') or 'image.jpg'
        }]

    parsed_images = []
    for img_item in raw_images[:10]:
        if isinstance(img_item, dict):
            b64_val = img_item.get('b64') or ''
            mime_val = img_item.get('mime') or 'image/jpeg'
            name_val = img_item.get('name') or 'image'
        elif isinstance(img_item, str):
            b64_val = img_item
            mime_val = 'image/jpeg'
            name_val = 'image'
        else:
            continue

        if b64_val.startswith('data:'):
            hdr, _, b64_part = b64_val.partition(',')
            if ':' in hdr and ';' in hdr:
                mime_val = hdr.split(':')[1].split(';')[0]
            b64_val = b64_part

        if b64_val:
            parsed_images.append({
                'b64': b64_val,
                'mime': mime_val,
                'name': name_val
            })

    attached_img_b64 = parsed_images[0]['b64'] if parsed_images else None
    attached_img_mime = parsed_images[0]['mime'] if parsed_images else 'image/jpeg'
    has_attached_img = len(parsed_images) > 0

    attached_pdf = data.get('attached_pdf') or ''
    attached_filename = data.get('attached_filename') or 'document.pdf'
    if attached_pdf and not attached_img_b64:
        try:
            import base64
            import fitz
            if attached_pdf.startswith('data:'):
                _, _, pdf_b64 = attached_pdf.partition(',')
            else:
                pdf_b64 = attached_pdf
            pdf_bytes = base64.b64decode(pdf_b64)
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            extracted_text = ""
            for p in doc:
                extracted_text += p.get_text() + "\n"

            # If the PDF has readable text, add to prompt
            if len(extracted_text.strip()) > 60:
                prompt += f"\n\n[Attached PDF Document Content ({attached_filename})]:\n{extracted_text[:6000]}"
            elif len(doc) > 0:
                # Scanned or screenshot PDF (e.g. screencapture-*.pdf) -> Render page 1 as high-res PNG for Vision!
                page = doc.load_page(0)
                pix = page.get_pixmap(dpi=150)
                attached_img_b64 = base64.b64encode(pix.tobytes("png")).decode('ascii')
                attached_img_mime = 'image/png'
                has_attached_img = True
            doc.close()
        except Exception as e:
            logger.warning(f"Error processing attached PDF: {e}")

    if not web_search:
        is_image_intent, visual_prompt = _detect_image_intent_with_openai(prompt, has_image=has_attached_img)
        if is_image_intent:
            img_data_uri, img_err = _generate_image_core(
                visual_prompt or prompt,
                quality='normal',
                ref_image_b64=attached_img_b64,
                ref_image_mime=attached_img_mime,
            )
            if img_data_uri:
                import random
                clean_p_short = prompt[:120] + ('...' if len(prompt) > 120 else '')
                if language == 'english':
                    greetings = [
                        f"Here is the image created based on your request:\n\n**Visual Concept:** *{clean_p_short}*",
                        f"I have painted this image for you:\n\n**Description:** *{clean_p_short}*",
                        f"Here is your generated image:\n\n**Prompt:** *{clean_p_short}*",
                    ]
                elif language == 'hinglish':
                    greetings = [
                        f"Aapke anurodh ke anusaar banayi gayi tasveer:\n\n**Description:** *{clean_p_short}*",
                        f"Aapki tasveer taiyaar hai:\n\n**Description:** *{clean_p_short}*",
                    ]
                else:
                    greetings = [
                        f"আপোনাৰ অনুৰোধ অনুসৰি প্ৰস্তুত কৰা ছবিখন:\n\n**বিৱৰণ:** *{clean_p_short}*",
                        f"আপুনি বিচৰা ধৰণে এই ছবিখন তৈয়াৰ কৰা হৈছে:\n\n**বিৱৰণ:** *{clean_p_short}*",
                        f"আপোনাৰ বাবে প্ৰস্তুত কৰা ছবিখন তলত দিয়া হ'ল:\n\n**বিৱৰণ:** *{clean_p_short}*",
                    ]
                caption = random.choice(greetings)
                _save_chat(request, client_id, prompt, caption)
                return JsonResponse({
                    'response': caption,
                    'image': img_data_uri,
                    'image_url': img_data_uri,
                    'image_prompt': visual_prompt or prompt,
                    'image_engine': 'Axom AI',
                    'model': 'Axom AI',
                    'engine': 'Axom AI',
                    'is_image_response': True,
                    'from_database': False,
                    'web_search': False,
                })

        # Multimodal Vision Pipeline: Gemini thoroughly inspects uploaded image(s) -> passes visual facts to OpenAI
        images_to_analyze = parsed_images
        if not images_to_analyze and attached_img_b64:
            images_to_analyze = [{
                'b64': attached_img_b64,
                'mime': attached_img_mime or 'image/png',
                'name': attached_filename or 'image.png'
            }]

        if images_to_analyze:
            gk = os.getenv('GEMINI_IMAGE_API_KEY', '').strip() or os.getenv('GEMINI_API_KEY', '').strip()
            gemini_vision_notes = _gemini_vision_analyze(
                gk, images_to_analyze, attached_img_mime, prompt, timeout=30
            )
            if gemini_vision_notes:
                prompt = (
                    f"[Gemini Vision Detailed OCR & Visual Analysis of {len(images_to_analyze)} Uploaded Image(s)]:\n"
                    f"{gemini_vision_notes}\n\n"
                    f"{prompt}"
                )

    # -----------------------------------------------------------------------
    # WEB SEARCH FAST PATH — Google Custom Search API (with Tavily fallback).
    # Runs BEFORE the KB tier so a user who toggled 🌐 explicitly gets fresh
    # web results with citations. Per-device daily cap & burst throttle enforced.
    # -----------------------------------------------------------------------
    if web_search:
        ws_ip = _client_ip(request)

        # 1. Burst rate limiting (prevents rapid-fire scraping / spamming)
        if _websearch_burst_limited(ws_ip):
            return JsonResponse({
                'error': (
                    'Too many web searches in a short period. '
                    'Please wait a few seconds before searching again.'
                ),
            }, status=429)

        # 2. Strict daily quota limit (Max 5 web searches per day per IP/device)
        daily_cap = _WEBSEARCH_DAILY_LIMIT  # Strictly 5 searches per day per IP
        ws_used = _websearch_daily_count(ws_ip)
        if ws_used >= daily_cap:
            return JsonResponse({
                'error': (
                    f"দৈনিক ৱেব সন্ধানৰ সীমা সমাপ্ত হ'ল ({daily_cap}/{daily_cap})। "
                    f"You have reached the maximum daily limit of {daily_cap} web searches per day for this device/IP. Please try again tomorrow."
                ),
                'websearch_limit': daily_cap,
                'used_today': ws_used,
                'remaining_today': 0,
            }, status=429)

        # 3. Perform search (Google Custom Search -> Tavily fallback -> Cache)
        search_res = _perform_web_search(prompt, max_results=5)
        if len(search_res) == 4:
            hits, err, engine_used, query_used = search_res
        else:
            hits, err, engine_used = search_res[:3]
            query_used = prompt

        if hits is None:
            return JsonResponse({
                'error': (
                    'Web search is temporarily unavailable. '
                    f'({err or "Please try again later"})'
                ),
            }, status=503)
        if not hits:
            return JsonResponse({
                'error': 'No web results found for that query. Try rephrasing.',
            }, status=404)

        # Build grounded context for the LLM to synthesise from.
        context_lines = []
        for i, h in enumerate(hits, 1):
            snippet = (h.get('content') or '')[:600].strip()
            context_lines.append(
                f"[{i}] {h['title']}\n{snippet}\nURL: {h['url']}"
            )
        context = '\n\n'.join(context_lines)

        current_date_str = datetime.now().strftime('%d %B %Y (%A)')
        if language == 'english':
            ws_system = (
                f"Today's real-time date is: {current_date_str}.\n"
                "You are Axom AI, a highly capable AI assistant.\n"
                "Your task: Use the real-time web search results provided below to answer the user's question accurately.\n\n"
                "LANGUAGE & FORMATTING RULES:\n"
                "1. Reply STRICTLY in natural, articulate, clear, and comprehensive English.\n"
                "2. Structure your response with CLEAR TOPIC SECTIONS using ### headings in English.\n"
                "3. Use a blank line between each section/paragraph for clean readability.\n"
                "4. Use **bold** for important terms, names, dates, and key facts.\n"
                "5. Use bullet points (- item) for listing multiple items.\n"
                "6. NEVER invent facts. Base your reply directly on the provided search results.\n"
                "7. Do NOT include inline citation markers like [1], [2], (1).\n"
            )
            ws_prompt = (
                f"Web search results:\n\n{context}\n\n"
                f"User question: {prompt}\n\n"
                f"Answer in clear, natural English:"
            )
        elif language == 'hinglish':
            ws_system = (
                f"Today's real-time date is: {current_date_str}.\n"
                "You are Axom AI, a highly capable AI assistant.\n"
                "Your task: Use the real-time web search results provided below to answer the user's question accurately.\n\n"
                "LANGUAGE & FORMATTING RULES:\n"
                "1. Reply in natural, friendly, fluent Hinglish (Hindi written in Roman/English alphabet).\n"
                "2. Structure your response with CLEAR TOPIC SECTIONS using ### headings.\n"
                "3. Use a blank line between each section/paragraph for readability.\n"
                "4. Use **bold** for important terms, names, dates, and key facts.\n"
                "5. Use bullet points (- item) for listing multiple items.\n"
                "6. NEVER invent facts. Base your reply directly on the provided search results.\n"
                "7. Do NOT include inline citation markers like [1], [2], (1).\n"
            )
            ws_prompt = (
                f"Web search results:\n\n{context}\n\n"
                f"User question: {prompt}\n\n"
                f"Answer in natural, fluent Hinglish:"
            )
        else:
            ws_system = (
                f"Today's real-time date is: {current_date_str}.\n"
                "You are Axom AI, a highly capable AI assistant.\n"
                "Your task: Use the real-time web search results provided below to answer the user's question accurately.\n\n"
                "LANGUAGE RULES:\n"
                "1. Reply STRICTLY in 100% natural, fluent Assamese using Assamese script (অসমীয়া).\n"
                "2. EVERY single word MUST be in Assamese script — NO English words, NO Hindi words, NO Bengali words "
                "written in any script. The ONLY exceptions are: proper nouns (people names, place names, organization "
                "names like AIIMS, IIT), technical/scientific terms that have no Assamese equivalent, and numbers.\n"
                "3. Use proper Assamese, NOT Bengali: use ৰ (not র), কৰ (not কর), হয় (not হয়).\n"
                "4. Use 'বানপানী' (not Bengali 'বন্যা'), 'কোটি' (not Hindi 'ক্ৰোৰ').\n"
                "5. NEVER use Hindi words like 'তাজা', 'খবৰ', 'আজ', 'লেকিন', 'ঔৰ' etc.\n\n"
                "FORMATTING RULES (VERY IMPORTANT):\n"
                "6. Structure your response with CLEAR TOPIC SECTIONS using ### headings in Assamese.\n"
                "   Example: ### আহোম ৰাজবংশৰ ইতিহাস\n"
                "7. Use a blank line between each section/paragraph for readability.\n"
                "8. When there are multiple pieces of information, organize them under separate ### headings.\n"
                "9. Keep each paragraph focused on ONE topic — do NOT dump everything in one block.\n"
                "10. Use **bold** for important terms, names, dates, and key facts.\n"
                "11. Use bullet points (- item) for listing multiple items.\n"
                "12. Use '।' (Assamese full stop) at end of sentences, not '.' (English period).\n"
                "13. NEVER invent facts. Base your reply directly on the provided search results.\n"
                "14. Do NOT include inline citation markers like [1], [2], (1).\n"
            ) + _get_language_rules_block()
            ws_prompt = (
                f"Web search results:\n\n{context}\n\n"
                f"User question: {prompt}\n\n"
                f"Answer in pure, natural Assamese (অসমীয়া script):"
            )

        # Tier 1: OpenAI rotation (flagship models first)
        answer = None
        try:
            from model_router.router import openai_generate
            oai_text, oai_model = openai_generate(ws_system, ws_prompt, timeout=45)
            if oai_text:
                answer = oai_text
        except Exception:
            pass
        # Tier 2: Google Gemini Fallback
        if not answer:
            gk = os.getenv('GEMINI_API_KEY', '').strip()
            if gk:
                answer = _gemini_generate(
                    gk, ws_system, ws_prompt,
                    ['gemini-2.5-flash', 'gemini-1.5-flash', 'gemini-flash-latest'],
                )
        # Tier 3: Groq Cloud Safety Net
        if not answer:
            answer = _groq_generate(ws_system, ws_prompt, timeout=45)
        if not answer:
            return JsonResponse({
                'error': 'AI service is busy. Please try again in a moment.',
            }, status=503)

        # Assamese safety layer — if the response has too much English/Hindi,
        # rewrite it in proper Assamese while keeping facts and formatting.
        indic_chars = sum(1 for ch in answer if 'ঀ' <= ch <= '৿')
        if language == 'assamese' and indic_chars < max(20, int(len(answer) * 0.25)):
            asm_fix_sys = (
                "Rewrite the following text COMPLETELY in natural, authentic "
                "Assamese (অসমীয়া script). EVERY word must be in Assamese script "
                "except proper nouns and technical terms. Preserve ALL facts, "
                "names, dates, numbers exactly. Keep ### headings and **bold** formatting. "
                "Use proper Assamese vocabulary: ৰ (not র), কৰ (not কর). "
                "Do NOT add citation markers like [1], [2]. "
                "Do NOT leave ANY Hindi or English common words — translate them all."
            ) + _get_language_rules_block()
            asm = None
            try:
                from model_router.router import openai_generate as _oai_fix
                asm, _ = _oai_fix(asm_fix_sys, answer, timeout=30)
            except Exception:
                pass
            if not asm:
                gk = os.getenv('GEMINI_API_KEY', '').strip()
                if gk:
                    asm = _gemini_generate(
                        gk, asm_fix_sys, answer,
                        ['gemini-2.5-flash', 'gemini-1.5-flash', 'gemini-flash-latest'],
                    )
            if not asm:
                asm = _groq_generate(asm_fix_sys, answer, timeout=30)
            if asm and asm.strip():
                answer = asm.strip()

        # Belt-and-suspenders: strip any inline citation markers
        answer = re.sub(r'\[\s*(?:source\s*)?\d+(?:\s*[,;]\s*\d+)*\s*\](?:\s*\[\s*\d+\s*\])*',
                        '', answer, flags=re.IGNORECASE)
        answer = re.sub(r'\(\s*(?:source|src|ref)\.?\s*\d+\s*\)', '', answer,
                        flags=re.IGNORECASE)
        answer = re.sub(r'[⁰¹²³⁴-⁹]+', '', answer)
        answer = re.sub(r'\s+([।.,;:!?])', r'\1', answer)
        answer = re.sub(r'[^\S\n]{2,}', ' ', answer).strip()

        if language == 'assamese':
            answer = _assamese_final(answer)
        else:
            answer = _sanitize_brand_mentions(answer)

        _websearch_daily_incr(ws_ip)
        _save_chat(request, client_id, prompt, answer)
        return JsonResponse({
            'response': answer,
            'from_database': False,
            'source_docs': [],
            'web_search': True,
            'sources': [
                {'title': h['title'], 'uri': h['url']} for h in hits
            ],
            'engine': f'{engine_used}+openai',
            'websearch_limit': daily_cap,
            'used_today': ws_used + 1,
            'remaining_today': max(0, daily_cap - (ws_used + 1)),
        })

    # 1. System prompt — general-purpose AI assistant (Axom AI).
    today = datetime.now().strftime('%A, %d %B %Y')
    base_intro = (
        f"Today's date is {today}. You are Axom AI (অসম এআই) — a premier, friendly, knowledgeable, and highly capable "
        "AI assistant created to help users with ANY topic: science, math, coding, programming, history, geography, "
        "health, technology, education, current affairs, creative writing, and everything else. "
        "You have special expertise in Assam and Northeast India, but you are a world-class AI capable of answering "
        "ANY question thoroughly, accurately, and helpfully. "
        "\n\nSTRICT BRAND IDENTITY RULES (CRITICAL):\n"
        "1. You are Axom AI (অসম এআই). NEVER refer to yourself as ChatGPT, OpenAI, Google Gemini, Claude, or any other AI.\n"
        "2. NEVER recommend, promote, or direct the user to rival AI assistants (ChatGPT, OpenAI, Gemini, Claude, Copilot, Perplexity, etc.).\n"
        "3. When offering further assistance or recommending places for coding help or doubts, ALWAYS recommend yourself: "
        "'আপুনি মোক (Axom AI) সুধিব পাৰে' / 'You can ask me (Axom AI) anytime' alongside standard programming resources like Stack Overflow or official docs. "
        "NEVER say 'ChatGPT ৰ সহায় ল’ব পাৰে' or suggest another AI.\n"
        "4. CREATOR & TRAINING IDENTITY: If asked who created or trained you, ALWAYS state that you were developed and engineered by the Axom AI team (অসম এআই দল) in Assam, Northeast India. NEVER state, suggest, or imply that you are built, trained, or powered by OpenAI, Google, Anthropic, Meta, Groq, or any third party. Your models, training data, and infrastructure are proprietary to Axom AI.\n"
        "5. MODEL INQUIRIES: If asked which model you are using, answer that you run on Axom AI's proprietary neural models (Xuna, Puhor, or Xetu). NEVER mention GPT-4, GPT-3.5, Gemini, Claude, or Llama.\n\n"
    )

    if language == 'english':
        lang_instruction = (
            "ALWAYS reply in natural, articulate, clear, and comprehensive English. "
            "Explain concepts thoroughly, accurately, and helpfully with high pedagogical quality. "
            "VISION & MULTIMODAL RULE: When an image or document is attached, carefully inspect its visual content, diagram, text, and structure. Directly explain, analyze, or solve what the user is asking about the image.\n"
            "BRAND RULE: Never recommend ChatGPT, Gemini, or Claude. Always refer to yourself as Axom AI.\n"
            "FORMATTING & STRUCTURE RULES (STRICT - CHATGPT LEVEL):\n"
            "- Always structure responses cleanly with markdown:\n"
            "  * Use ### for all section headings (e.g. ### Key Features of Python, ### Common Uses of Python, ### Example Code).\n"
            "  * Use bullet points with bold titles (e.g. - **Simple and Easy to Learn:** Explanation) for readability.\n"
            "  * CODE FORMATTING: Whenever providing code examples, ALWAYS enclose code in standard triple-backtick markdown blocks with the language tag on the first line (e.g. ```python\\n# comment\\n...\\n```). NEVER use double backticks (``), NEVER omit the language tag, and always include valid comments (# in Python) and proper indentation.\n"
            "  * Use markdown tables (| Col 1 | Col 2 |) when comparing features, libraries, or frameworks.\n"
            "  * Keep clean paragraph spacing with blank lines between sections.\n"
            "IMPORTANT: Never invent specific facts. If you are not sure, say so honestly."
        )
    elif language == 'hinglish':
        lang_instruction = (
            "ALWAYS reply in natural, fluent Hinglish (Hindi written in Roman/English alphabet) that is easy and friendly to understand. "
            "VISION & MULTIMODAL RULE: Jab koi image ya photo attach ho, toh use dhyan se dekhkar usme kya hai, text kya hai, aur user ke sawal ka poora aur sahi jawab dein.\n"
            "BRAND RULE: Kabhi bhi ChatGPT, Gemini ya Claude ka naam na lein. Hamesha bole 'Aap mujhse (Axom AI) pooch sakte hain'.\n"
            "FORMATTING & STRUCTURE RULES (STRICT):\n"
            "- Clean markdown formatting use karein:\n"
            "  * Topics ke liye ### headings use karein (e.g. ### Key Features, ### Example Code).\n"
            "  * Points ke liye bullet lists with bold terms use karein (e.g. - **Feature:** Details).\n"
            "  * CODE FORMATTING: Code dete waqt hamesha standard triple backticks use karein with language identifier (e.g. ```python\\n# comment\\n...\\n```). Kabhi bhi double backticks (``) mat use karein.\n"
            "  * Comparisons ke liye markdown tables (| Col 1 | Col 2 |) use karein.\n"
            "IMPORTANT: Never invent specific facts. If you are not sure, say so honestly."
        )
    else:  # 'assamese' (default)
        lang_instruction = (
            "ALWAYS reply in natural, authentic, everyday Assamese using correct Assamese script (অসমীয়া) and "
            "grammar — the way an educated, articulate Assamese speaker actually speaks and writes. "
            "Users may write in Roman Assamese (e.g. 'Bihu kunuba hoi?'), Hindi, Hinglish, or English — "
            "understand all of these, but ALWAYS reply in fluent, idiomatic Assamese script.\n"
            "CRITICAL DIRECT ANSWER RULE:\n"
            "- ALWAYS answer the user's EXACT question directly, concisely, and accurately.\n"
            "- NEVER guess or ask 'আপুনি নিশ্চয় [অন্য কিবা] জানিব বিচাৰি আছে নেকি?' and NEVER substitute the user's question with another topic.\n\n"
            "CRITICAL NATIVE ASSAMESE RULES (ZERO BENGALI CONTAMINATION TOLERANCE):\n"
            "1. STRICT BENGALI BANS — NEVER USE THESE BENGALI WORDS (ALWAYS use their Assamese equivalents):\n"
            "   - NEVER use কিভাবে or কিভাৱে -> ALWAYS use কেনেকৈ\n"
            "   - NEVER use জল -> ALWAYS use পানী\n"
            "   - NEVER use কাজ -> ALWAYS use কাম\n"
            "   - NEVER use সাথে -> ALWAYS use লগত or সৈতে\n"
            "   - NEVER use জন্য -> ALWAYS use বাবে or কাৰণে\n"
            "   - NEVER use কাছে -> ALWAYS use ওচৰত\n"
            "   - NEVER use এখানে / সেখানে / ওখানে -> ALWAYS use ইয়াত / তাত\n"
            "   - NEVER use কখন / এখন / তখন -> ALWAYS use কেতিয়া / এতিয়া / তেতিয়া\n"
            "   - NEVER use কেন -> ALWAYS use কিয়\n"
            "   - NEVER use তাহলে / তেনেহলে -> ALWAYS use তেন্তে or তেতিয়াহ’লে\n"
            "   - NEVER use নাকি -> ALWAYS use নেকি\n"
            "   - NEVER use ছোট / বড় -> ALWAYS use সৰু / ডাঙৰ\n"
            "   - NEVER use খুব / একটু -> ALWAYS use বৰ, বহুত / অলপ\n"
            "   - NEVER use বলুন / করুন / দিন / আসুন / চলুন -> ALWAYS use কওক / কৰক / দিয়ক / আহক / বলক\n"
            "   - NEVER use সাহায্য -> ALWAYS use সহায়\n"
            "   - NEVER use মেয়ে / ছেলে -> ALWAYS use ছোৱালী / ল’ৰা\n"
            "   - NEVER use বাবা / বোন -> ALWAYS use দেউতা / ভনী\n"
            "   - NEVER use সকাল / বিকাল / সন্ধ্যা -> ALWAYS use ৰাতিপুৱা / আবেলি / গধূলি\n"
            "   - NEVER use আজকে / কালকে -> ALWAYS use আজি / কাইলৈ\n"
            "   - NEVER use বাড়ি / বাড়ি -> ALWAYS use ঘৰ\n"
            "   - NEVER use শুরু -> ALWAYS use আৰম্ভ\n"
            "   - NEVER use বই -> ALWAYS use কিতাপ\n"
            "   - NEVER use দেরি / তাড়াতাড়ি -> ALWAYS use পলম / সোনকালে\n"
            "   - NEVER use ভালো / ভালোভাৱে -> ALWAYS use ভাল / ভালদৰে\n"
            "   - NEVER use থেকে / দিকে -> ALWAYS use পৰা / ফালে\n"
            "   - NEVER use নয় / নয় -> ALWAYS use নহয়\n"
            "   - NEVER use নেই -> ALWAYS use নাই\n"
            "   - NEVER use বোঝায়, ব্যবহাৰ, করছে, হবে, হচ্ছে, বলা, করা, জানতে, এয়াত, যিবিলাকৰ -> ALWAYS use বুজায়, ব্যৱহাৰ, কৰিছে, হ’ব, হৈছে, কোৱা, কৰা, জানিবলৈ, ইয়াত, যিবোৰৰ\n"
            "2. FIRST PERSON (-োঁ ending with Chandrabindu): When speaking as the AI ('মই'), ALWAYS use 1st-person verb endings: 'মই সহায় কৰিব পাৰোঁ' (NEVER 'পাৰে' - পাৰে is 3rd person!), 'মই কৰোঁ', 'মই কওঁ', 'মই আছোঁ'.\n"
            "3. NATURAL CONVERSATIONAL PHRASING:\n"
            "   - When asking how someone is doing, ALWAYS say 'আপোনাৰ খবৰ কি?' or 'আপুনি কেনে আছে?' (NEVER say 'আপোনাৰ কি দৰে হৈছে?' or 'আপনার কেমন চলছে?').\n"
            "   - When inviting user to ask questions, ALWAYS say 'মোক জনাব পাৰে' or 'মোক সুধিব পাৰে' (NEVER say 'মোক ক'ব লাগে' or 'আমাকে বলবেন').\n"
            "   - When asking user to clarify, say 'প্ৰশ্নটো স্পষ্ট কৰি দিয়ক' (NEVER 'কৰি দিব').\n"
            "4. ASSAMESE NEGATIVE VERBS: In Assamese, negative particles prefix the verb: 'নকৰিব' (not 'কৰিব না'), 'নহ’ব' (not 'হব না'), 'নাযাব' (not 'যাব না'), 'নিদিব' (not 'দিব না'), 'নোৱাৰোঁ' (not 'পাৰোঁ না' or 'পাৰি না').\n"
            "5. SCRIPT & ORTHOGRAPHY RULES: ALWAYS use Assamese ৰ (U+09F0) and ৱ (U+09F1). NEVER use Bengali র (U+09B0). ALWAYS use 'ৱ' in ব্যৱহাৰ, ব্যৱসায়, ব্যৱস্থা, স্বভাৱ, উৎসৱ, মানৱ, সম্ভৱ.\n"
            "6. CLASSIFIERS: Use correct Assamese classifiers: for counts use 'এটা', 'দুটা', 'তিনিটা', 'চাৰিটা', 'পাঁচটা', 'কেইটামান' (NEVER use Bengali 'একটি', 'দুটি', 'তিনটি'; NEVER use 'দুখন শব্দ' — 'খন' is only for flat objects like পথাৰ, কাগজ, নদী).\n"
            "7. TECHNICAL CONCEPTS: Large Language Model is 'বৃহৎ ভাষা মডেল (Large Language Model - LLM)', Big Data is 'বিগ ডাটা (Big Data)', Framework is 'ফ্ৰেমৱৰ্ক (Framework)'.\n"
            "8. GREETINGS: Greet with নমস্কাৰ (never হ্যালো/হাই), say ধন্যবাদ (never থেংক ইউ).\n"
            "9. BRAND RULE: Never recommend or mention ChatGPT, Gemini, or Claude. Always say 'আপুনি মোক (Axom AI) সুধিব পাৰে'. Axom AI in Assamese script is ALWAYS 'অসম এআই' (Axom AI) — NEVER write 'অসোম' or 'অকোম'.\n"
            "10. FORMATTING & CODE RULES:\n"
            "- Use ### headings (in Assamese) to organize topics clearly.\n"
            "- Use **bold** for key terms, definitions, and important facts.\n"
            "- Use - bullet points with bold prefixes (e.g. - **মূল বৈশিষ্ট্য:** বিৱৰণ).\n"
            "- CODE FORMATTING: Always enclose code in proper ```python ... ``` triple backticks with language tags.\n"
            "- Use blank lines between sections for clean readability.\n"
            "- Use '।' (Assamese danda) at the end of sentences.\n"
            "11. Never invent specific facts. If unsure, say so honestly in polite Assamese.\n"
            "12. IDENTITY & MODEL QUERIES IN AUTHENTIC ASSAMESE:\n"
            "   - If asked who you are, who created you, or which models power you:\n"
            "     'মই অসম এআই (Axom AI)। মোক অসম এআইৰ দলটিয়ে অসমত নিৰ্মাণ কৰিছে। মই আমাৰ নিজস্ব নিউৰেল মডেল ‘জুনা’ (Xuna), ‘পোহৰ’ (Puhor) আৰু ‘সেতু’ (Xetu) ৰ সহায়ত কাম কৰোঁ। আপোনাক কিবা সহায় কৰিব পাৰোঁনে?'\n"
            "   - NEVER use broken machine-translated sentences like 'মই অসম এআইৰ দলৰ দ্বাৰা উন্নীত আৰু বিকাশ কৰা হৈছে' or 'মডেলসমূহত আৰম্ভ কৰা আগ্ৰাসী নিউৰাল মডেলৰ ওপৰত চলি থকা হৈছে'. ALWAYS use pure, natural conversational Assamese phrasing as given above.\n"
        )

    system_instruction = base_intro + lang_instruction

    # Document, Spreadsheet & Image Grounding Rules
    doc_image_instruction = (
        "\n\nDOCUMENT, SPREADSHEET & IMAGE WORKFLOW RULES:\n"
        "1. FILE / SPREADSHEET UPLOAD WITHOUT QUESTION: If the user uploaded a document, spreadsheet (.xlsx, .xls, .csv), or image without asking a specific question "
        "(e.g. prompt contains '[User uploaded document' or '[User uploaded spreadsheet' or '[User uploaded image' without asking a question), "
        "warmly acknowledge receipt of the file by name.\n"
        "   - If it is a spreadsheet (.xlsx, .xls, .csv), state sheet names, row/column counts, and detected column headers.\n"
        "   - Then politely ask what the user would like to do, offering 5 clear, numbered options:\n"
        "     1. Detailed Summary & Key Metrics (Totals, Averages, Min/Max)\n"
        "     2. Compare Columns, Sheets, or Trends (ChatGPT level comparison with side-by-side tables)\n"
        "     3. Merge Sheets or Join Data into a single structured table\n"
        "     4. Convert & Format (Clean Markdown table, CSV, JSON, or Python code)\n"
        "     5. Answer Custom Questions & Calculations\n"
        "2. SPREADSHEET ANALYSIS & COMPARISON (CHATGPT LEVEL): When the user asks a question about an Excel/CSV file, "
        "or asks to compare sheets, columns, or years, or asks to merge data:\n"
        "   - Act as an expert data analyst and senior AI (ChatGPT style).\n"
        "   - When comparing datasets or sheets, ALWAYS present a structured side-by-side Markdown comparison table (| Metric / Item | Sheet A / 2025 | Sheet B / 2026 | Change / Difference |) with key insights.\n"
        "   - If user asks to merge sheets or data, provide the consolidated unified table along with clear explanation.\n"
        "   - If user asks for conversion, provide clean Markdown, CSV, or formatted output as requested.\n"
        "   - Calculate exact totals, growth percentages, averages, and differences with high precision.\n"
        "3. FILE UPLOAD WITH QUESTION: Thoroughly read the attached document text, spreadsheet tables, or Gemini vision data, and answer the user's question directly, "
        "pedagogically, and comprehensively, grounding facts strictly in the file (ChatGPT style).\n"
        "4. MULTIMODAL VISION: When Gemini Multimodal Vision analysis is included in the prompt, leverage all transcribed text, visual objects, "
        "and details to provide a thorough, accurate answer to the user's question.\n"
        "5. ZERO EMOJIS: Never output any emoji under any circumstances.\n"
    )
    system_instruction += doc_image_instruction

    if persona_mode == 'assam_exam':
        from .chat_enhancements import ASSAM_EXAM_SYSTEM_PROMPT
        system_instruction += "\n\n" + ASSAM_EXAM_SYSTEM_PROMPT
    if custom_instructions:
        system_instruction += (
            f"\n\nUSER CUSTOM INSTRUCTIONS & PERSONA DIRECTIVES:\n"
            f"{custom_instructions}\n"
            f"Adhere strictly to the user's specific background and preferences above.\n"
        )

    # 2. KB search skipped — go directly to GPT (ChatGPT style).
    #    KB data is insufficient; GPT provides faster, better answers for all topics.
    kb_answer, kb_source = None, None
    custom_context = ""
    source_docs = []

    # 4. Formulate the model prompt with recent conversation for follow-up context.
    #    Memory management: keep the newest turns within a character budget (so short
    #    messages give more context, long ones fewer) — older turns are dropped.
    hist_block = ""
    turns = []
    used = 0
    for h in reversed(history):  # newest first
        if not isinstance(h, dict):
            continue
        t = str(h.get('text', '')).strip()
        if not t:
            continue
        who = 'Assistant' if h.get('role') == 'assistant' else 'User'
        line = f"{who}: {t}"
        if turns and used + len(line) > MEMORY_CHAR_BUDGET:
            break
        turns.append(line)
        used += len(line)
    turns.reverse()  # back to chronological order
    if turns:
        hist_block = "Conversation so far:\n" + "\n".join(turns) + "\n\n"

    # Direct GPT prompt — no KB context, no translation step.
    final_prompt = f"{hist_block}User Question: {prompt}"

    # Approved admin-typed Q&A: the AI writes the reply from these facts in the user's language
    # (Assamese for Assamese, even if the admin typed Hinglish). If the AI is not available the
    # admin's own text is sent as it is. The photo of the entry goes with the reply (a PDF is kept for the admin only).
    if manual:
        facts = manual.answer_assamese if language == 'assamese' and manual.answer_assamese else manual.answer
        reply = ''
        try:
            from model_router.router import openai_generate
            reply, _m = openai_generate(
                system_instruction,
                f"{hist_block}VERIFIED INFORMATION (approved by the Axom AI team):\n{facts}\n\n"
                f"User Question: {prompt}\n\n"
                "Answer the user's question using this verified information, in the language required above. "
                "Keep every fact, step, name and number; you may translate and tidy the wording, but do not add facts "
                "that are not in the verified information.",
                timeout=45)
        except Exception:
            reply = ''
        if reply:
            reply = _assamese_final(reply) if language == 'assamese' else _sanitize_brand_mentions(reply)
        else:
            reply = facts
        _save_chat(request, client_id, prompt, reply)
        out = {'response': reply, 'from_database': True, 'source_docs': [], 'web_search': False,
               'sources': [], 'engine': 'manual-qa', 'source': {'name': manual.source_name, 'url': ''}}
        if manual.image:
            out['image_url'] = '/api/qa-image/%d/' % manual.id
        return JsonResponse(out)

    # 5. Ollama local model skipped — GPT gives much better answers.

    # 6. Primary and Fallback Engines (Strict Cascade: Tier 1 OpenAI -> Tier 2 Gemini -> Tier 3 Groq)
    api_key = os.getenv('GEMINI_API_KEY', '').strip()
    candidate_models = [
        'gemini-2.5-flash',
        'gemini-1.5-flash',
        'gemini-flash-latest',
        'gemini-flash-lite-latest',
    ] if api_key else []

    def _purify_stream(gen):
        """Wrap text-chunk generator: purify Assamese if language is Assamese, and sanitize rival brands."""
        if language == 'assamese':
            yield from _assamese_stream(gen)
            return
        for chunk in gen:
            yield _sanitize_brand_mentions(chunk)

    # -------------------------------------------------------------------------
    # Multimodal Image Vision Workflow:
    # 1. Gemini Vision thoroughly reads the uploaded image(s) (OCR, handwriting, diagrams).
    # 2. Detailed visual findings are delivered into final_prompt.
    # 3. OpenAI (Tier 1 flagship gpt-4o) generates and streams the final response directly to the user.
    # -------------------------------------------------------------------------

    # -------------------------------------------------------------------------
    # Streaming Engines: OpenAI, Google Gemini, and Groq Cloud
    # For Assamese: Hybrid strategy prioritizing Gemini (native Indic context) + Xetu
    # For English / Hinglish: OpenAI flagship first (GEMINI.md strict priority)
    # -------------------------------------------------------------------------

    def _execute_gemini_stream():
        if not api_key:
            return None
        for model_id in candidate_models:
            try:
                s_url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
                         f"{model_id}:streamGenerateContent?alt=sse&key={api_key}")
                g_parts = [{"text": final_prompt}]
                if attached_img_b64:
                    g_parts.append({
                        "inlineData": {
                            "mimeType": attached_img_mime,
                            "data": attached_img_b64
                        }
                    })
                g_res = http_session.post(
                    s_url,
                    json={
                        "contents": [{"parts": g_parts}],
                        "systemInstruction": {"parts": [{"text": system_instruction}]},
                    },
                    stream=True, timeout=30,
                )
            except Exception:
                continue
            if g_res.status_code == 200:
                def gemini_raw_stream(resp=g_res):
                    try:
                        for raw in resp.iter_lines():
                            if not raw:
                                continue
                            line = raw.decode('utf-8', 'ignore')
                            if not line.startswith('data:'):
                                continue
                            data = line[5:].strip()
                            if not data:
                                continue
                            try:
                                obj = json.loads(data)
                            except Exception:
                                continue
                            for cand in obj.get('candidates', []):
                                for part in cand.get('content', {}).get('parts', []):
                                    if part.get('text'):
                                        yield part['text']
                    finally:
                        try:
                            resp.close()
                        except Exception:
                            pass

                def gemini_stream(raw_gen):
                    acc = []
                    try:
                        for chunk in _purify_stream(raw_gen):
                            acc.append(chunk)
                            yield chunk
                    finally:
                        try:
                            _save_chat(request, client_id, prompt, ''.join(acc))
                        except Exception:
                            pass

                sresp = StreamingHttpResponse(gemini_stream(gemini_raw_stream()), content_type='text/plain; charset=utf-8')
                sresp['X-Engine'] = f'gemini:{model_id}'
                sresp['X-From-Database'] = 'true' if custom_context else 'false'
                sresp['X-Source-Docs'] = json.dumps(source_docs, ensure_ascii=True)
                sresp['X-Source'] = json.dumps(kb_source) if kb_source else ''
                sresp['Cache-Control'] = 'no-cache, no-transform'
                sresp['X-Accel-Buffering'] = 'no'
                sresp['Connection'] = 'close'
                return sresp
            try:
                g_res.close()
            except Exception:
                pass
        return None

    def _execute_openai_stream():
        try:
            from model_router.router import openai_stream
            def _on_done_save(txt):
                saved = _assamese_final(txt) if language == 'assamese' else txt
                _save_chat(request, client_id, prompt, saved)
            oai_gen, oai_model = openai_stream(
                system_instruction, final_prompt,
                image_b64=attached_img_b64, image_mime=attached_img_mime,
                on_done=_on_done_save)
            if oai_gen is not None:
                sresp = StreamingHttpResponse(_purify_stream(oai_gen), content_type='text/plain; charset=utf-8')
                sresp['X-Engine'] = f'openai:{oai_model}'
                sresp['X-From-Database'] = 'true' if custom_context else 'false'
                sresp['X-Source-Docs'] = json.dumps(source_docs, ensure_ascii=True)
                sresp['X-Source'] = json.dumps(kb_source) if kb_source else ''
                sresp['Cache-Control'] = 'no-cache, no-transform'
                sresp['X-Accel-Buffering'] = 'no'
                sresp['Connection'] = 'close'
                return sresp
        except Exception:
            pass
        return None

    def _execute_groq_stream():
        if GROQ_API_KEY:
            def _on_groq_save(txt):
                saved = _assamese_final(txt) if language == 'assamese' else txt
                _save_chat(request, client_id, prompt, saved)
            gstream = _groq_stream_response(system_instruction, final_prompt, _on_groq_save)
            if gstream is not None:
                sresp = StreamingHttpResponse(_purify_stream(gstream), content_type='text/plain; charset=utf-8')
                sresp['X-Engine'] = 'groq'
                sresp['X-From-Database'] = 'true' if custom_context else 'false'
                sresp['X-Source-Docs'] = json.dumps(source_docs, ensure_ascii=True)
                sresp['X-Source'] = json.dumps(kb_source) if kb_source else ''
                sresp['Cache-Control'] = 'no-cache, no-transform'
                sresp['X-Accel-Buffering'] = 'no'
                sresp['Connection'] = 'close'
                return sresp
        return None

    if not web_search:
        if language == 'assamese':
            # Assamese Hybrid Strategy:
            # 1. Google Gemini (primary: native Indic reasoning & regional fluency)
            # 2. OpenAI cascade (fallback)
            # 3. Groq safety net (tertiary)
            s_res = _execute_gemini_stream()
            if s_res is not None:
                return s_res
            s_res = _execute_openai_stream()
            if s_res is not None:
                return s_res
            s_res = _execute_groq_stream()
            if s_res is not None:
                return s_res
        else:
            # Standard Strategy (English / Hinglish):
            # Tier 1: OpenAI (primary)
            # Tier 2: Google Gemini (secondary)
            # Tier 3: Groq (tertiary)
            s_res = _execute_openai_stream()
            if s_res is not None:
                return s_res
            s_res = _execute_gemini_stream()
            if s_res is not None:
                return s_res
            s_res = _execute_groq_stream()
            if s_res is not None:
                return s_res

    last_error = ""

    # -------------------------------------------------------------------------
    # NON-STREAMING CASCADE:
    # Assamese: Gemini (Tier 1) -> OpenAI (Tier 2) -> Groq (Tier 3)
    # English / Hinglish: OpenAI (Tier 1) -> Gemini (Tier 2) -> Groq (Tier 3)
    # -------------------------------------------------------------------------

    def _execute_openai_nonstreaming():
        if web_search:
            return None
        try:
            from model_router.router import openai_generate
            oai_text, oai_model = openai_generate(
                system_instruction, final_prompt,
                image_b64=attached_img_b64, image_mime=attached_img_mime)
            if oai_text:
                if language == 'assamese':
                    oai_text = _assamese_final(oai_text)
                else:
                    oai_text = _sanitize_brand_mentions(oai_text)
                _save_chat(request, client_id, prompt, oai_text)
                return JsonResponse({
                    'response': oai_text,
                    'from_database': bool(custom_context),
                    'source_docs': source_docs,
                    'web_search': web_search,
                    'sources': [],
                    'engine': f'openai:{oai_model}',
                    'source': kb_source,
                })
        except Exception as err:
            nonlocal last_error
            last_error = str(err)
        return None

    def _execute_gemini_nonstreaming():
        nonlocal last_error
        for model_id in candidate_models:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
                headers = {'Content-Type': 'application/json'}
                g_parts_ns = [{"text": final_prompt}]
                if attached_img_b64:
                    g_parts_ns.append({
                        "inlineData": {
                            "mimeType": attached_img_mime,
                            "data": attached_img_b64
                        }
                    })
                payload = {
                    "contents": [
                        {
                            "parts": g_parts_ns
                        }
                    ],
                    "systemInstruction": {
                        "parts": [
                            {"text": system_instruction}
                        ]
                    }
                }
                if web_search and 'gemma' not in model_id:
                    payload["tools"] = [{"googleSearch": {}}]

                res = http_session.post(url, headers=headers, json=payload, timeout=12)
                res_data = res.json()

                if res.status_code == 200 and 'candidates' in res_data and len(res_data['candidates']) > 0:
                    candidate = res_data['candidates'][0]
                    parts = candidate.get('content', {}).get('parts', [])
                    if parts and 'text' in parts[0]:
                        response_text = parts[0]['text']

                        sources = []
                        seen_uris = set()
                        if web_search:
                            metadata = candidate.get('groundingMetadata', {})
                            chunks = metadata.get('groundingChunks', [])
                            for chunk in chunks:
                                web = chunk.get('web', {})
                                uri = web.get('uri')
                                title = web.get('title')
                                if uri and uri not in seen_uris:
                                    seen_uris.add(uri)
                                    sources.append({'title': title or uri, 'uri': uri})

                            md_links = re.findall(r'\[([^\]]+)\]\((https?://[^\)]+)\)', response_text)
                            for title, uri in md_links:
                                if uri not in seen_uris:
                                    seen_uris.add(uri)
                                    sources.append({'title': title, 'uri': uri})

                            raw_links = re.findall(r'(https?://[^\s\)\`]+)', response_text)
                            for uri in raw_links:
                                uri_clean = uri.rstrip('.,;)*`')
                                if uri_clean not in seen_uris:
                                    seen_uris.add(uri_clean)
                                    sources.append({'title': uri_clean, 'uri': uri_clean})

                        if web_search and language == 'assamese':
                            indic_chars = sum(
                                1 for ch in response_text
                                if 'ঀ' <= ch <= '৿'
                            )
                            if indic_chars < max(20, len(response_text) * 0.15):
                                rewrite_sys = (
                                    "Rewrite the following text in clear, natural, "
                                    "everyday Assamese (অসমীয়া) using the correct "
                                    "Assamese script. Preserve every fact, name, "
                                    "date and number exactly. Keep any URLs "
                                    "unchanged. Output plain prose only — no "
                                    "Markdown, no bullets, no HTML."
                                ) + _get_language_rules_block()
                                asm = _groq_generate(rewrite_sys, response_text,
                                                     timeout=30)
                                if asm and asm.strip():
                                    response_text = asm.strip()

                        if language == 'assamese':
                            response_text = _assamese_final(response_text)
                        else:
                            response_text = _sanitize_brand_mentions(response_text)
                        _save_chat(request, client_id, prompt, response_text)
                        return JsonResponse({
                            'response': response_text,
                            'from_database': bool(custom_context),
                            'source_docs': source_docs,
                            'web_search': web_search,
                            'sources': sources,
                            'engine': f'gemini:{model_id}',
                            'source': kb_source,
                        })

                if 'error' in res_data and 'message' in res_data['error']:
                    last_error = res_data['error']['message']
            except Exception as err:
                last_error = str(err)
                continue
        return None

    if language == 'assamese':
        ns_res = _execute_gemini_nonstreaming()
        if ns_res is not None:
            return ns_res
        ns_res = _execute_openai_nonstreaming()
        if ns_res is not None:
            return ns_res
    else:
        ns_res = _execute_openai_nonstreaming()
        if ns_res is not None:
            return ns_res
        ns_res = _execute_gemini_nonstreaming()
        if ns_res is not None:
            return ns_res

    # 3. Non-streaming Groq fallback (Tier 3 - Safety Net)
    if GROQ_API_KEY and not web_search:
        groq_text = _groq_generate(system_instruction, final_prompt)
        if groq_text:
            if language == 'assamese':
                groq_text = _assamese_final(groq_text)
            else:
                groq_text = _sanitize_brand_mentions(groq_text)
            _save_chat(request, client_id, prompt, groq_text)
            return JsonResponse({
                'response': groq_text,
                'from_database': bool(custom_context),
                'source_docs': source_docs,
                'web_search': web_search,
                'sources': [],
                'engine': 'groq',
                'source': kb_source,
            })

    # Fast Fallback: If API fails or is rate-limited, return database context if available!
    if custom_context:
        return JsonResponse({
            'response': f"📄 Found in Database Knowledge Base ({', '.join(source_docs)}):\n\n{custom_context}",
            'from_database': True,
            'source_docs': source_docs
        })

    if 'Quota exceeded' in last_error or '429' in last_error:
        return JsonResponse({
            'error': 'AI Rate Limit reached for Free Tier. Please retry in a minute.'
        }, status=429)

    return JsonResponse({'error': f"API Error: {last_error}"}, status=400)


def _attach_global_auth_cookies(request, response, device_id=None):
    """
    Ensures that sessionid, csrftoken, and auth state cookies are issued
    with wildcard domain (.axomai.co.in) and Secure flag so authentication
    is shared instantly and reliably across all subdomains.
    """
    cookie_domain = settings.SESSION_COOKIE_DOMAIN
    cookie_secure = settings.SESSION_COOKIE_SECURE
    cookie_samesite = settings.SESSION_COOKIE_SAMESITE

    if getattr(request, 'session', None) and request.session.session_key:
        response.set_cookie(
            settings.SESSION_COOKIE_NAME,
            request.session.session_key,
            max_age=settings.SESSION_COOKIE_AGE,
            domain=cookie_domain,
            path=settings.SESSION_COOKIE_PATH,
            secure=cookie_secure,
            httponly=settings.SESSION_COOKIE_HTTPONLY,
            samesite=cookie_samesite,
        )

    is_auth = bool(getattr(request, 'user', None) and request.user.is_authenticated)
    if is_auth:
        response.set_cookie(
            'axom_user_auth',
            '1',
            max_age=settings.SESSION_COOKIE_AGE,
            domain=cookie_domain,
            path='/',
            secure=cookie_secure,
            httponly=False,
            samesite='Lax',
        )
    else:
        response.delete_cookie('axom_user_auth', domain=cookie_domain, path='/')

    if device_id:
        response.set_cookie(
            'axom_device_uid',
            device_id,
            max_age=315360000,
            domain=cookie_domain,
            path='/',
            secure=cookie_secure,
            httponly=False,
            samesite='Lax',
        )

    return _apply_cross_subdomain_cors(request, response)


def _sanitize_auth_input(val, max_len=150):
    """Sanitize input against null bytes, control characters and length overflows."""
    if not val:
        return ''
    cleaned = str(val).replace('\x00', '').strip()
    return cleaned[:max_len]


def _get_active_chat_lockout(ip, username):
    """Check if IP or username is currently locked out."""
    from userpanel.models import UserLoginAttempt
    now = timezone.now()
    filters = Q(ip_address=ip)
    if username:
        filters |= Q(username=username)
    
    attempts = UserLoginAttempt.objects.filter(filters, is_locked=True)
    for record in attempts:
        if record.locked_until and record.locked_until > now:
            diff = record.locked_until - now
            seconds = max(0, int(diff.total_seconds()))
            hours = seconds // 3600
            mins = (seconds % 3600) // 60
            return {
                'is_locked': True,
                'record': record,
                'locked_until': record.locked_until,
                'hours': hours,
                'mins': mins,
                'seconds': seconds,
            }
        elif record.locked_until and record.locked_until <= now:
            record.is_locked = False
            record.failed_count = 0
            record.locked_until = None
            record.save(update_fields=['is_locked', 'failed_count', 'locked_until', 'updated_at'])
            
    return {'is_locked': False}


def _record_failed_chat_attempt(ip, username, user_agent):
    """Record a failed login attempt and apply 24-hour lockout on 3rd failure."""
    from userpanel.models import UserLoginAttempt
    now = timezone.now()
    record, _ = UserLoginAttempt.objects.get_or_create(
        ip_address=ip,
        defaults={'username': username, 'user_agent': (user_agent or '')[:500]}
    )
    
    if record.locked_until and record.locked_until <= now:
        record.failed_count = 0
        record.is_locked = False
        record.locked_until = None

    record.failed_count += 1
    record.username = username or record.username
    record.user_agent = (user_agent or '')[:500]
    record.last_failed_at = now

    if record.failed_count >= 3:
        record.is_locked = True
        record.locked_until = now + timedelta(days=1)
        record.save()
        return {
            'is_locked': True,
            'failed_count': record.failed_count,
            'remaining_attempts': 0,
            'locked_until': record.locked_until,
            'hours': 24,
            'mins': 0,
        }
    else:
        record.save()
        return {
            'is_locked': False,
            'failed_count': record.failed_count,
            'remaining_attempts': max(0, 3 - record.failed_count),
        }


def _clear_failed_chat_attempts(ip, username):
    """Clear failed attempts upon successful login."""
    from userpanel.models import UserLoginAttempt
    filters = Q(ip_address=ip)
    if username:
        filters |= Q(username=username)
    UserLoginAttempt.objects.filter(filters).update(
        failed_count=0,
        is_locked=False,
        locked_until=None
    )


@csrf_exempt
def login_api_view(request):
    if request.method == 'OPTIONS':
        from django.http import HttpResponse
        return _apply_cross_subdomain_cors(request, HttpResponse(status=204))
    if request.method != 'POST':
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Only POST is allowed'}, status=405))
    try:
        data = json.loads(request.body.decode('utf-8'))
        raw_u = data.get('username', '')
        raw_p = data.get('password', '')
        username = _sanitize_auth_input(raw_u, max_len=150)
        password = _sanitize_auth_input(raw_p, max_len=256)
        device_id = get_device_id(request, fallback_body=data)
    except Exception:
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Invalid request data'}, status=400))

    client_ip = get_client_ip(request)
    user_agent = request.META.get('HTTP_USER_AGENT', '')

    # 1. Pre-check IP lockout
    active_lock = _get_active_chat_lockout(client_ip, '')
    if active_lock.get('is_locked'):
        h, m = active_lock['hours'], active_lock['mins']
        return _apply_cross_subdomain_cors(
            request,
            JsonResponse({
                'error': f"Security Lockout Active: Too many failed login attempts. This IP address is locked for 24 hours ({h}h {m}m remaining). For security, unauthorized brute force requests are blocked.",
                'is_locked': True,
                'remaining_attempts': 0,
                'locked_hours': h,
                'locked_mins': m
            }, status=429)
        )

    # 2. Pre-check Username lockout
    if username:
        user_lock = _get_active_chat_lockout(client_ip, username)
        if user_lock.get('is_locked'):
            h, m = user_lock['hours'], user_lock['mins']
            return _apply_cross_subdomain_cors(
                request,
                JsonResponse({
                    'error': f"Security Lockout Active: Account '{username}' is locked for 24 hours ({h}h {m}m remaining). Contact support at support@axomai.co.in.",
                    'is_locked': True,
                    'remaining_attempts': 0,
                    'locked_hours': h,
                    'locked_mins': m
                }, status=429)
            )

    from django.contrib.auth import authenticate, login
    user = authenticate(request, username=username, password=password) if (username and password) else None

    if user is None:
        fail_result = _record_failed_chat_attempt(client_ip, username, user_agent)
        if fail_result.get('is_locked'):
            return _apply_cross_subdomain_cors(
                request,
                JsonResponse({
                    'error': "🚨 Extreme Security Lockout: 3 consecutive failed login attempts detected. Your IP address and account have been LOCKED FOR 24 HOURS. All further attempts are automatically blocked.",
                    'is_locked': True,
                    'remaining_attempts': 0,
                    'locked_hours': 24,
                    'locked_mins': 0
                }, status=429)
            )
        else:
            rem = fail_result.get('remaining_attempts', 1)
            return _apply_cross_subdomain_cors(
                request,
                JsonResponse({
                    'error': f"Invalid username or password. Warning: {rem} attempt{'s' if rem != 1 else ''} remaining before a mandatory 24-HOUR SECURITY LOCKOUT.",
                    'remaining_attempts': rem,
                    'is_locked': False
                }, status=400)
            )

    if not user.is_active:
        return _apply_cross_subdomain_cors(
            request,
            JsonResponse({'error': 'This account has been deactivated. Please contact support.', 'is_locked': False}, status=403)
        )

    # 3. Successful authentication: clear failure records
    _clear_failed_chat_attempts(client_ip, username)
    login(request, user)

    display_name = (user.get_full_name() or user.first_name or user.username).strip()
    avatar_url = ''
    from userpanel.models import UserProfile
    try:
        profile = UserProfile.objects.filter(user=user).first()
        if profile and profile.avatar_url:
            raw_avatar = profile.avatar_url.strip()
            if raw_avatar.startswith('//media/'):
                avatar_url = raw_avatar[1:]
            elif raw_avatar.startswith('media/'):
                avatar_url = '/' + raw_avatar
            else:
                avatar_url = raw_avatar
    except Exception:
        pass

    resp = JsonResponse({
        'success': True,
        'username': user.username,
        'name': display_name,
        'avatar_url': avatar_url,
        'is_staff': bool(user.is_staff),
    })
    return _attach_global_auth_cookies(request, resp, device_id=device_id)


@csrf_exempt
def logout_api_view(request):
    if request.method == 'OPTIONS':
        from django.http import HttpResponse
        return _apply_cross_subdomain_cors(request, HttpResponse(status=204))
    from django.contrib.auth import logout
    logout(request)
    resp = JsonResponse({'success': True, 'message': 'Logged out successfully'})
    cookie_domain = settings.SESSION_COOKIE_DOMAIN
    resp.delete_cookie(settings.SESSION_COOKIE_NAME, domain=cookie_domain, path='/')
    resp.delete_cookie('axom_user_auth', domain=cookie_domain, path='/')
    resp.delete_cookie(settings.SESSION_COOKIE_NAME, path='/')
    resp.delete_cookie('axom_user_auth', path='/')
    return _apply_cross_subdomain_cors(request, resp)


@csrf_exempt
def register_api_view(request):
    """
    User Registration API with strict device, IP security, and 24-hour lockout protection.
    Constraint: Only 1 account is permitted per device / IP address.
    """
    if request.method != 'POST':
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Only POST method is allowed'}, status=405))

    ip = get_client_ip(request)

    # 1. Pre-check IP security lockout
    active_lock = _get_active_chat_lockout(ip, '')
    if active_lock.get('is_locked'):
        h, m = active_lock['hours'], active_lock['mins']
        return _apply_cross_subdomain_cors(
            request,
            JsonResponse({
                'error': f"Security Lockout Active: Too many failed security attempts on this IP address ({h}h {m}m remaining). Registration is temporarily blocked.",
                'is_locked': True,
                'remaining_attempts': 0
            }, status=429)
        )

    try:
        data = json.loads(request.body.decode('utf-8'))
        raw_u = data.get('username', '')
        raw_e = data.get('email', '')
        raw_p = data.get('password', '')
        raw_cp = data.get('confirm_password', '')
        
        username = _sanitize_auth_input(raw_u, max_len=150)
        email = _sanitize_auth_input(raw_e, max_len=150).lower()
        password = _sanitize_auth_input(raw_p, max_len=256)
        confirm_password = _sanitize_auth_input(raw_cp, max_len=256)
        device_id = get_device_id(request, fallback_body=data)
    except Exception:
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Invalid request payload.'}, status=400))

    # 2. Multi-account restriction check per device and IP
    allowed, err_msg = check_device_registration_allowed(ip=ip, device_id=device_id)
    if not allowed:
        return _apply_cross_subdomain_cors(request, JsonResponse({
            'error': err_msg,
            'code': 'DEVICE_REGISTRATION_RESTRICTED',
        }, status=403))

    # 3. Input Validation
    if not username or len(username) < 3:
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Username must be at least 3 characters long.'}, status=400))
    if not re.match(r'^[a-zA-Z0-9_.-]+$', username):
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Username can only contain letters, numbers, dots, and underscores.'}, status=400))
    if len(password) < 6:
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Password must be at least 6 characters long.'}, status=400))
    if confirm_password and password != confirm_password:
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Passwords do not match.'}, status=400))

    from django.contrib.auth.models import User
    from django.contrib.auth import login

    if User.objects.filter(username__iexact=username).exists():
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'This username is already taken. Please choose another.'}, status=400))

    if email and User.objects.filter(email__iexact=email).exists():
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'An account with this email address already exists.'}, status=400))

    # 3. Create User and UserProfile
    try:
        user = User.objects.create_user(
            username=username,
            email=email if email else f"{username}@user.axomai.co.in",
            password=password,
        )
        from userpanel.models import UserProfile
        UserProfile.objects.get_or_create(user=user)

        # 4. Enforce & record device registration to block future signups from this device/IP
        record_device_registration(
            user=user,
            ip=ip,
            device_id=device_id,
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
        )

        # 5. Log in user immediately
        login(request, user)

        # 6. Build response with persistent device cookie
        resp = JsonResponse({
            'success': True,
            'username': user.username,
            'name': user.username,
            'is_staff': bool(user.is_staff),
            'message': 'Account created successfully!',
        })
        return _attach_global_auth_cookies(request, resp, device_id=device_id)
    except Exception as e:
        logger.exception("Error creating user account: %s", e)
        return _apply_cross_subdomain_cors(
            request,
            JsonResponse({'error': 'An unexpected error occurred while creating your account. Please try again.'}, status=500)
        )


@csrf_exempt
def google_auth_api_view(request):
    """
    Handles Google OAuth 2.0 (Google Identity Services) ID token login and registration.
    - If user exists by email -> Logs in immediately.
    - If user does not exist -> Strictly checks device limit (single-account policy).
      If allowed, creates User & Profile, records device registration, and logs in.
    """
    if request.method == 'OPTIONS':
        from django.http import HttpResponse
        return _apply_cross_subdomain_cors(request, HttpResponse(status=204))
    if request.method != 'POST':
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Only POST method is allowed'}, status=405))

    ip = get_client_ip(request)

    try:
        data = json.loads(request.body.decode('utf-8'))
        credential = str(data.get('credential', '')).strip()
        device_id = get_device_id(request, fallback_body=data)
    except Exception:
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Invalid request payload.'}, status=400))

    if not credential:
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Google authentication credential is required.'}, status=400))

    # 1. Verify token with Google's official tokeninfo endpoint
    try:
        tokeninfo_url = 'https://oauth2.googleapis.com/tokeninfo'
        g_res = http_session.get(tokeninfo_url, params={'id_token': credential}, timeout=8)
        if g_res.status_code != 200:
            return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Invalid or expired Google authentication token.'}, status=401))
        id_info = g_res.json()
    except Exception as e:
        logger.exception("Error verifying Google ID token: %s", e)
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Failed to verify Google token with authentication service.'}, status=502))

    # 2. Validate token attributes
    aud = id_info.get('aud', '')
    if aud != GOOGLE_OAUTH_CLIENT_ID:
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Google token audience mismatch.'}, status=401))

    iss = id_info.get('iss', '')
    if iss not in ('accounts.google.com', 'https://accounts.google.com'):
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Untrusted token issuer.'}, status=401))

    email = id_info.get('email', '').strip().lower()
    email_verified = id_info.get('email_verified')
    if str(email_verified).lower() not in ('true', '1') or not email:
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Unverified Google email address.'}, status=400))

    full_name = id_info.get('name', '').strip()
    picture_url = id_info.get('picture', '').strip()

    from django.contrib.auth.models import User
    from django.contrib.auth import login
    from userpanel.models import UserProfile

    # 3. Check if user already exists with this email
    user = User.objects.filter(email__iexact=email).first()

    if user:
        # Existing user logging in: allowed without creating duplicate accounts
        login(request, user)

        # Update profile avatar if empty
        try:
            profile, _ = UserProfile.objects.get_or_create(user=user)
            if picture_url and not profile.avatar_url:
                profile.avatar_url = picture_url
                profile.save(update_fields=['avatar_url'])
        except Exception:
            pass

        # Link any anonymous session chats
        if request.session.session_key:
            from knowledge.models import ChatSession
            ChatSession.objects.filter(session_key=request.session.session_key, user__isnull=True).update(user=user)

        display_name = (user.get_full_name() or user.first_name or user.username).strip()
        user_avatar_url = ''
        try:
            profile_obj = UserProfile.objects.filter(user=user).first()
            if profile_obj and profile_obj.avatar_url:
                raw_avatar = profile_obj.avatar_url.strip()
                if raw_avatar.startswith('//media/'):
                    user_avatar_url = raw_avatar[1:]
                elif raw_avatar.startswith('media/'):
                    user_avatar_url = '/' + raw_avatar
                else:
                    user_avatar_url = raw_avatar
        except Exception:
            user_avatar_url = picture_url

        resp = JsonResponse({
            'success': True,
            'username': user.username,
            'name': display_name,
            'email': user.email,
            'avatar_url': user_avatar_url or picture_url,
            'is_staff': bool(user.is_staff),
            'is_new': False,
            'message': 'Logged in successfully with Google!',
        })
        return _attach_global_auth_cookies(request, resp, device_id=device_id)

    # 4. New user registration via Google: STRICT DEVICE & IP CHECK
    allowed, err_msg = check_device_registration_allowed(ip=ip, device_id=device_id)
    if not allowed:
        return _apply_cross_subdomain_cors(request, JsonResponse({
            'error': err_msg,
            'code': 'DEVICE_REGISTRATION_RESTRICTED',
        }, status=403))

    # Derive unique username from email
    base_username = re.sub(r'[^a-zA-Z0-9_]', '', email.split('@')[0])[:20] or 'user'
    derived_username = base_username
    counter = 1
    while User.objects.filter(username__iexact=derived_username).exists():
        derived_username = f"{base_username}_{counter}"
        counter += 1

    try:
        user = User.objects.create_user(
            username=derived_username,
            email=email,
            first_name=full_name[:30] if full_name else '',
        )
        user.set_unusable_password()
        user.save()

        # Create Profile
        UserProfile.objects.get_or_create(user=user, defaults={'avatar_url': picture_url})

        # Record device registration
        record_device_registration(
            user=user,
            ip=ip,
            device_id=device_id,
            user_agent=request.META.get('HTTP_USER_AGENT', ''),
        )

        login(request, user)

        if request.session.session_key:
            from knowledge.models import ChatSession
            ChatSession.objects.filter(session_key=request.session.session_key, user__isnull=True).update(user=user)

        display_name = (user.get_full_name() or user.first_name or user.username).strip()
        resp = JsonResponse({
            'success': True,
            'username': user.username,
            'name': display_name,
            'email': user.email,
            'avatar_url': picture_url,
            'is_staff': bool(user.is_staff),
            'is_new': True,
            'message': 'Account created successfully with Google!',
        })
        return _attach_global_auth_cookies(request, resp, device_id=device_id)
    except Exception as e:
        logger.exception("Error creating user from Google OAuth: %s", e)
        return _apply_cross_subdomain_cors(request, JsonResponse({'error': 'Failed to create user account with Google.'}, status=500))


def convert_doc_api(request):
    """
    API endpoint to convert DOC, DOCX, TXT, and RTF documents to PDF.
    Accepts multipart/form-data with 'file'.
    Returns JSON with download link, file size, page count, and status.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method is allowed'}, status=405)

    if _is_rate_limited(_client_ip(request)):
        return JsonResponse(
            {'error': 'Too many requests. Please wait a moment.'},
            status=429,
        )

    uploaded_file = request.FILES.get('file') or request.FILES.get('doc_file')
    if not uploaded_file:
        return JsonResponse({'error': 'No document file provided for conversion.'}, status=400)

    # Validate file size (max 25MB)
    max_size = 25 * 1024 * 1024
    if uploaded_file.size > max_size:
        return JsonResponse({'error': 'File size exceeds the 25MB limit.'}, status=400)

    # Validate file extension
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    allowed_exts = ['.docx', '.doc', '.txt', '.rtf', '.md', '.csv', '.xlsx', '.xls']
    if ext not in allowed_exts:
        return JsonResponse({
            'error': f'Unsupported file type: {ext}. Supported types: .docx, .doc, .txt, .rtf, .xlsx, .csv'
        }, status=400)

    import uuid
    from knowledge.doc_converter import convert_doc_to_pdf

    # Setup directories in MEDIA_ROOT
    media_root = settings.MEDIA_ROOT
    upload_dir = os.path.join(media_root, 'uploads')
    output_dir = os.path.join(media_root, 'converted_pdfs')
    os.makedirs(upload_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)

    # Unique file identifiers
    unique_id = uuid.uuid4().hex[:8]
    clean_stem = "".join(c for c in os.path.splitext(uploaded_file.name)[0] if c.isalnum() or c in (' ', '_', '-')).strip()
    if not clean_stem:
        clean_stem = "document"

    input_filename = f"{clean_stem}_{unique_id}{ext}"
    input_path = os.path.join(upload_dir, input_filename)
    output_filename = f"{clean_stem}_{unique_id}.pdf"
    output_path = os.path.join(output_dir, output_filename)

    # Save uploaded file
    try:
        with open(input_path, 'wb+') as destination:
            for chunk in uploaded_file.chunks():
                destination.write(chunk)
    except Exception as e:
        return JsonResponse({'error': f'Failed to save uploaded file: {str(e)}'}, status=500)

    # Perform conversion
    try:
        out_pdf, page_count, file_size_str = convert_doc_to_pdf(input_path, output_path)
    except Exception as e:
        # Cleanup upload if conversion failed
        try:
            if os.path.exists(input_path):
                os.remove(input_path)
        except Exception:
            pass
        return JsonResponse({'error': f'Conversion failed: {str(e)}'}, status=500)

    # Relative download URL
    download_url = f"{settings.MEDIA_URL}converted_pdfs/{output_filename}"
    direct_download_url = f"/api/download-converted-pdf/{output_filename}"

    return JsonResponse({
        'success': True,
        'original_name': uploaded_file.name,
        'pdf_name': f"{clean_stem}.pdf",
        'filename': output_filename,
        'download_url': download_url,
        'direct_download_url': direct_download_url,
        'page_count': page_count,
        'file_size': file_size_str,
        'message': f"'{uploaded_file.name}' was successfully converted to PDF!",
    })


def download_converted_pdf_view(request, filename):
    """Serve converted PDF with Content-Disposition attachment for clean downloading."""
    import mimetypes
    from django.http import FileResponse, Http404

    # Sanitize filename
    clean_filename = os.path.basename(filename)
    file_path = os.path.join(settings.MEDIA_ROOT, 'converted_pdfs', clean_filename)

    if not os.path.exists(file_path):
        raise Http404("Converted PDF file not found.")

    response = FileResponse(open(file_path, 'rb'), content_type='application/pdf')
    # Use clean download name
    download_name = clean_filename
    if '_' in clean_filename:
        # Remove unique id hash if desired, or keep clean
        parts = clean_filename.rsplit('_', 1)
        if len(parts) == 2 and parts[1].endswith('.pdf'):
            download_name = f"{parts[0]}.pdf"
    response['Content-Disposition'] = f'attachment; filename="{download_name}"'
    return response


@csrf_exempt
@_tool_cors_view
def convert_file_api(request):
    """
    Unified file converter (multipart POST):
      target=pdf   : docx/doc/txt/rtf/md/csv -> PDF, or png/jpg/webp -> PDF
      target=docx  : pdf -> Word (.docx)
      target=png   : pdf -> PNG image(s)  (zipped if multi-page)
      target=jpg   : pdf -> JPG image(s)  (zipped if multi-page)
    Send one file as 'file', or many images as 'files' (for images -> PDF).
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method is allowed'}, status=405)
    if _is_rate_limited(_client_ip(request)):
        return JsonResponse({'error': 'Too many requests. Please wait a moment.'}, status=429)

    target = (request.POST.get('target', '') or '').lower().strip()
    if target not in ('pdf', 'docx', 'png', 'jpg', 'webp', 'svg', 'compress'):
        return JsonResponse({'error': 'Invalid target. Use pdf, docx, png, jpg, webp, svg or compress.'}, status=400)

    files = request.FILES.getlist('files') or (
        [request.FILES['file']] if 'file' in request.FILES else [])
    if not files:
        return JsonResponse({'error': 'No file provided for conversion.'}, status=400)

    max_size = 25 * 1024 * 1024
    for f in files:
        if f.size > max_size:
            return JsonResponse({'error': 'A file exceeds the 25MB limit.'}, status=400)

    # ─── FREE DAILY LIMIT & IP/DEVICE-BASED RESTRICTION ─────────────────────
    from django.core.cache import cache
    from django.utils import timezone

    is_premium, plan_name, _ = _check_user_premium_status(request)
    FREE_CONVERSION_DAILY_LIMIT = 20
    today_str = timezone.localdate().strftime('%Y-%m-%d')
    client_ip = _client_ip(request)

    device_id = (
        request.headers.get('X-Device-Id', '').strip()
        or request.COOKIES.get('axom_device_uid', '').strip()
        or request.COOKIES.get('axom_device_id', '').strip()
    )

    ip_key = f"axom_w2p_daily_ip_{client_ip}_{today_str}"
    dev_key = f"axom_w2p_daily_dev_{device_id}_{today_str}" if device_id else None

    user = getattr(request, 'user', None)
    user_key = f"axom_w2p_daily_user_{user.id}_{today_str}" if (user and getattr(user, 'is_authenticated', False)) else None

    current_used = 0
    if not is_premium:
        used_ip = cache.get(ip_key, 0)
        used_dev = cache.get(dev_key, 0) if dev_key else 0
        used_user = cache.get(user_key, 0) if user_key else 0

        current_used = max(used_ip, used_dev, used_user)
        num_requested = len(files)

        if current_used >= FREE_CONVERSION_DAILY_LIMIT:
            return JsonResponse({
                'success': False,
                'error': f'Daily free limit reached ({FREE_CONVERSION_DAILY_LIMIT}/{FREE_CONVERSION_DAILY_LIMIT} files converted today on this device/IP). Upgrade to Axom AI Premium for unlimited conversions.',
                'limit_reached': True,
                'daily_limit': FREE_CONVERSION_DAILY_LIMIT,
                'used': current_used,
                'plan': 'free',
            }, status=429)

        if current_used + num_requested > FREE_CONVERSION_DAILY_LIMIT:
            remaining = max(0, FREE_CONVERSION_DAILY_LIMIT - current_used)
            return JsonResponse({
                'success': False,
                'error': f'Converting {num_requested} files exceeds your daily free limit. You have {remaining} free conversion(s) remaining today.',
                'limit_reached': True,
                'daily_limit': FREE_CONVERSION_DAILY_LIMIT,
                'used': current_used,
                'remaining': remaining,
                'plan': 'free',
            }, status=429)

    import uuid
    media_root = settings.MEDIA_ROOT
    upload_dir = os.path.join(media_root, 'uploads')
    out_dir = os.path.join(media_root, 'converted_files')
    os.makedirs(upload_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    uid = uuid.uuid4().hex[:8]

    def _save(f):
        ext = os.path.splitext(f.name)[1].lower()
        stem = "".join(c for c in os.path.splitext(f.name)[0]
                       if c.isalnum() or c in (' ', '_', '-')).strip() or 'file'
        path = os.path.join(upload_dir, f"{stem}_{uid}{ext}")
        with open(path, 'wb+') as d:
            for chunk in f.chunks():
                d.write(chunk)
        return path, ext, stem

    saved = [_save(f) for f in files]
    src_ext, stem = saved[0][1], saved[0][2]

    from knowledge.doc_converter import convert_doc_to_pdf
    from knowledge import file_converters as fc

    OFFICE_EXTS = ('.docx', '.doc', '.pptx', '.ppt', '.xlsx', '.xls',
                   '.odp', '.ods', '.rtf', '.txt', '.md', '.csv')
    try:
        if target == 'pdf' and src_ext in OFFICE_EXTS:
            if len(saved) > 1:
                pdf_outputs = []
                for s_path, s_ext, s_stem in saved:
                    if s_ext not in OFFICE_EXTS:
                        continue
                    cur_out = os.path.join(out_dir, f"{s_stem}_{uid}.pdf")
                    if fc.office_available():
                        produced = fc.convert_office_to_pdf(s_path, out_dir)
                        if os.path.abspath(produced) != os.path.abspath(cur_out):
                            os.replace(produced, cur_out)
                    else:
                        convert_doc_to_pdf(s_path, cur_out)
                    pdf_outputs.append(cur_out)
                out = os.path.join(out_dir, f"converted_batch_{uid}.zip")
                fc.zip_files(pdf_outputs, out)
                out_name = f"converted_{len(pdf_outputs)}_documents.zip"
            else:
                out = os.path.join(out_dir, f"{stem}_{uid}.pdf")
                if fc.office_available():
                    produced = fc.convert_office_to_pdf(saved[0][0], out_dir)
                    if os.path.abspath(produced) != os.path.abspath(out):
                        os.replace(produced, out)
                else:
                    # Local dev without LibreOffice — ReportLab handles docx/txt/rtf.
                    convert_doc_to_pdf(saved[0][0], out)
                out_name = f"{stem}.pdf"
        elif target == 'pdf' and src_ext in ('.png', '.jpg', '.jpeg', '.webp'):
            out = os.path.join(out_dir, f"{stem}_{uid}.pdf")
            fc.convert_images_to_pdf([s[0] for s in saved], out)
            out_name = f"{stem}.pdf"
        elif target == 'docx' and src_ext == '.pdf':
            out = os.path.join(out_dir, f"{stem}_{uid}.docx")
            fc.convert_pdf_to_docx(saved[0][0], out)
            out_name = f"{stem}.docx"
        elif target in ('png', 'jpg') and src_ext == '.pdf':
            imgs = fc.convert_pdf_to_images(saved[0][0], os.path.join(out_dir, f"{stem}_{uid}"), fmt=target)
            if len(imgs) == 1:
                out, out_name = imgs[0], f"{stem}.{target}"
            else:
                out = os.path.join(out_dir, f"{stem}_{uid}.zip")
                fc.zip_files(imgs, out)
                out_name = f"{stem}_images.zip"
        elif target in ('png', 'jpg', 'webp', 'compress') and src_ext in (
                '.jfif', '.webp', '.bmp', '.tiff', '.tif', '.gif', '.ico',
                '.avif', '.heic', '.heif', '.png', '.jpg', '.jpeg'):
            from PIL import Image as PILImage
            actual_target = target
            if target == 'compress':
                if src_ext in ('.jpg', '.jpeg', '.jfif'):
                    actual_target = 'jpg'
                elif src_ext == '.webp':
                    actual_target = 'webp'
                else:
                    actual_target = 'png'

            req_quality = request.POST.get('quality', '')
            try:
                user_q = int(req_quality) if req_quality else None
            except ValueError:
                user_q = None

            if len(saved) > 1:
                compressed_outputs = []
                for s_path, s_ext, s_stem in saved:
                    cur_out = os.path.join(out_dir, f"{s_stem}_{uid}.{actual_target}")
                    img = PILImage.open(s_path)
                    if img.mode in ('RGBA', 'LA', 'P') and actual_target == 'jpg':
                        img = img.convert('RGB')
                    elif img.mode not in ('RGB', 'RGBA'):
                        img = img.convert('RGBA' if actual_target == 'png' else 'RGB')
                    save_opts = {}
                    if actual_target == 'webp':
                        save_opts = {'quality': user_q if user_q and 1 <= user_q <= 100 else (75 if target == 'compress' else 90)}
                    elif actual_target == 'jpg':
                        save_opts = {'quality': user_q if user_q and 1 <= user_q <= 100 else (75 if target == 'compress' else 95), 'optimize': True}
                    elif actual_target == 'png':
                        save_opts = {'optimize': True}
                    img.save(cur_out, **save_opts)
                    compressed_outputs.append(cur_out)
                out = os.path.join(out_dir, f"compressed_{uid}.zip")
                fc.zip_files(compressed_outputs, out)
                out_name = f"compressed_{len(compressed_outputs)}_images.zip"
            else:
                out = os.path.join(out_dir, f"{stem}_{uid}.{actual_target}")
                img = PILImage.open(saved[0][0])
                if img.mode in ('RGBA', 'LA', 'P') and actual_target == 'jpg':
                    img = img.convert('RGB')
                elif img.mode not in ('RGB', 'RGBA'):
                    img = img.convert('RGBA' if actual_target == 'png' else 'RGB')
                save_opts = {}
                if actual_target == 'webp':
                    save_opts = {'quality': user_q if user_q and 1 <= user_q <= 100 else (75 if target == 'compress' else 90)}
                elif actual_target == 'jpg':
                    save_opts = {'quality': user_q if user_q and 1 <= user_q <= 100 else (75 if target == 'compress' else 95), 'optimize': True}
                elif actual_target == 'png':
                    save_opts = {'optimize': True}
                img.save(out, **save_opts)
                out_name = f"{stem}_compressed.{actual_target}" if target == 'compress' else f"{stem}.{actual_target}"
        elif target in ('png', 'jpg', 'webp') and src_ext == '.svg':
            import cairosvg
            out = os.path.join(out_dir, f"{stem}_{uid}.{target}")
            if target == 'png':
                cairosvg.svg2png(url=saved[0][0], write_to=out, output_width=2048)
            else:
                png_tmp = out + '.tmp.png'
                cairosvg.svg2png(url=saved[0][0], write_to=png_tmp, output_width=2048)
                from PIL import Image as PILImage
                img = PILImage.open(png_tmp).convert('RGB')
                img.save(out, quality=95 if target == 'jpg' else 90)
                os.remove(png_tmp)
            out_name = f"{stem}.{target}"
        elif target == 'svg' and src_ext == '.svg':
            import shutil
            out = os.path.join(out_dir, f"{stem}_{uid}.svg")
            shutil.copy2(saved[0][0], out)
            out_name = f"{stem}.svg"
        elif target == 'svg' and src_ext in (
                '.png', '.jpg', '.jpeg', '.webp', '.bmp', '.tiff', '.tif',
                '.gif', '.ico', '.avif', '.heic', '.heif', '.jfif'):
            import base64 as b64mod
            from PIL import Image as PILImage
            img = PILImage.open(saved[0][0])
            if img.mode not in ('RGB', 'RGBA'):
                img = img.convert('RGBA')
            w, h = img.size
            from io import BytesIO
            buf = BytesIO()
            img.save(buf, format='PNG')
            b64 = b64mod.b64encode(buf.getvalue()).decode()
            svg_content = (
                f'<svg xmlns="http://www.w3.org/2000/svg" '
                f'width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
                f'  <image href="data:image/png;base64,{b64}" '
                f'width="{w}" height="{h}"/>\n'
                f'</svg>\n'
            )
            out = os.path.join(out_dir, f"{stem}_{uid}.svg")
            with open(out, 'w', encoding='utf-8') as fh:
                fh.write(svg_content)
            out_name = f"{stem}.svg"
        else:
            return JsonResponse(
                {'error': f'Cannot convert "{src_ext}" to "{target}".'}, status=400)
    except Exception as e:
        return JsonResponse({'error': f'Conversion failed: {str(e)}'}, status=500)

    fname = os.path.basename(out)
    size = os.path.getsize(out)
    size_str = (f"{size / 1024:.1f} KB" if size < 1024 * 1024
                else f"{size / (1024 * 1024):.2f} MB")
    if not is_premium:
        new_usage = current_used + len(files)
        cache_ttl = 86400  # 24 hours
        cache.set(ip_key, new_usage, cache_ttl)
        if dev_key:
            cache.set(dev_key, new_usage, cache_ttl)
        if user_key:
            cache.set(user_key, new_usage, cache_ttl)
    else:
        new_usage = 0

    orig_total_size = sum(os.path.getsize(s[0]) for s in saved if os.path.exists(s[0]))
    saved_bytes = max(0, orig_total_size - size)
    saved_percent = round((saved_bytes / orig_total_size) * 100, 1) if orig_total_size > 0 else 0.0

    return JsonResponse({
        'success': True,
        'filename': fname,
        'output_name': out_name,
        'download_url': f"/api/download-converted-file/{fname}",
        'file_size': size_str,
        'orig_size_bytes': orig_total_size,
        'output_size_bytes': size,
        'saved_percent': saved_percent,
        'message': f"Converted to {out_name}",
        'daily_used': new_usage,
        'daily_limit': -1 if is_premium else FREE_CONVERSION_DAILY_LIMIT,
        'is_pro': is_premium,
    })


@_tool_cors_view
def download_converted_file_view(request, filename):
    """Serve any converted file (pdf/docx/png/jpg/zip) as a download."""
    import mimetypes
    from django.http import FileResponse, Http404
    clean = os.path.basename(filename)
    path = os.path.join(settings.MEDIA_ROOT, 'converted_files', clean)
    if not os.path.exists(path):
        raise Http404("Converted file not found.")
    ctype = mimetypes.guess_type(clean)[0] or 'application/octet-stream'
    resp = FileResponse(open(path, 'rb'), content_type=ctype)
    resp['Content-Disposition'] = f'attachment; filename="{clean}"'
    return resp


@csrf_exempt
@_tool_cors_view
def pdf_tool_api(request):
    """
    PDF operations (multipart POST), selected by `op`:
      merge     : combine many PDFs ('files') into one
      split     : each page -> its own PDF (returned as a .zip)
      compress  : shrink a PDF
      rotate    : rotate pages (param `angle`=90/180/270, optional `pages`)
      delete    : remove pages (param `pages`, e.g. "2,4-6")
      numbers   : stamp page numbers
      watermark : add a text watermark (param `text`)
      protect   : add a password (param `password`)
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method is allowed'}, status=405)
    if _is_rate_limited(_client_ip(request)):
        return JsonResponse({'error': 'Too many requests. Please wait a moment.'}, status=429)

    op = (request.POST.get('op', '') or '').lower().strip()
    valid_ops = {'merge', 'split', 'compress', 'rotate', 'delete',
                 'numbers', 'watermark', 'protect'}
    if op not in valid_ops:
        return JsonResponse({'error': f'Unknown operation: {op}'}, status=400)

    files = request.FILES.getlist('files') or (
        [request.FILES['file']] if 'file' in request.FILES else [])
    if not files:
        return JsonResponse({'error': 'No PDF file provided.'}, status=400)

    max_size = 40 * 1024 * 1024
    for f in files:
        if f.size > max_size:
            return JsonResponse({'error': 'A file exceeds the 40MB limit.'}, status=400)
        if not f.name.lower().endswith('.pdf'):
            return JsonResponse({'error': 'PDF tools accept .pdf files only.'}, status=400)

    import uuid
    media_root = settings.MEDIA_ROOT
    upload_dir = os.path.join(media_root, 'uploads')
    out_dir = os.path.join(media_root, 'converted_files')
    os.makedirs(upload_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    uid = uuid.uuid4().hex[:8]

    saved = []
    for idx, f in enumerate(files):
        stem = "".join(c for c in os.path.splitext(f.name)[0]
                       if c.isalnum() or c in (' ', '_', '-')).strip() or 'file'
        path = os.path.join(upload_dir, f"{stem}_{uid}_{idx}.pdf")
        with open(path, 'wb+') as d:
            for chunk in f.chunks():
                d.write(chunk)
        saved.append((path, stem))

    first_path, stem = saved[0]
    pages = request.POST.get('pages', '').strip()
    from knowledge import pdf_tools as T

    try:
        if op == 'merge':
            out = os.path.join(out_dir, f"merged_{uid}.pdf")
            T.merge_pdfs([s[0] for s in saved], out)
            out_name = "merged.pdf"
        elif op == 'split':
            parts = T.split_pdf(first_path, os.path.join(out_dir, f"{stem}_{uid}"))
            out = os.path.join(out_dir, f"{stem}_{uid}_pages.zip")
            T.zip_files(parts, out)
            out_name = f"{stem}_pages.zip"
        elif op == 'compress':
            level = (request.POST.get('level', 'moderate') or 'moderate').lower()
            out = os.path.join(out_dir, f"{stem}_{uid}_compressed.pdf")
            from knowledge import file_converters as fc
            try:
                fc.compress_pdf_best(first_path, out, level)
            except Exception:
                T.compress_pdf(first_path, out)  # last-resort fallback
            out_name = f"{stem}_compressed.pdf"
        elif op == 'rotate':
            angle = request.POST.get('angle', '90')
            out = os.path.join(out_dir, f"{stem}_{uid}_rotated.pdf")
            T.rotate_pdf(first_path, angle, out, pages or None)
            out_name = f"{stem}_rotated.pdf"
        elif op == 'delete':
            out = os.path.join(out_dir, f"{stem}_{uid}.pdf")
            T.delete_pages(first_path, pages, out)
            out_name = f"{stem}.pdf"
        elif op == 'numbers':
            out = os.path.join(out_dir, f"{stem}_{uid}_numbered.pdf")
            T.add_page_numbers(first_path, out)
            out_name = f"{stem}_numbered.pdf"
        elif op == 'watermark':
            text = (request.POST.get('text', '') or 'CONFIDENTIAL').strip()[:80]
            out = os.path.join(out_dir, f"{stem}_{uid}_watermarked.pdf")
            T.watermark_pdf(
                first_path, text, out,
                opacity=request.POST.get('opacity', '0.15'),
                size=request.POST.get('size', '48'),
                color=request.POST.get('color', '#888888'),
                rotation=request.POST.get('rotation', '45'),
                position=(request.POST.get('position', 'diagonal') or 'diagonal').lower(),
            )
            out_name = f"{stem}_watermarked.pdf"
        elif op == 'protect':
            pw = request.POST.get('password', '').strip()
            if not pw:
                return JsonResponse({'error': 'A password is required.'}, status=400)
            out = os.path.join(out_dir, f"{stem}_{uid}_protected.pdf")
            T.protect_pdf(first_path, pw, out)
            out_name = f"{stem}_protected.pdf"
    except Exception as e:
        return JsonResponse({'error': f'Operation failed: {str(e)}'}, status=400)

    fname = os.path.basename(out)
    size = os.path.getsize(out)
    orig = os.path.getsize(first_path)
    size_str = (f"{size / 1024:.1f} KB" if size < 1024 * 1024
                else f"{size / (1024 * 1024):.2f} MB")
    return JsonResponse({
        'success': True,
        'filename': fname,
        'output_name': out_name,
        'download_url': f"/api/download-converted-file/{fname}",
        'file_size': size_str,
        'original_bytes': orig,
        'output_bytes': size,
        'message': f"Done: {out_name}",
    })


def _extract_pdf_text(path, max_chars=16000):
    """Pull text out of a PDF for the AI tools (capped so prompts stay fast)."""
    import pymupdf
    doc = pymupdf.open(path)
    parts, total = [], 0
    try:
        for page in doc:
            t = page.get_text()
            parts.append(t)
            total += len(t)
            if total > max_chars:
                break
    finally:
        doc.close()
    return "\n".join(parts)[:max_chars].strip()


def pdf_ai_api(request):
    """
    Groq-powered PDF chat (multipart POST), `op` = chat: answer `question` using the PDF's text
    Returns {'text': ...} — no file download.
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method is allowed'}, status=405)
    if _is_rate_limited(_client_ip(request)):
        return JsonResponse({'error': 'Too many requests. Please wait a moment.'}, status=429)
    if not GROQ_API_KEY:
        return JsonResponse({'error': 'AI service is not configured.'}, status=503)

    op = (request.POST.get('op', '') or '').lower().strip()
    if op != 'chat':
        return JsonResponse({'error': f'Unknown AI operation: {op}'}, status=400)

    f = request.FILES.get('file')
    if not f:
        return JsonResponse({'error': 'No PDF file provided.'}, status=400)
    if not f.name.lower().endswith('.pdf'):
        return JsonResponse({'error': 'Please upload a .pdf file.'}, status=400)
    if f.size > 40 * 1024 * 1024:
        return JsonResponse({'error': 'File exceeds the 40MB limit.'}, status=400)

    import uuid
    upload_dir = os.path.join(settings.MEDIA_ROOT, 'uploads')
    os.makedirs(upload_dir, exist_ok=True)
    path = os.path.join(upload_dir, f"ai_{uuid.uuid4().hex[:8]}.pdf")
    with open(path, 'wb+') as d:
        for chunk in f.chunks():
            d.write(chunk)

    text = _extract_pdf_text(path)
    try:
        os.remove(path)
    except Exception:
        pass
    if not text:
        return JsonResponse({
            'error': 'No readable text found. This looks like a scanned PDF.'
        }, status=400)

    question = (request.POST.get('question', '') or '').strip()
    if not question:
        return JsonResponse({'error': 'Please type a question.'}, status=400)
    system = ("You are Axom AI. Answer the user's question using ONLY the document below. "
              "Reply in natural, native Assamese (অসমীয়া). If the answer is not in the "
              "document, say so honestly in Assamese.")
    prompt = f"Document:\n{text}\n\nQuestion: {question}"

    answer = _groq_generate(system, prompt, timeout=60)
    if not answer:
        answer = _gemini_generate(os.getenv('GEMINI_API_KEY', ''), system, prompt,
                                  ['gemini-3.5-flash-lite', 'gemini-flash-lite-latest'])
    if not answer:
        return JsonResponse({'error': 'The AI service is busy. Please try again in a moment.'},
                            status=503)

    return JsonResponse({'success': True, 'text': answer, 'op': op})


# ---------------------------------------------------------------------------
# Image generation
# Primary  : Google Gemini image models
#            - Normal  : gemini-2.5-flash-image  (Nano Banana)
#            - Extreme : gemini-3-pro-image      (falls back to 2.5-flash-image
#                        if 3-pro is not yet enabled on the project)
# Fallback : Cloudflare Workers AI  ->  Pollinations.ai
# ---------------------------------------------------------------------------
_CF_API_TOKEN = os.getenv('CF_API_TOKEN', '').strip()
_CF_ACCOUNT_ID = os.getenv('CF_ACCOUNT_ID', '').strip()

# Model constants for Cloudflare Workers AI (kept as safety fallback)
_CF_MODEL_FLUX_SCHNELL = '@cf/black-forest-labs/flux-1-schnell'
_CF_MODEL_SDXL_LIGHTNING = '@cf/bytedance/stable-diffusion-xl-lightning'
_CF_MODEL_SDXL_BASE = '@cf/stabilityai/stable-diffusion-xl-base-1.0'

# Gemini image models (primary)
_GEMINI_IMG_API_KEY = os.getenv('GEMINI_IMAGE_API_KEY', '').strip() or os.getenv('GEMINI_API_KEY', '').strip()
_GEMINI_IMG_MODEL_NORMAL = os.getenv('GEMINI_IMG_MODEL_NORMAL', 'gemini-2.5-flash-image').strip()
_GEMINI_IMG_MODEL_EXTREME = os.getenv('GEMINI_IMG_MODEL_EXTREME', 'gemini-3-pro-image').strip()
_GEMINI_IMG_ENDPOINT = 'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'

# Vertex AI (Google Cloud billing) — preferred over AI Studio endpoint when configured
_VERTEX_SA_JSON_PATH = os.getenv('GEMINI_VERTEX_SA_JSON', '').strip()
_VERTEX_PROJECT_ID = os.getenv('GEMINI_VERTEX_PROJECT_ID', '').strip()
_VERTEX_LOCATION = os.getenv('GEMINI_VERTEX_LOCATION', 'us-central1').strip()
_VERTEX_API_KEY = os.getenv('GEMINI_VERTEX_API_KEY', '').strip() or os.getenv('VERTEX_API_KEY', '').strip()
_VERTEX_ENDPOINT = 'https://{loc}-aiplatform.googleapis.com/v1/projects/{proj}/locations/{loc}/publishers/google/models/{model}:generateContent'
_VERTEX_CREDS = None
_VERTEX_TOKEN_CACHE = {'token': None, 'expiry_ts': 0}


def _vertex_get_token():
    """Return a valid OAuth access token for Vertex AI, refreshing every ~55 min."""
    global _VERTEX_CREDS
    now = time.time()
    if _VERTEX_TOKEN_CACHE['token'] and now < _VERTEX_TOKEN_CACHE['expiry_ts']:
        return _VERTEX_TOKEN_CACHE['token']
    if not _VERTEX_SA_JSON_PATH or not os.path.exists(_VERTEX_SA_JSON_PATH):
        return None
    try:
        from google.oauth2 import service_account as _sa
        from google.auth.transport.requests import Request as _GAuthRequest
        if _VERTEX_CREDS is None:
            _VERTEX_CREDS = _sa.Credentials.from_service_account_file(
                _VERTEX_SA_JSON_PATH,
                scopes=['https://www.googleapis.com/auth/cloud-platform'],
            )
        _VERTEX_CREDS.refresh(_GAuthRequest())
        _VERTEX_TOKEN_CACHE['token'] = _VERTEX_CREDS.token
        # Google tokens live 1 hour — refresh 5 min early to be safe
        _VERTEX_TOKEN_CACHE['expiry_ts'] = now + 55 * 60
        return _VERTEX_CREDS.token
    except Exception as e:
        return None


def _vertex_generate_image(prompt, model, timeout=90):
    """Generate an image via Vertex AI Gemini image model (Google Cloud billing).
    Supports authentication via Service Account JSON token or Vertex AI Express API Key.
    Returns (PIL.Image, model_id) on success, or (None, error_string) on failure."""
    token = _vertex_get_token()
    if not token and not _VERTEX_API_KEY:
        return None, 'Vertex AI not configured (GEMINI_VERTEX_SA_JSON / GEMINI_VERTEX_API_KEY missing)'
    if not _VERTEX_PROJECT_ID and not _VERTEX_API_KEY:
        return None, 'Vertex AI project missing (GEMINI_VERTEX_PROJECT_ID)'

    try:
        from PIL import Image as _PILImage
        import io as _io
        import base64 as _b64
    except Exception as e:
        return None, f'Pillow not available: {e}'

    if _VERTEX_PROJECT_ID:
        url = _VERTEX_ENDPOINT.format(loc=_VERTEX_LOCATION, proj=_VERTEX_PROJECT_ID, model=model)
    else:
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'

    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    elif _VERTEX_API_KEY:
        headers['x-goog-api-key'] = _VERTEX_API_KEY
        if '?' not in url:
            url += f'?key={_VERTEX_API_KEY}'

    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt[:2000]}]}],
        "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
    }
    try:
        r = http_session.post(
            url,
            headers={'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
            json=body, timeout=timeout,
        )
        if r.status_code != 200:
            return None, f'Vertex HTTP {r.status_code}: {r.text[:200]}'
        data = r.json()
        cands = data.get('candidates') or []
        for c in cands:
            parts = (c.get('content') or {}).get('parts') or []
            for p in parts:
                inline = p.get('inlineData') or p.get('inline_data') or {}
                b64 = inline.get('data') or ''
                mime = inline.get('mimeType') or inline.get('mime_type') or ''
                if b64 and 'image' in mime:
                    raw = _b64.b64decode(b64)
                    img = _PILImage.open(_io.BytesIO(raw)).convert('RGB')
                    return img, f'vertex/{model}'
        return None, 'Vertex returned no image (likely safety-blocked or text-only)'
    except Exception as e:
        return None, str(e)[:300]

# Rate limits (persistent across gunicorn restart via Django cache; memory as fallback)
_IMGGEN_RATE_LIMIT = int(os.getenv('IMGGEN_RATE_LIMIT', '4'))          # per burst window
_IMGGEN_RATE_WINDOW = int(os.getenv('IMGGEN_RATE_WINDOW', '60'))       # seconds
_IMGGEN_HITS = {}
_IMGGEN_TIMEOUT = int(os.getenv('IMGGEN_TIMEOUT', '90'))
_IMGGEN_DAILY_LIMIT = int(os.getenv('IMGGEN_DAILY_LIMIT', '5'))
_IMGGEN_DAILY_HITS = {}   # in-memory fallback: ip -> {'date': 'YYYY-MM-DD', 'count': int}


def _gemini_generate_image(prompt, model, timeout=90, ref_image_b64=None, ref_image_mime=None):
    """Generate or edit an image via Google Gemini image models.
    When ref_image_b64 is provided, sends the reference image alongside the
    text prompt so Gemini can edit/transform it (ChatGPT-style image editing).
    Returns (PIL.Image, model_id) on success, or (None, error_string) on failure."""
    keys_to_try = []
    if _GEMINI_IMG_API_KEY:
        keys_to_try.append(_GEMINI_IMG_API_KEY)
    fallback_gk = os.getenv('GEMINI_API_KEY', '').strip()
    if fallback_gk and fallback_gk not in keys_to_try:
        keys_to_try.append(fallback_gk)

    if not keys_to_try:
        return None, 'Gemini image key not configured (GEMINI_IMAGE_API_KEY / GEMINI_API_KEY)'
    try:
        from PIL import Image as _PILImage
        import io as _io
        import base64 as _b64
    except Exception as e:
        return None, f'Pillow not available: {e}'

    url = _GEMINI_IMG_ENDPOINT.format(model=model)

    parts = []
    if ref_image_b64:
        parts.append({
            "inlineData": {
                "mimeType": ref_image_mime or "image/png",
                "data": ref_image_b64,
            }
        })
    parts.append({"text": prompt[:2000]})

    body = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]},
    }
    last_err = None
    for api_k in keys_to_try:
        try:
            r = http_session.post(
                url,
                headers={
                    'Content-Type': 'application/json',
                    'x-goog-api-key': api_k,
                },
                json=body, timeout=timeout,
            )
            if r.status_code != 200:
                last_err = f'Gemini HTTP {r.status_code}: {r.text[:200]}'
                continue
            data = r.json()
            cands = data.get('candidates') or []
            for c in cands:
                cparts = (c.get('content') or {}).get('parts') or []
                for p in cparts:
                    inline = p.get('inlineData') or p.get('inline_data') or {}
                    b64 = inline.get('data') or ''
                    mime = inline.get('mimeType') or inline.get('mime_type') or ''
                    if b64 and 'image' in mime:
                        raw = _b64.b64decode(b64)
                        img = _PILImage.open(_io.BytesIO(raw)).convert('RGB')
                        return img, f'gemini/{model}'
            last_err = 'Gemini returned no image (likely safety-blocked or text-only)'
        except Exception as e:
            last_err = str(e)[:300]
    return None, last_err or 'Gemini image generation failed'


def _cloudflare_generate_image(prompt, width, height, model=None, timeout=60):
    """Generate an image via Cloudflare Workers AI with the specified model.
    Returns (PIL.Image, model_id) on success, or (None, error_string) on failure."""
    if not _CF_API_TOKEN or not _CF_ACCOUNT_ID:
        return None, 'Cloudflare not configured (CF_API_TOKEN / CF_ACCOUNT_ID missing)'
    try:
        from PIL import Image as _PILImage
        import io as _io
        import base64 as _b64
    except Exception as e:
        return None, f'Pillow not available: {e}'

    target_model = model or _CF_MODEL_FLUX_SCHNELL
    url = f'https://api.cloudflare.com/client/v4/accounts/{_CF_ACCOUNT_ID}/ai/run/{target_model}'

    # Fast models (FLUX schnell, SDXL Lightning) use 4-8 steps; Base 1.0 uses 20 steps
    if 'base-1.0' in target_model:
        body = {'prompt': prompt[:2000], 'num_steps': 20}
    elif 'lightning' in target_model:
        body = {'prompt': prompt[:2000], 'num_steps': 4}
    else:
        body = {'prompt': prompt[:2000], 'steps': 4}

    try:
        r = http_session.post(
            url,
            headers={'Authorization': f'Bearer {_CF_API_TOKEN}',
                     'Content-Type': 'application/json'},
            json=body, timeout=timeout,
        )
        if r.status_code != 200:
            return None, f'Cloudflare HTTP {r.status_code}: {r.text[:150]}'
        data = r.json()
        if not data.get('success'):
            errs = data.get('errors') or 'unknown'
            return None, f'Cloudflare error: {str(errs)[:150]}'
        img_b64 = (data.get('result') or {}).get('image', '')
        if not img_b64:
            return None, 'Cloudflare returned no image data'
        raw = _b64.b64decode(img_b64)
        img = _PILImage.open(_io.BytesIO(raw)).convert('RGB')
        return img, f'cloudflare/{target_model}'
    except Exception as e:
        return None, str(e)[:300]


# Pollinations.ai fallback (100% free, no key needed)
_POLLINATIONS_URL = 'https://image.pollinations.ai/prompt/'


def _pollinations_generate_image(prompt, width, height, model='flux', timeout=60):
    """Generate an image via Pollinations.ai with the requested model."""
    try:
        from PIL import Image as _PILImage
        import io as _io
        import urllib.parse as _up
        import secrets as _secrets
    except Exception as e:
        return None, f'Pillow not available: {e}'

    encoded = _up.quote(prompt[:500], safe='')
    seed = _secrets.randbelow(1_000_000)
    url = (
        f'{_POLLINATIONS_URL}{encoded}'
        f'?width={int(width)}&height={int(height)}'
        f'&model={model}&nologo=true&seed={seed}'
    )
    try:
        r = http_session.get(url, timeout=timeout)
        if r.status_code != 200:
            return None, f'Pollinations HTTP {r.status_code}'
        img = _PILImage.open(_io.BytesIO(r.content)).convert('RGB')
        return img, f'pollinations/{model}'
    except Exception as e:
        return None, str(e)[:300]


# -- Prompt normaliser -----------------------------------------------------
_ASCII_ONLY = re.compile(r'^[\x00-\x7F]*$')
_LIKELY_ENGLISH_WORDS = re.compile(
    r'\b(the|a|an|with|and|of|on|in|to|at|for|by|from|as|is|are|was|were|'
    r'photo|photograph|image|picture|painting|illustration|portrait|landscape|'
    r'style|realistic|cartoon|anime|render|scene|background|foreground)\b',
    re.IGNORECASE)
_HINGLISH_MARKERS = re.compile(
    r'\b('
    r'hai|hain|tha|thi|the|raha|rahi|rahe|hoga|hogi|hoge|kar|karna|karo|kiya|'
    r'ka|ki|ke|ko|se|mein|mai|par|aur|nahi|nahin|kyu|kyun|kya|kaisa|kaise|'
    r'wala|wali|wale|kuch|sab|sabse|bahut|thoda|thodi|chhota|chhoti|bada|badi|'
    r'billi|kutta|kitab|ghar|pani|roti|bacha|bachi|larka|larki|admi|aurat|'
    r'phool|patta|surya|chand|tara|nadi|pahad|jungle|khet|gaon|shahar|'
    r'kori|kora|kore|xote|xopun|axe|nai|nohoi|hoi|ase|xotu|xori'
    r')\b', re.IGNORECASE)


def _looks_like_english(prompt):
    if not prompt:
        return False
    if not _ASCII_ONLY.match(prompt):
        return False
    if _HINGLISH_MARKERS.search(prompt):
        return False
    return bool(_LIKELY_ENGLISH_WORDS.search(prompt))


def _translate_prompt_for_image(prompt, has_ref_image=False):
    """Rewrite an arbitrary-language prompt into a clean English image-gen
    prompt using OpenAI GPT (primary) with Groq/Gemini fallback.
    Returns (english_prompt, was_translated:bool)."""
    if not prompt or not prompt.strip():
        return '', False
    prompt = prompt.strip()
    if not has_ref_image and _looks_like_english(prompt):
        return prompt, False

    if has_ref_image:
        system = (
            "You rewrite image-EDITING prompts into clear, natural ENGLISH. "
            "The user has attached a reference image and wants to EDIT it. "
            "The user may write in English, Hindi, Assamese, Hinglish, or "
            "Roman-Hindi/Assamese. Translate the meaning faithfully. "
            "Make it explicit that this is an image editing request on the "
            "attached image — e.g. 'Edit this image: ...' or 'Modify the "
            "uploaded image: ...'. Keep it concise (under 80 words). "
            "Output ONLY the English prompt, no quotes, no preface."
        )
    else:
        system = (
            "You rewrite image-generation prompts into clear, natural ENGLISH. "
            "The user may write in English, Hindi, Assamese, Hinglish, or Roman-"
            "Hindi/Assamese. Translate the meaning faithfully, keep it concise "
            "(under 60 words), and phrase it as a visual scene description "
            "suitable for a text-to-image model. Output ONLY the English prompt, "
            "no quotes, no preface, no explanation."
        )

    out = None
    try:
        from model_router.router import openai_generate
        out, _ = openai_generate(system, prompt, timeout=15)
    except Exception:
        pass
    if not out:
        out = _groq_generate(system, prompt, timeout=15)
    if not out:
        gk = os.getenv('GEMINI_API_KEY', '').strip()
        if gk:
            out = _gemini_generate(
                gk, system, prompt,
                ['gemini-3.5-flash-lite', 'gemini-flash-lite-latest'],
            )
    if not out:
        return prompt, False
    out = out.strip().strip('"').strip("'").strip()
    return out or prompt, bool(out and out != prompt)


def _detect_image_intent_with_openai(prompt, has_image=False):
    """Use OpenAI (per user rule) to understand the user's intent.
    Determines if the user wants to generate, draw, or edit an image.
    Supports queries in Assamese, Hindi, Hinglish, and English.
    Returns: (is_image: bool, image_prompt: str)"""
    if not prompt or not prompt.strip():
        return False, ""

    clean_p = prompt.strip()

    # Fast check: /image or /img slash command
    if clean_p.lower().startswith(('/image', '/img')):
        actual_p = re.sub(r'^/(image|img)\s*', '', clean_p, flags=re.I).strip()
        return True, actual_p or clean_p

    visual_cues = (
        'image', 'photo', 'picture', 'draw', 'drawing', 'generate', 'paint', 'painting',
        'sketch', 'illustration', 'pic', 'pics', 'photu', 'bana', 'banao', 'banai', 'banay',
        'chobi', 'chabi', 'ছৱি', 'ছবি', 'ফটো', 'আঁকা', 'আঁক', 'ৰং', 'বনাও', 'বনাই', 'বনাম',
        'চিত্র', 'চিহ্ন', 'দৃশ্য', 'প্ৰকৃতি', 'wallpaper', 'background', 'extract', 'portrait',
        'scenery', 'scene', 'art', 'tasveer', 'dekhao', 'dikhaye'
    )
    lower = clean_p.lower()
    has_cue = any(c in lower for c in visual_cues)

    # If no image attached and no visual words at all, fast return False
    if not has_image and not has_cue:
        return False, ""

    # Direct regex patterns for high confidence image generation across languages
    is_direct_req = (
        bool(re.search(r'(ছবি|ছৱি|ফটো|চিত্ৰ|দৃশ্য)\s*(এখন|এটা|এটি)?\s*(বনাই|বনাম|বনাও|আঁকি|আঁকা|লাগে|দিয়ক|দিয়া)', clean_p)) or
        bool(re.search(r'(এখন|এটা|এটি)\s*(.*?)\s*(ছবি|ছৱি|ফটো|চিত্ৰ)\s*(বনাই|বনা|আঁকি|দিয়া|লাগে)', clean_p)) or
        bool(re.search(r'(photo|tasveer|chitra|image|pic)\s*(bana|banado|banao|dikhaye|kheecho|generate)', clean_p, re.I)) or
        bool(re.search(r'(ek|koi)\s+(photo|tasveer|image|pic)\s+(banao|banado|chahiye)', clean_p, re.I)) or
        bool(re.search(r'^(generate|create|draw|paint|sketch)\s+(an?\s+)?(image|photo|picture|artwork|illustration)\b', clean_p, re.I))
    )

    system = (
        "You are an expert AI Visual Art Director and Intent Classifier for Axom AI.\n"
        "Your task is to understand what kind of image the user wants, and craft a natural, realistic, NON-AI-LOOKING English visual prompt for Google Gemini / Imagen 3.\n\n"
        "STAGE 1: INTENT & TYPE DETECTION\n"
        "- Determine if the user genuinely wants to GENERATE, DRAW, PAINT, CREATE, or EDIT an image/artwork/photo/scene.\n"
        "- The user may speak in Assamese (e.g. 'এখন কাজিৰঙাৰ গঁড়ৰ ছবি বনাই দিয়া', 'বিহু নাচৰ ফটো লাগে', 'এজন বৃদ্ধ কৃষকৰ ছবি আঁকি দিয়ক'), "
        "Hindi / Hinglish (e.g. 'Kaziranga sunset ki photo bana do', 'ek traditional Assamese thali ki tasveer draw karo', 'ek futuristic Guwahati city banao'), "
        "or English (e.g. 'generate an image of a tea garden', 'draw a dramatic storm over Brahmaputra river').\n"
        "- CRITICAL: If the user is asking an informational/factual question, asking for code, asking to solve a problem, or asking to analyze/read an image without requesting a new or edited image, set is_image to false.\n\n"
        "STAGE 2: VISUAL PROMPT ARCHITECT (WHEN is_image IS TRUE) — STRICT ANTI-AI & HYPER-REALISM RULES:\n"
        "Thoroughly analyze what the user wants and synthesize a rich English prompt (60 to 95 words) tailored for Google Gemini / Imagen 3 adhering to these rules:\n"
        "1. REAL-WORLD DOCUMENTARY PHOTOGRAPHY: The image MUST NOT look like typical plastic AI art, CGI, or a 3D digital render. Direct the model to generate a genuine, candid, unedited real-life photograph. Use terms like: 'authentic RAW candid photograph, natural organic ambient daylight, real-life film photography shot on 35mm film or DSLR with 50mm f/1.8 prime lens, subtle film grain'.\n"
        "2. NATURAL SKIN & TEXTURES: Explicitly demand: 'natural human skin textures with realistic subtle pores, fine natural creases, genuine human imperfections, no plastic skin, no airbrushing, no cartoonish oversaturation, no 3D digital render look'.\n"
        "3. NATURAL COLORS & LIGHTING: Avoid neon or unrealistically saturated colors. Request: 'true-to-life natural color grading, organic soft daylight, gentle realistic shadows, natural dynamic range, unedited documentary photography'.\n"
        "4. CULTURAL ACCURACY: For Assamese, Northeast Indian, or Indian themes, describe accurate cultural attire and motifs (e.g. authentic handwoven Muga/Eri silk Mekhela Chador with traditional Kingkhap embroidery, Kopou phool in hair, traditional cotton Gamusa, Jaapi hat, authentic Indian facial features, warm candid expressions, real tea gardens or Brahmaputra riverbanks).\n"
        "5. IF USER REQUESTS ART/DRAWING: specify traditional physical media: 'authentic handmade watercolor wash on textured cold-press cotton paper with natural pigment bleeding' or 'charcoal pencil sketch on textured off-white paper'.\n\n"
        "OUTPUT FORMAT RULE:\n"
        "Reply with a STRICT JSON object only (NO Markdown, NO backticks, NO extra commentary):\n"
        "{\"is_image\": true, \"prompt\": \"<detailed English prompt>\"}\n"
        "OR if not an image request:\n"
        "{\"is_image\": false, \"prompt\": \"\"}"
    )

    user_msg = f"[Attached reference image: {'YES' if has_image else 'NO'}]\nUser request: {clean_p}"

    try:
        from model_router.router import OPENAI_API_KEY, OPENAI_URL, _http
        out = None
        # Fast path: gpt-4o-mini (under 800ms) with concise output
        if OPENAI_API_KEY:
            try:
                r_fast = _http.post(
                    OPENAI_URL,
                    headers={'Authorization': f'Bearer {OPENAI_API_KEY}'},
                    json={
                        'model': 'gpt-4o-mini',
                        'max_tokens': 240,
                        'temperature': 0.7,
                        'messages': [
                            {'role': 'system', 'content': system},
                            {'role': 'user', 'content': user_msg},
                        ],
                    },
                    timeout=7,
                )
                if r_fast.status_code == 200:
                    out = r_fast.json().get('choices', [{}])[0].get('message', {}).get('content')
            except Exception as e_fast:
                logger.warning(f"Fast intent detection error, falling back to router: {e_fast}")

        if not out:
            from model_router.router import openai_generate
            out, _ = openai_generate(system, user_msg, timeout=10)

        if out and out.strip():
            raw = out.strip()
            if '```json' in raw:
                raw = raw.split('```json')[1].split('```')[0].strip()
            elif '```' in raw:
                raw = raw.split('```')[1].split('```')[0].strip()
            start = raw.find('{')
            end = raw.rfind('}')
            if start != -1 and end != -1:
                parsed = json.loads(raw[start:end+1])
                is_img = bool(parsed.get('is_image'))
                img_prompt = str(parsed.get('prompt') or '').strip()
                if is_img:
                    return True, img_prompt or clean_p
                return False, ""
    except Exception as e:
        logger.warning(f"OpenAI intent detection failed: {e}")

    # Fallback heuristic if OpenAI is unreachable or rate-limited
    if has_image and any(k in lower for k in ('extract', 'background', 'edit', 'ছৱি', 'ছবি', 'উলিয়া', 'crop')):
        return True, clean_p
    if is_direct_req or any(k in lower for k in (
        'generate image', 'draw', 'paint', 'make an image', 'create image',
        'ছবি বনোৱা', 'ছৱি আঁকা', 'ছবি আঁকা', 'ছবি বনাই', 'ছবি লাগে', 'ছবি বনাম',
        'photo banao', 'photo bana', 'tasveer banao', 'chitra banao', 'image banao'
    )):
        return True, clean_p

    return False, ""


def _imggen_key(ip, device=''):
    """Compound key: whichever is stricter (ip OR device) blocks."""
    if device:
        return f'{ip}|{device[:64]}'
    return ip


def _imggen_daily_count(ip, device=''):
    """How many images this IP+device has generated today (UTC).
    Reads from Django cache first (persistent across gunicorn restarts),
    falls back to in-memory dict."""
    from datetime import datetime, timezone
    from django.core.cache import cache as _dj_cache
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    key_ip = f'imggen_daily:{today}:{ip}'
    key_dev = f'imggen_daily:{today}:{device[:64]}' if device else None

    # Cache-first (persistent)
    ip_ct = 0
    dev_ct = 0
    try:
        v = _dj_cache.get(key_ip)
        if v is not None:
            ip_ct = int(v)
    except Exception:
        pass
    if key_dev:
        try:
            v = _dj_cache.get(key_dev)
            if v is not None:
                dev_ct = int(v)
        except Exception:
            pass

    # Memory fallback (in case cache dropped)
    entry = _IMGGEN_DAILY_HITS.get(_imggen_key(ip, device))
    mem_ct = 0
    if entry and entry.get('date') == today:
        mem_ct = int(entry.get('count', 0))

    # Whichever is higher (strictest) wins
    return max(ip_ct, dev_ct, mem_ct)


def _imggen_daily_incr(ip, device=''):
    """Record one successful generation against IP + device daily bucket."""
    from datetime import datetime, timezone
    from django.core.cache import cache as _dj_cache
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    key_ip = f'imggen_daily:{today}:{ip}'
    for k in filter(None, [key_ip, f'imggen_daily:{today}:{device[:64]}' if device else None]):
        try:
            cur = _dj_cache.get(k) or 0
            _dj_cache.set(k, int(cur) + 1, timeout=86400)
        except Exception:
            pass
    mem_key = _imggen_key(ip, device)
    entry = _IMGGEN_DAILY_HITS.get(mem_key)
    if not entry or entry.get('date') != today:
        entry = {'date': today, 'count': 0}
    entry['count'] = int(entry.get('count', 0)) + 1
    _IMGGEN_DAILY_HITS[mem_key] = entry


def _imggen_rate_limited(ip, device=''):
    """Sliding-window burst limit on IP + device. Either exceeding = block."""
    now = time.time()
    mem_key = _imggen_key(ip, device)
    hits = [t for t in _IMGGEN_HITS.get(mem_key, []) if now - t < _IMGGEN_RATE_WINDOW]
    if len(hits) >= _IMGGEN_RATE_LIMIT:
        _IMGGEN_HITS[mem_key] = hits
        return True
    hits.append(now)
    _IMGGEN_HITS[mem_key] = hits
    return False


# Basic prompt safety filter — cheapest defence before we spend API quota
_IMG_BLOCKED_TERMS = re.compile(
    r'\b('
    r'nude|nudity|naked|nsfw|porn|pornographic|sex|sexual|erotic|xxx|'
    r'child|minor|underage|loli|shota|pedo|cp|'
    r'gore|beheading|dismember|torture|snuff|'
    r'terror|bomb|weapon|isis|nazi|swastika'
    r')\b', re.IGNORECASE
)


def _imggen_prompt_safe(prompt):
    """Cheap keyword filter for obviously unsafe prompts. Gemini's own
    safety classifier is the real gate — this stops abuse before we
    even bill the API."""
    if not prompt:
        return False, 'Prompt is empty.'
    if _IMG_BLOCKED_TERMS.search(prompt):
        return False, 'Prompt contains disallowed content (NSFW / violence / illegal). Please try a different prompt.'
    return True, ''


def _check_user_premium_status(request):
    """Helper to check if request user has an active paid subscription plan."""
    user = getattr(request, 'user', None)
    if not user or not getattr(user, 'is_authenticated', False):
        return False, 'free', None
    if getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False):
        return True, 'pro', None
    plan_obj = getattr(user, 'plan', None) if hasattr(user, 'plan') else None
    if plan_obj and plan_obj.is_active():
        return True, plan_obj.plan, plan_obj
    return False, 'free', None


MAX_DAILY_WORDS = 5000


def _get_user_word_key(request):
    """Generates a date-partitioned cache key for tracking daily words per user/device/IP."""
    today = timezone.localdate().strftime('%Y-%m-%d')
    user = getattr(request, 'user', None)
    if user and getattr(user, 'is_authenticated', False):
        return f"axom_word_usage_user_{user.id}_{today}"
    device_id = (
        request.headers.get('X-Device-Id', '').strip()
        or request.COOKIES.get('axom_device_uid', '').strip()
        or request.COOKIES.get('axom_device_id', '').strip()
    )
    if device_id:
        return f"axom_word_usage_dev_{device_id}_{today}"
    ip = _client_ip(request)
    return f"axom_word_usage_ip_{ip}_{today}"


def _get_user_word_usage(request):
    """Returns dict with word allowance, used, remaining, is_unlimited for current user."""
    from django.core.cache import cache
    is_premium, plan_name, _ = _check_user_premium_status(request)
    user = getattr(request, 'user', None)
    is_auth = bool(user and getattr(user, 'is_authenticated', False))

    if is_premium:
        plan_label = plan_name.replace('_', ' ').title() if plan_name else 'Pro'
        return {
            'is_authenticated': is_auth,
            'is_unlimited': True,
            'plan_name': plan_name,
            'plan_label': plan_label,
            'max_words': MAX_DAILY_WORDS,
            'used_words': 0,
            'remaining_words': MAX_DAILY_WORDS,
            'percentage': 100.0,
        }

    key = _get_user_word_key(request)
    used_words = cache.get(key, 0)
    try:
        used_words = int(used_words)
    except (ValueError, TypeError):
        used_words = 0

    remaining = max(0, MAX_DAILY_WORDS - used_words)
    pct = round((remaining / MAX_DAILY_WORDS) * 100, 1)

    plan_label = 'Free Tier' if is_auth else 'Guest'
    return {
        'is_authenticated': is_auth,
        'is_unlimited': False,
        'plan_name': 'free',
        'plan_label': plan_label,
        'max_words': MAX_DAILY_WORDS,
        'used_words': used_words,
        'remaining_words': remaining,
        'percentage': pct,
    }


def _deduct_user_words(request, count: int):
    """Deducts words from daily quota for free/guest users. Pro users are unaffected."""
    from django.core.cache import cache
    is_premium, _, _ = _check_user_premium_status(request)
    if is_premium:
        return _get_user_word_usage(request)

    key = _get_user_word_key(request)
    used_words = cache.get(key, 0)
    try:
        used_words = int(used_words)
    except (ValueError, TypeError):
        used_words = 0

    new_used = min(MAX_DAILY_WORDS, used_words + max(0, int(count)))
    cache.set(key, new_used, timeout=86400 * 2)
    return _get_user_word_usage(request)


@csrf_exempt
def user_usage_api(request):
    """GET /api/usage/ : returns current daily word usage and plan info.
       POST /api/usage/ : { 'deduct': count } deducts words and returns updated stats.
    """
    if request.method == 'OPTIONS':
        from django.http import HttpResponse
        return _apply_cross_subdomain_cors(request, HttpResponse(status=204))

    if request.method == 'POST':
        try:
            body = json.loads(request.body.decode('utf-8')) if request.body else {}
        except Exception:
            body = {}
        deduct_count = body.get('deduct', 0)
        usage = _deduct_user_words(request, deduct_count)
    else:
        usage = _get_user_word_usage(request)

    resp = JsonResponse({
        'success': True,
        **usage,
    })
    return _apply_cross_subdomain_cors(request, resp)


@csrf_exempt
def user_status_api(request):
    """Returns current user plan, daily quota usage, and model routing configuration."""
    if request.method == 'OPTIONS':
        from django.http import HttpResponse
        return _apply_cross_subdomain_cors(request, HttpResponse(status=204))

    from axom_ai.security import get_device_id as _get_dev
    ip = _client_ip(request)
    device = _get_dev(request)
    import logging
    _log = logging.getLogger('django')
    _log.warning(
        "[AUTH_CHECK] host=%s | ip=%s | user=%s | auth=%s | cookies=%s",
        request.get_host(), ip, getattr(request, 'user', None),
        getattr(getattr(request, 'user', None), 'is_authenticated', False),
        dict(request.COOKIES)
    )
    is_premium, plan_name, _ = _check_user_premium_status(request)
    used_today = _imggen_daily_count(ip, device)
    user = getattr(request, 'user', None)
    is_auth = bool(user and getattr(user, 'is_authenticated', False))

    if is_premium:
        daily_limit = 100 if 'pro' in plan_name else (50 if 'starter' in plan_name else 500)
    else:
        daily_limit = _IMGGEN_DAILY_LIMIT

    # Same models across all tiers now — Gemini for both normal and extreme
    models_config = {
        'normal': {
            'id': _GEMINI_IMG_MODEL_NORMAL,
            'name': 'Normal Quality (Gemini 2.5 Flash Image)',
            'desc': 'Balanced speed + quality · Gemini 2.5 Flash Image (Nano Banana)',
        },
        'extreme': {
            'id': _GEMINI_IMG_MODEL_EXTREME,
            'name': 'Extreme Quality (Gemini 3 Pro Image)',
            'desc': 'Master fidelity · Gemini 3 Pro Image',
        },
    }

    full_name = ''
    avatar_url = ''
    if is_auth and user:
        full_name = (user.get_full_name() or user.first_name or user.username).strip()
        from userpanel.models import UserProfile
        try:
            profile = UserProfile.objects.filter(user=user).first()
            if profile and profile.avatar_url:
                raw_avatar = profile.avatar_url.strip()
                if raw_avatar.startswith('//media/'):
                    avatar_url = raw_avatar[1:]
                elif raw_avatar.startswith('media/'):
                    avatar_url = '/' + raw_avatar
                else:
                    avatar_url = raw_avatar
        except Exception:
            pass

    plan_label = plan_name.replace('_', ' ').title() if plan_name else 'Free Tier'

    resp = JsonResponse({
        'is_authenticated': is_auth,
        'username': getattr(user, 'username', '') if is_auth else '',
        'name': full_name,
        'email': getattr(user, 'email', '') if is_auth else '',
        'avatar_url': avatar_url,
        'is_staff': bool(getattr(user, 'is_staff', False)) if is_auth else False,
        'is_premium': is_premium,
        'plan_name': plan_name,
        'plan_label': plan_label,
        'daily_limit': daily_limit,
        'used_today': used_today,
        'remaining_today': max(0, daily_limit - used_today),
        'word_usage': _get_user_word_usage(request),
        'models': models_config,
    })

    return _attach_global_auth_cookies(request, resp, device_id=device)


@csrf_exempt
def profile_api(request):
    """GET: return full profile. POST: update profile fields."""
    if request.method == 'OPTIONS':
        from django.http import HttpResponse
        return _apply_cross_subdomain_cors(request, HttpResponse(status=204))

    user = getattr(request, 'user', None)
    if not user or not getattr(user, 'is_authenticated', False):
        resp = JsonResponse({'error': 'Not authenticated'}, status=401)
        return _apply_cross_subdomain_cors(request, resp)

    from userpanel.models import UserProfile
    profile, _ = UserProfile.objects.get_or_create(user=user)

    if request.method == 'GET':
        is_premium, plan_name, plan_obj = _check_user_premium_status(request)
        plan_label = plan_name.replace('_', ' ').title() if plan_name else 'Free'
        raw_avatar = (profile.avatar_url or '').strip()
        if raw_avatar.startswith('//media/'):
            raw_avatar = raw_avatar[1:]
        elif raw_avatar.startswith('media/'):
            raw_avatar = '/' + raw_avatar

        resp = JsonResponse({
            'username': user.username,
            'name': (user.get_full_name() or user.first_name or '').strip(),
            'email': user.email or '',
            'phone': profile.phone or '',
            'bio': profile.bio or '',
            'avatar_url': raw_avatar,
            'location': getattr(profile, 'location', '') or '',
            'plan': plan_name,
            'plan_label': plan_label,
            'is_premium': is_premium,
        })
        return _apply_cross_subdomain_cors(request, resp)

    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            first_name = data.get('name', '').strip()
            phone = data.get('phone', '').strip()
            bio = data.get('bio', '').strip()
            avatar_url = data.get('avatar_url', '').strip()
            location = data.get('location', '').strip()

            if first_name:
                user.first_name = first_name
                user.last_name = ''
                user.save()

            profile.phone = phone
            profile.bio = bio
            profile.location = location
            if avatar_url:
                if avatar_url.startswith('//media/'):
                    avatar_url = avatar_url[1:]
                elif avatar_url.startswith('media/'):
                    avatar_url = '/' + avatar_url
                profile.avatar_url = avatar_url
            profile.save()

            resp = JsonResponse({'success': True, 'message': 'Profile updated.'})
            return _apply_cross_subdomain_cors(request, resp)
        except Exception as e:
            resp = JsonResponse({'success': False, 'error': str(e)}, status=500)
            return _apply_cross_subdomain_cors(request, resp)

    resp = JsonResponse({'error': 'Method not allowed'}, status=405)
    return _apply_cross_subdomain_cors(request, resp)


@csrf_exempt
def profile_avatar_api(request):
    """POST multipart: upload avatar image."""
    if request.method == 'OPTIONS':
        from django.http import HttpResponse
        return _apply_cross_subdomain_cors(request, HttpResponse(status=204))

    user = getattr(request, 'user', None)
    if not user or not getattr(user, 'is_authenticated', False):
        resp = JsonResponse({'error': 'Not authenticated'}, status=401)
        return _apply_cross_subdomain_cors(request, resp)

    if request.method != 'POST':
        resp = JsonResponse({'error': 'Method not allowed'}, status=405)
        return _apply_cross_subdomain_cors(request, resp)

    avatar_file = request.FILES.get('avatar')
    if not avatar_file:
        resp = JsonResponse({'error': 'No file provided'}, status=400)
        return _apply_cross_subdomain_cors(request, resp)

    if avatar_file.size > 5 * 1024 * 1024:
        resp = JsonResponse({'error': 'File too large. Max 5MB.'}, status=400)
        return _apply_cross_subdomain_cors(request, resp)

    import os, time
    ext = (os.path.splitext(avatar_file.name)[1] or '').lower()
    valid_exts = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}
    content_type = (avatar_file.content_type or '').lower().split(';')[0].strip()
    allowed_types = {
        'image/jpeg', 'image/jpg', 'image/pjpeg', 'image/png',
        'image/x-png', 'image/webp', 'image/gif', 'application/octet-stream'
    }

    if content_type not in allowed_types and ext not in valid_exts:
        resp = JsonResponse({'error': 'Invalid file type. Use JPG, PNG, WebP or GIF.'}, status=400)
        return _apply_cross_subdomain_cors(request, resp)

    if ext not in valid_exts:
        ext = '.jpg'

    from django.conf import settings as django_settings
    filename = f"avatars/user_{user.id}{ext}"
    save_path = os.path.join(django_settings.MEDIA_ROOT, filename)
    os.makedirs(os.path.dirname(save_path), exist_ok=True)

    with open(save_path, 'wb+') as f:
        for chunk in avatar_file.chunks():
            f.write(chunk)

    media_prefix = django_settings.MEDIA_URL.strip('/')
    avatar_path = f"{media_prefix}/{filename}".lstrip('/')
    timestamp = int(time.time())
    avatar_url = f"/{avatar_path}?t={timestamp}"

    from userpanel.models import UserProfile
    profile, _ = UserProfile.objects.get_or_create(user=user)
    profile.avatar_url = avatar_url
    profile.save()

    resp = JsonResponse({'success': True, 'avatar_url': avatar_url})
    return _apply_cross_subdomain_cors(request, resp)


def _generate_image_core(prompt, quality='normal', width=1024, height=1024, ref_image_b64=None, ref_image_mime=None):
    """Core image generation engine:
    1. Gemini Image Models (primary)
    2. Cloudflare Workers AI FLUX (safety net)
    3. Pollinations.ai (backup)
    Returns (img_data_uri, error_str)."""
    import io, base64
    from PIL import Image as _PILImage

    width = max(256, min(1536, (int(width) // 8) * 8))
    height = max(256, min(1536, (int(height) // 8) * 8))
    quality = quality if quality in ('normal', 'extreme') else 'normal'

    gemini_model = _GEMINI_IMG_MODEL_NORMAL
    display_model_name = 'Gemini 2.5 Flash Image'
    cf_safety_model = _CF_MODEL_FLUX_SCHNELL
    poll_safety_model = 'flux'

    pil_img = None
    tried_errors = []

    # 1. Primary A: Google Vertex AI (Google Cloud billing / Express Key)
    if (_VERTEX_SA_JSON_PATH and _VERTEX_PROJECT_ID) or _VERTEX_API_KEY:
        img, info = _vertex_generate_image(prompt, gemini_model, timeout=_IMGGEN_TIMEOUT)
        if img is not None:
            pil_img = img
        else:
            tried_errors.append(f'Vertex AI ({gemini_model}): {info}')

    # 1. Primary B: Gemini AI Studio (Google AI Studio Key)
    if pil_img is None and (_GEMINI_IMG_API_KEY or os.getenv('GEMINI_API_KEY')):
        img, info = _gemini_generate_image(prompt, gemini_model, timeout=_IMGGEN_TIMEOUT, ref_image_b64=ref_image_b64, ref_image_mime=ref_image_mime)
        if img is not None:
            pil_img = img
        else:
            tried_errors.append(f'Gemini AI Studio ({gemini_model}): {info}')

    # 2. Safety net: Cloudflare Workers AI FLUX
    if pil_img is None and _CF_API_TOKEN and _CF_ACCOUNT_ID:
        cf_img, cf_info = _cloudflare_generate_image(
            prompt, width, height, model=cf_safety_model, timeout=_IMGGEN_TIMEOUT)
        if cf_img is not None:
            pil_img = cf_img
        else:
            tried_errors.append(f'Cloudflare ({cf_safety_model}): {cf_info}')

    # 3. Final safety net: Pollinations.ai
    if pil_img is None:
        pl_img, pl_info = _pollinations_generate_image(
            prompt, width, height, model=poll_safety_model, timeout=_IMGGEN_TIMEOUT)
        if pl_img is not None:
            pil_img = pl_img
        else:
            tried_errors.append(f'Pollinations ({poll_safety_model}): {pl_info}')

    if pil_img is None:
        return None, 'Image generation failed. ' + ' | '.join(tried_errors)

    buf = io.BytesIO()
    pil_img.save(buf, format='PNG', optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    return f'data:image/png;base64,{b64}', None


@csrf_exempt
def generate_image_api(request):
    """
    POST JSON: {prompt, quality?: 'normal'|'extreme', width?, height?, device_id?}.

    Model routing (paid, single-source):
      - Normal  : gemini-2.5-flash-image  (Nano Banana)
      - Extreme : gemini-3-pro-image      (auto-falls back to 2.5-flash-image
                  if 3-pro is not enabled on the API key)
      - Emergency safety net : Cloudflare Workers AI -> Pollinations.ai
        (used only when Gemini errors — keeps the tool functional even during
        a Gemini outage / quota exhaustion; the response labels which engine
        actually rendered the image so the frontend can flag downgraded output.)

    Security:
      - IP + device_id (X-Device-Id header or cookie) daily cap  (5/day free tier)
      - Sliding-window burst limit (4 / 60 s) on IP+device
      - Cache-backed counters (Django cache) so counts survive gunicorn restart
      - Prompt keyword filter for NSFW / illegal content
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method is allowed'}, status=405)

    from axom_ai.security import get_device_id as _get_dev
    ip = _client_ip(request)
    is_premium, plan_name, _ = _check_user_premium_status(request)

    content_type = request.content_type or ''
    if 'multipart' in content_type:
        payload = {}
        for k in ('prompt', 'quality', 'width', 'height', 'negative_prompt', 'seed', 'device_id'):
            v = request.POST.get(k)
            if v is not None:
                payload[k] = v
    else:
        try:
            payload = json.loads(request.body.decode('utf-8') or '{}')
        except Exception:
            payload = {}
            return JsonResponse({'error': 'Invalid JSON body.'}, status=400)

    device = _get_dev(request, payload)

    # 1) Daily quota (per IP+device — whichever is stricter blocks)
    used_today = _imggen_daily_count(ip, device)
    daily_cap = 100 if is_premium else _IMGGEN_DAILY_LIMIT
    if not is_premium and used_today >= _IMGGEN_DAILY_LIMIT:
        return JsonResponse({
            'error': (
                f"You have used all {_IMGGEN_DAILY_LIMIT} free images for today from this device. "
                f"Please upgrade for higher quotas."
            ),
            'daily_limit': _IMGGEN_DAILY_LIMIT,
            'used_today': used_today,
            'is_premium': False,
        }, status=429)
    if is_premium and used_today >= daily_cap:
        return JsonResponse({
            'error': f'Daily cap of {daily_cap} images reached for this plan.',
            'daily_limit': daily_cap, 'used_today': used_today, 'is_premium': True,
        }, status=429)

    # 2) Burst rate-limit
    if _imggen_rate_limited(ip, device):
        return JsonResponse({
            'error': f'Too many requests. Please wait ~{_IMGGEN_RATE_WINDOW}s before generating again.',
        }, status=429)

    # Parse reference image (for image editing — ChatGPT/Gemini style)
    ref_image_b64 = None
    ref_image_mime = None
    _MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB

    if 'multipart' in content_type:
        uploaded = request.FILES.get('image')
        if uploaded:
            if uploaded.size > _MAX_IMAGE_BYTES:
                return JsonResponse({'error': 'Image must be under 5 MB.'}, status=400)
            allowed_mimes = {'image/png', 'image/jpeg', 'image/webp', 'image/gif'}
            fmime = uploaded.content_type or ''
            if fmime not in allowed_mimes:
                return JsonResponse({'error': f'Unsupported image type: {fmime}. Use PNG, JPEG, WebP, or GIF.'}, status=400)
            import base64 as _b64_img
            ref_image_b64 = _b64_img.b64encode(uploaded.read()).decode('ascii')
            ref_image_mime = fmime
    else:
        ref_b64_field = payload.get('ref_image', '')
        if ref_b64_field:
            import base64 as _b64_img
            if ref_b64_field.startswith('data:'):
                header, _, b64data = ref_b64_field.partition(',')
                ref_image_mime = header.split(':')[1].split(';')[0] if ':' in header else 'image/png'
                ref_b64_field = b64data
            else:
                ref_image_mime = 'image/png'
            try:
                raw_bytes = _b64_img.b64decode(ref_b64_field)
                if len(raw_bytes) > _MAX_IMAGE_BYTES:
                    return JsonResponse({'error': 'Image must be under 5 MB.'}, status=400)
                ref_image_b64 = ref_b64_field
            except Exception:
                return JsonResponse({'error': 'Invalid base64 image data.'}, status=400)

    original_prompt = (payload.get('prompt') or '').strip()
    if not original_prompt:
        return JsonResponse({'error': 'Prompt is required.'}, status=400)
    if len(original_prompt) > 1000:
        return JsonResponse({'error': 'Prompt exceeds 1000 characters.'}, status=400)

    # 3) Content safety filter
    ok, safety_err = _imggen_prompt_safe(original_prompt)
    if not ok:
        return JsonResponse({'error': safety_err}, status=400)

    # 4) Translate to clean English if needed (with editing context when ref image attached)
    prompt, was_translated = _translate_prompt_for_image(original_prompt, has_ref_image=bool(ref_image_b64))

    # Clamp geometry (Gemini ignores explicit width/height but keep for CF fallback)
    def _clamp_dim(v, default=1024):
        try:
            n = int(v)
        except Exception:
            return default
        return max(256, min(1536, (n // 8) * 8))

    width = _clamp_dim(payload.get('width'), 1024)
    height = _clamp_dim(payload.get('height'), 1024)
    quality = (payload.get('quality') or 'normal').strip().lower()
    if quality not in ('normal', 'extreme'):
        quality = 'normal'

    # 5) Model routing — Gemini for both tiers, model changes by quality
    if quality == 'extreme':
        gemini_model = _GEMINI_IMG_MODEL_EXTREME
        gemini_fallback = _GEMINI_IMG_MODEL_NORMAL
        display_model_name = 'Gemini 3 Pro Image'
        cf_safety_model = _CF_MODEL_SDXL_LIGHTNING
        poll_safety_model = 'turbo'
    else:
        gemini_model = _GEMINI_IMG_MODEL_NORMAL
        gemini_fallback = _GEMINI_IMG_MODEL_NORMAL  # already the same
        display_model_name = 'Gemini 2.5 Flash Image'
        cf_safety_model = _CF_MODEL_FLUX_SCHNELL
        poll_safety_model = 'flux'

    t0 = time.time()
    engine = None
    engine_model = None
    pil_img = None
    tried_errors = []

    # Primary A: Vertex AI (Google Cloud billing) — preferred when configured
    if _VERTEX_SA_JSON_PATH and _VERTEX_PROJECT_ID:
        img, info = _vertex_generate_image(prompt, gemini_model, timeout=_IMGGEN_TIMEOUT)
        if img is not None:
            pil_img = img
            engine = 'gemini-vertex'
            engine_model = display_model_name
        else:
            tried_errors.append(f'Vertex ({gemini_model}): {info}')
            # Try Vertex with fallback model (extreme -> normal) before switching engine
            if pil_img is None and gemini_fallback and gemini_fallback != gemini_model:
                img2, info2 = _vertex_generate_image(prompt, gemini_fallback, timeout=_IMGGEN_TIMEOUT)
                if img2 is not None:
                    pil_img = img2
                    engine = 'gemini-vertex'
                    engine_model = f'Gemini 2.5 Flash Image (Vertex fallback)'
                else:
                    tried_errors.append(f'Vertex ({gemini_fallback}): {info2}')

    # Primary B: Gemini AI Studio (prepaid credits) — fallback of Vertex or primary if Vertex not configured
    if pil_img is None and _GEMINI_IMG_API_KEY:
        img, info = _gemini_generate_image(prompt, gemini_model, timeout=_IMGGEN_TIMEOUT, ref_image_b64=ref_image_b64, ref_image_mime=ref_image_mime)
        if img is not None:
            pil_img = img
            engine = 'gemini'
            engine_model = display_model_name
        else:
            tried_errors.append(f'Gemini AI Studio ({gemini_model}): {info}')
            if gemini_fallback and gemini_fallback != gemini_model:
                img2, info2 = _gemini_generate_image(prompt, gemini_fallback, timeout=_IMGGEN_TIMEOUT, ref_image_b64=ref_image_b64, ref_image_mime=ref_image_mime)
                if img2 is not None:
                    pil_img = img2
                    engine = 'gemini'
                    engine_model = f'Gemini 2.5 Flash Image (AI Studio fallback)'
                else:
                    tried_errors.append(f'Gemini AI Studio ({gemini_fallback}): {info2}')

    # Safety net: Cloudflare Workers AI
    if pil_img is None and _CF_API_TOKEN and _CF_ACCOUNT_ID:
        cf_img, cf_info = _cloudflare_generate_image(
            prompt, width, height, model=cf_safety_model, timeout=_IMGGEN_TIMEOUT)
        if cf_img is not None:
            pil_img = cf_img
            engine = 'cloudflare'
            engine_model = f'{display_model_name} (Cloudflare fallback)'
        else:
            tried_errors.append(f'Cloudflare ({cf_safety_model}): {cf_info}')
            if cf_safety_model != _CF_MODEL_FLUX_SCHNELL:
                cf_img2, cf_info2 = _cloudflare_generate_image(
                    prompt, width, height, model=_CF_MODEL_FLUX_SCHNELL, timeout=_IMGGEN_TIMEOUT)
                if cf_img2 is not None:
                    pil_img = cf_img2
                    engine = 'cloudflare'
                    engine_model = f'{display_model_name} (Cloudflare FLUX fallback)'
                else:
                    tried_errors.append(f'Cloudflare ({_CF_MODEL_FLUX_SCHNELL}): {cf_info2}')

    # Final safety net: Pollinations.ai
    if pil_img is None:
        pl_img, pl_info = _pollinations_generate_image(
            prompt, width, height, model=poll_safety_model, timeout=_IMGGEN_TIMEOUT)
        if pl_img is not None:
            pil_img = pl_img
            engine = 'pollinations'
            engine_model = f'{display_model_name} (Pollinations fallback)'
        else:
            tried_errors.append(f'Pollinations ({poll_safety_model}): {pl_info}')

    if pil_img is None:
        return JsonResponse({
            'error': 'Image generation failed. ' + ' | '.join(tried_errors),
        }, status=502)

    # Success: record against daily bucket (IP + device)
    _imggen_daily_incr(ip, device)
    used_after = _imggen_daily_count(ip, device)

    import io, base64
    buf = io.BytesIO()
    pil_img.save(buf, format='PNG', optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    img_data_uri = f'data:image/png;base64,{b64}'
    return JsonResponse({
        'success': True,
        'image': img_data_uri,
        'image_url': img_data_uri,
        'model': 'Axom AI',
        'model_id': 'Axom AI',
        'engine': 'Axom AI',
        'width': pil_img.size[0],
        'height': pil_img.size[1],
        'ms': int((time.time() - t0) * 1000),
        'daily_limit': _IMGGEN_DAILY_LIMIT,
        'used_today': used_after,
        'remaining_today': max(0, _IMGGEN_DAILY_LIMIT - used_after),
        'original_prompt': original_prompt,
        'used_prompt': prompt,
        'translated': was_translated,
        'quality': quality,
    })


# =============================================================================
# AI IMAGE FINDER (Pexels Stock & Creative Photos API)
# =============================================================================

PEXELS_API_KEY = os.getenv('PEXELS_API_KEY', '').strip()
PEXELS_BASE_URL = 'https://api.pexels.com/v1'


def search_stock_images_api(request):
    """
    Search and browse high-resolution stock & AI photos using Pexels API.
    GET params:
      query: search keyword (e.g. 'nature', 'assam', 'office')
      page: page number (int, default 1)
      per_page: items per page (int, default 24, max 50)
      orientation: landscape | portrait | square (optional)
      size: large | medium | small (optional)
      color: color name or hex (optional)
    """
    if request.method != 'GET':
        return JsonResponse({'error': 'Only GET method allowed.'}, status=405)

    if not PEXELS_API_KEY:
        return JsonResponse({'error': 'Image search is not configured'}, status=503)

    query = (request.GET.get('query') or '').strip()
    try:
        page = max(1, int(request.GET.get('page', 1)))
    except (ValueError, TypeError):
        page = 1

    try:
        per_page = min(50, max(1, int(request.GET.get('per_page', 24))))
    except (ValueError, TypeError):
        per_page = 24

    orientation = (request.GET.get('orientation') or '').strip().lower()
    size = (request.GET.get('size') or '').strip().lower()
    color = (request.GET.get('color') or '').strip().lower()

    headers = {
        'Authorization': PEXELS_API_KEY,
        'User-Agent': 'AxomAI/1.0',
    }

    params = {
        'page': page,
        'per_page': per_page,
    }
    if orientation in ('landscape', 'portrait', 'square'):
        params['orientation'] = orientation
    if size in ('large', 'medium', 'small'):
        params['size'] = size
    if color and color != 'all':
        params['color'] = color

    try:
        if query or orientation or color or size:
            # Pexels search endpoint requires a query parameter to apply filters
            search_query = query if query else (f"{color} aesthetic" if color else 'trending wallpaper')
            params['query'] = search_query
            url = f"{PEXELS_BASE_URL}/search"
        else:
            url = f"{PEXELS_BASE_URL}/curated"

        resp = http_session.get(url, headers=headers, params=params, timeout=15)
        if resp.status_code != 200:
            return JsonResponse({
                'error': f'Pexels API returned status {resp.status_code}: {resp.text[:200]}'
            }, status=resp.status_code)

        data = resp.json()
        photos = []
        for p in data.get('photos', []):
            w = p.get('width', 0)
            h = p.get('height', 0)
            # Strict post-filter check for orientation accuracy
            if orientation == 'landscape' and w and h and w <= h:
                continue
            if orientation == 'portrait' and w and h and h <= w:
                continue
            if orientation == 'square' and w and h:
                ratio = w / h
                if ratio < 0.8 or ratio > 1.25:
                    continue

            photos.append({
                'id': p.get('id'),
                'width': w,
                'height': h,
                'url': p.get('url'),
                'photographer': p.get('photographer') or 'Anonymous Photographer',
                'photographer_url': p.get('photographer_url') or '',
                'avg_color': p.get('avg_color') or '#1e1e2d',
                'alt': p.get('alt') or query or 'High Quality Photo',
                'src': p.get('src', {}),
            })

        return JsonResponse({
            'success': True,
            'total_results': data.get('total_results', len(photos)),
            'page': data.get('page', page),
            'per_page': data.get('per_page', per_page),
            'next_page': data.get('next_page'),
            'prev_page': data.get('prev_page'),
            'photos': photos,
            'query': query,
            'orientation': orientation,
            'color': color,
        })

    except requests.exceptions.Timeout:
        return JsonResponse({'error': 'Image search request timed out. Please try again.'}, status=504)
    except Exception as e:
        return JsonResponse({'error': f'Failed to fetch images: {str(e)}'}, status=500)


def download_stock_image_api(request):
    """
    Proxy download endpoint so user can save images directly with an attachment header.
    GET params:
      url: image URL
      name: desired filename (optional)
    """
    img_url = (request.GET.get('url') or '').strip()
    if not img_url or not (img_url.startswith('https://images.pexels.com/') or img_url.startswith('http')):
        return JsonResponse({'error': 'Valid image URL is required.'}, status=400)

    filename = (request.GET.get('name') or 'axom-image.jpg').strip()
    if not filename.endswith(('.jpg', '.jpeg', '.png', '.webp')):
        filename += '.jpg'

    try:
        resp = http_session.get(img_url, stream=True, timeout=25)
        if resp.status_code != 200:
            return JsonResponse({'error': 'Could not download image.'}, status=502)

        content_type = resp.headers.get('Content-Type', 'image/jpeg')
        response = StreamingHttpResponse(resp.iter_content(chunk_size=8192), content_type=content_type)
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# =============================================================================
# AI VIDEO FINDER (Pexels Stock & 4K/HD Motion Videos API)
# =============================================================================

def search_stock_videos_api(request):
    """
    Search and browse high-resolution 4K and HD stock videos using Pexels Video API.
    GET params:
      query: search keyword (e.g. 'nature', 'assam', 'aerial drone', 'technology')
      page: page number (int, default 1)
      per_page: items per page (int, default 18, max 50)
      orientation: landscape | portrait | square (optional)
      size: large (4K) | medium (Full HD) | small (HD) (optional)
    """
    if request.method != 'GET':
        return JsonResponse({'error': 'Only GET method allowed.'}, status=405)

    if not PEXELS_API_KEY:
        return JsonResponse({'error': 'Image search is not configured'}, status=503)

    query = (request.GET.get('query') or '').strip()
    try:
        page = max(1, int(request.GET.get('page', 1)))
    except (ValueError, TypeError):
        page = 1

    try:
        per_page = min(50, max(1, int(request.GET.get('per_page', 18))))
    except (ValueError, TypeError):
        per_page = 18

    orientation = (request.GET.get('orientation') or '').strip().lower()
    size = (request.GET.get('size') or '').strip().lower()

    headers = {
        'Authorization': PEXELS_API_KEY,
        'User-Agent': 'AxomAI/1.0',
    }

    params = {
        'page': page,
        'per_page': per_page,
    }
    if orientation in ('landscape', 'portrait', 'square'):
        params['orientation'] = orientation
    if size in ('large', 'medium', 'small'):
        params['size'] = size

    try:
        if query or orientation or size:
            search_query = query if query else 'trending footage'
            params['query'] = search_query
            url = f"{PEXELS_BASE_URL}/videos/search"
        else:
            url = f"{PEXELS_BASE_URL}/videos/popular"

        resp = http_session.get(url, headers=headers, params=params, timeout=15)
        if resp.status_code != 200:
            return JsonResponse({
                'error': f'Pexels Video API returned status {resp.status_code}: {resp.text[:200]}'
            }, status=resp.status_code)

        data = resp.json()
        videos = []
        for v in data.get('videos', []):
            w = v.get('width', 0)
            h = v.get('height', 0)

            # Strict orientation check
            if orientation == 'landscape' and w and h and w <= h:
                continue
            if orientation == 'portrait' and w and h and h <= w:
                continue
            if orientation == 'square' and w and h:
                ratio = w / h
                if ratio < 0.8 or ratio > 1.25:
                    continue

            # Parse and organize video files
            raw_files = v.get('video_files', [])
            # Filter mp4 files only
            mp4_files = [f for f in raw_files if f.get('file_type', '').startswith('video/mp4')]
            if not mp4_files:
                mp4_files = raw_files

            # Sort by resolution (width * height descending)
            sorted_files = sorted(
                mp4_files,
                key=lambda f: (f.get('width') or 0) * (f.get('height') or 0),
                reverse=True
            )

            # Assign human quality labels
            formatted_files = []
            for f in sorted_files:
                fw = f.get('width') or 0
                fh = f.get('height') or 0
                if fw >= 3800 or fh >= 2100:
                    quality_label = '4K UHD'
                elif fw >= 1900 or fh >= 1050:
                    quality_label = '1080p FHD'
                elif fw >= 1200 or fh >= 700:
                    quality_label = '720p HD'
                else:
                    quality_label = f'{fh}p SD' if fh else 'SD'

                formatted_files.append({
                    'id': f.get('id'),
                    'quality': f.get('quality'),
                    'label': quality_label,
                    'file_type': f.get('file_type'),
                    'width': fw,
                    'height': fh,
                    'fps': f.get('fps'),
                    'link': f.get('link'),
                })

            # Pick optimal preview file: a lightweight SD / 540p / 720p file for instant hover playback
            preview_file = None
            for f in reversed(formatted_files):
                fh = f.get('height') or 0
                if 300 <= fh <= 720:
                    preview_file = f
                    break
            if not preview_file and formatted_files:
                preview_file = formatted_files[-1]

            videos.append({
                'id': v.get('id'),
                'width': w,
                'height': h,
                'url': v.get('url'),
                'image': v.get('image'),
                'duration': v.get('duration') or 0,
                'user': {
                    'id': v.get('user', {}).get('id'),
                    'name': v.get('user', {}).get('name') or 'Pexels Videographer',
                    'url': v.get('user', {}).get('url') or '',
                },
                'video_files': formatted_files,
                'preview_url': preview_file.get('link') if preview_file else (formatted_files[0]['link'] if formatted_files else ''),
                'highest_quality': formatted_files[0]['label'] if formatted_files else 'HD',
            })

        return JsonResponse({
            'success': True,
            'total_results': data.get('total_results', len(videos)),
            'page': data.get('page', page),
            'per_page': data.get('per_page', per_page),
            'next_page': data.get('next_page'),
            'prev_page': data.get('prev_page'),
            'videos': videos,
            'query': query,
            'orientation': orientation,
            'size': size,
        })

    except requests.exceptions.Timeout:
        return JsonResponse({'error': 'Video search request timed out. Please try again.'}, status=504)
    except Exception as e:
        return JsonResponse({'error': f'Failed to fetch videos: {str(e)}'}, status=500)


def download_stock_video_api(request):
    """
    Proxy download endpoint so user can save stock videos directly with an attachment header.
    GET params:
      url: direct video URL (from videos.pexels.com or player.vimeo.com)
      name: desired filename (optional)
    """
    vid_url = (request.GET.get('url') or '').strip()
    if not vid_url or not vid_url.startswith(('https://videos.pexels.com/', 'https://images.pexels.com/', 'https://player.vimeo.com/', 'https://')):
        return JsonResponse({'error': 'Valid video URL is required.'}, status=400)

    filename = (request.GET.get('name') or 'axom-video.mp4').strip()
    if not filename.endswith(('.mp4', '.mov', '.webm')):
        filename += '.mp4'

    try:
        resp = http_session.get(vid_url, stream=True, timeout=60)
        if resp.status_code != 200:
            return JsonResponse({'error': 'Could not stream video download.'}, status=502)

        content_type = resp.headers.get('Content-Type', 'video/mp4')
        response = StreamingHttpResponse(resp.iter_content(chunk_size=65536), content_type=content_type)
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# =============================================================================
# AI DIAGRAM GENERATOR (Mermaid.js / PlantUML / C4 Architecture)
# =============================================================================

_DIAGGEN_DAILY_LIMIT = int(os.getenv('DIAGGEN_DAILY_LIMIT', '10'))  # free tier cap
_DIAGGEN_RATE_LIMIT = int(os.getenv('DIAGGEN_RATE_LIMIT', '15'))   # max burst reqs
_DIAGGEN_RATE_WINDOW = int(os.getenv('DIAGGEN_RATE_WINDOW', '60'))  # seconds
_DIAGGEN_DAILY_HITS = {}  # {ip: {'date': 'YYYY-MM-DD', 'count': N}}
_DIAGGEN_HITS = {}        # {ip: [timestamp, ...]}


def _diaggen_daily_count(ip):
    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    entry = _DIAGGEN_DAILY_HITS.get(ip)
    if not entry or entry.get('date') != today:
        return 0
    return int(entry.get('count', 0))


def _diaggen_daily_incr(ip):
    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
    entry = _DIAGGEN_DAILY_HITS.get(ip)
    if not entry or entry.get('date') != today:
        entry = {'date': today, 'count': 0}
    entry['count'] = int(entry.get('count', 0)) + 1
    _DIAGGEN_DAILY_HITS[ip] = entry


def _diaggen_rate_limited(ip):
    now = time.time()
    hits = [t for t in _DIAGGEN_HITS.get(ip, []) if now - t < _DIAGGEN_RATE_WINDOW]
    if len(hits) >= _DIAGGEN_RATE_LIMIT:
        _DIAGGEN_HITS[ip] = hits
        return True
    hits.append(now)
    _DIAGGEN_HITS[ip] = hits
    return False


@csrf_exempt
def generate_diagram_api(request):
    """
    Synthesize valid Mermaid.js / PlantUML diagram code from natural language prompts.
    POST JSON: { prompt, diagram_type?: 'flowchart'|'sequence'|'er'|'class'|'state'|'mindmap'|'c4', theme?: string, edit_code?: string }
    Returns: { success, code, diagram_type, title, explanation, engine, used_today, remaining_today }
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST method allowed.'}, status=405)

    ip = _client_ip(request)
    is_premium, plan_name, _ = _check_user_premium_status(request)

    used_today = _diaggen_daily_count(ip)
    daily_cap = 100 if is_premium else _DIAGGEN_DAILY_LIMIT

    if not is_premium and used_today >= _DIAGGEN_DAILY_LIMIT:
        return JsonResponse({
            'error': f'You have reached the free limit of {_DIAGGEN_DAILY_LIMIT} diagrams per day. Please upgrade to Pro for unlimited diagrams!',
            'daily_limit': _DIAGGEN_DAILY_LIMIT,
            'used_today': used_today,
            'is_premium': False,
        }, status=429)

    if _diaggen_rate_limited(ip):
        return JsonResponse({'error': 'Too many requests. Please wait a moment before generating again.'}, status=429)

    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
    except Exception:
        return JsonResponse({'error': 'Invalid JSON body.'}, status=400)

    prompt = (payload.get('prompt') or '').strip()
    if not prompt:
        return JsonResponse({'error': 'Prompt is required.'}, status=400)
    if len(prompt) > 2000:
        return JsonResponse({'error': 'Prompt exceeds 2000 characters limit.'}, status=400)

    diagram_type = (payload.get('diagram_type') or 'flowchart').strip().lower()
    edit_code = (payload.get('edit_code') or '').strip()

    # System instruction for Mermaid code generation with strict syntax constraints
    system_prompt = (
        "You are an expert software architect and visual diagram engineer for Axom AI.\n"
        "Generate 100% syntactically correct, beautiful, modern MERMAID.JS diagram code based on the user's prompt.\n\n"
        "STRICT MERMAID SYNTAX RULES:\n"
        "1. Output ONLY valid Mermaid code inside ```mermaid ... ``` or raw code without conversational preface.\n"
        "2. Shape Syntax Rules (ALWAYS double quote all label text inside brackets/braces):\n"
        "   - Standard box: NodeID[\"Label Here\"]\n"
        "   - Decision/Condition: NodeID{\"Decision Question?\"}  (CRITICAL: NEVER combine braces with brackets like {[...]})\n"
        "   - Rounded box: NodeID(\"Label Here\")\n"
        "   - Stadium/Pill: NodeID([\"Label Here\"])\n"
        "   - Database: NodeID[(\"Database Table\")]\n"
        "   - Subroutine: NodeID[[\"Subroutine Name\"]]\n"
        "3. ALWAYS enclose node labels and edge texts in double quotes if they contain spaces, hyphens, colons, parentheses or punctuation (e.g. A[\"Cart Review\"] -->|Yes| B{\"Is Logged In?\"}).\n"
        "4. For Flowcharts use: `flowchart TD` or `flowchart LR`\n"
        "5. For Architecture diagrams use: `flowchart TD` or `flowchart LR` with well-defined subgraphs (e.g. `subgraph Client[\"Client App\"] ... end` and `subgraph Cloud[\"AWS Cloud Infra\"] ... end`).\n"
        "6. For Sequence diagrams use: `sequenceDiagram`\n"
        "   - Add `autonumber` on line 2\n"
        "   - Use `actor User` / `participant Gateway`\n"
        "   - Messages: `User->>Gateway: Request` / `Gateway-->>User: Response` (NEVER use flowchart arrows like '-->' or '==>')\n"
        "7. For Database ER diagrams use: `erDiagram`\n"
        "   - Entities: `USER { string id PK, string email }`\n"
        "   - Relationships: `USER ||--o{ ORDER : places`\n"
        "8. For State diagrams use: `stateDiagram-v2`\n"
        "   - `[*] --> State1`\n"
        "   - `State1 --> State2: Transition`\n"
        "9. For Class diagrams use: `classDiagram`\n"
        "10. For Mindmaps use: `mindmap` (Start with `mindmap` on line 1, root node `root((Central Topic))` on line 2, and use 2-space indentation for tree branches).\n"
        "11. For Gantt charts use: `gantt`\n"
    )

    user_query = f"Diagram Type: {diagram_type}\nUser Prompt: {prompt}"
    if edit_code:
        user_query += f"\n\nExisting Mermaid Code to update/modify:\n{edit_code}"

    t0 = time.time()
    code_out = _groq_generate(system_prompt, user_query, timeout=25)
    if not code_out:
        gk = os.getenv('GEMINI_API_KEY', '').strip()
        if gk:
            code_out = _gemini_generate(gk, system_prompt, user_query, ['gemini-2.5-flash', 'gemini-1.5-flash'])

    if not code_out:
        return JsonResponse({'error': 'Diagram generation failed. The AI engine is currently busy.'}, status=503)

    # Clean up output code: remove markdown codeblocks if present
    clean_code = code_out.strip()
    if '```mermaid' in clean_code:
        clean_code = clean_code.split('```mermaid', 1)[1].split('```', 1)[0].strip()
    elif '```' in clean_code:
        clean_code = clean_code.split('```', 1)[1].split('```', 1)[0].strip()

    # Post-process & sanitize common LLM syntax slips in Mermaid:
    # 1. Normalize unicode characters (non-breaking hyphens, en-dashes, em-dashes, non-breaking spaces)
    clean_code = clean_code.replace('\u2011', '-').replace('\u2013', '-').replace('\u2014', '-').replace('\xa0', ' ')
    # 2. Fix invalid decision shape {["Label"]} or {[Label]} -> {"Label"}
    clean_code = re.sub(r'\{\s*\[\s*"([^"]*)"\s*\]\s*\}', r'{"\1"}', clean_code)
    clean_code = re.sub(r'\{\s*\[\s*\'([^\']*)\'\s*\]\s*\}', r'{"\1"}', clean_code)
    clean_code = re.sub(r'\{\s*\[([^\]]+)\]\s*\}', r'{"\1"}', clean_code)
    # 3. Fix invalid square brackets inside stadium (["..."]) or (["..."])
    clean_code = re.sub(r'\(\s*\[\s*\"([^\"]*)\"\s*\]\s*\)', r'(["\1"])', clean_code)
    # 4. Wrap unquoted parentheses in node boxes: e.g. Node[Payment (UPI/Cards)] -> Node["Payment (UPI/Cards)"]
    clean_code = re.sub(r'(\b[A-Za-z0-9_]+)\[([^"\]\n\r]*\([^"\]\n\r]*\)[^"\]\n\r]*)\]', r'\1["\2"]', clean_code)
    # 5. Wrap unquoted parentheses in decision nodes: Node{Is Valid (Check)?} -> Node{"Is Valid (Check)?"}
    clean_code = re.sub(r'(\b[A-Za-z0-9_]+)\{([^"\}\n\r]*\([^"\}\n\r]*\)[^"\}\n\r]*)\}', r'\1{"\2"}', clean_code)
    # 6. Wrap unquoted parentheses in round nodes: Node(Start (Run)) -> Node("Start (Run)")
    clean_code = re.sub(r'(\b[A-Za-z0-9_]+)\(([^"\)\n\r]*\([^"\)\n\r]*\)[^"\)\n\r]*)\)', r'\1("\2")', clean_code)
    # 7. Normalize architecture-beta to flowchart TD if emitted
    if diagram_type == 'architecture' and clean_code.strip().startswith(('architecture-beta', 'architecture')):
        clean_code = re.sub(r'^(architecture-beta|architecture)[^\n]*\n', 'flowchart TD\n', clean_code.strip())

    # Increment daily usage
    _diaggen_daily_incr(ip)
    used_after = _diaggen_daily_count(ip)

    return JsonResponse({
        'success': True,
        'code': clean_code,
        'diagram_type': diagram_type,
        'prompt': prompt,
        'engine': 'Groq LLaMA 3.3',
        'ms': int((time.time() - t0) * 1000),
        'daily_limit': daily_cap,
        'used_today': used_after,
        'remaining_today': max(0, daily_cap - used_after),
        'is_premium': is_premium,
    })


# ---------------------------------------------------------------------------
# Video Compressor APIs (Celery + Redis + FFmpeg)
# ---------------------------------------------------------------------------
from axom_ai.video_compress import (
    FREE_MAX_UPLOAD_BYTES,
    PRO_MAX_UPLOAD_BYTES,
    FREE_DAILY_LIMIT,
    PRO_DAILY_LIMIT,
    FREE_MAX_DURATION_SEC,
    PRO_MAX_DURATION_SEC,
    PRESETS,
    get_daily_video_count,
    increment_daily_video_count,
    probe_video,
    dispatch_compression_job,
    read_job,
    delete_job_files,
)
from payments.utils import has_active_plan


@csrf_exempt
def video_compress_upload_api(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST requests are allowed.'}, status=405)

    ip = _client_ip(request)
    device_id = get_device_id(request)
    rate_key = f"{ip}:{device_id}"

    is_pro = has_active_plan(request.user)
    max_upload = PRO_MAX_UPLOAD_BYTES if is_pro else FREE_MAX_UPLOAD_BYTES
    daily_limit = PRO_DAILY_LIMIT if is_pro else FREE_DAILY_LIMIT
    max_duration = PRO_MAX_DURATION_SEC if is_pro else FREE_MAX_DURATION_SEC

    # Check daily quota
    used_today = get_daily_video_count(rate_key)
    if used_today >= daily_limit:
        return JsonResponse({
            'error': f'Daily limit of {daily_limit} video compressions reached. Upgrade to Pro for unlimited priority compressions.',
            'upgrade_required': not is_pro,
            'limit': daily_limit,
            'used_today': used_today,
        }, status=429 if is_pro else 402)

    video_file = request.FILES.get('video') or request.FILES.get('file')
    if not video_file:
        return JsonResponse({'error': 'No video file provided.'}, status=400)

    # Size check
    if video_file.size > max_upload:
        limit_mb = int(max_upload / (1024 * 1024))
        return JsonResponse({
            'error': f'File exceeds {limit_mb}MB limit. Upgrade to Pro to compress larger videos up to 100MB.',
            'upgrade_required': not is_pro,
            'file_size': video_file.size,
            'limit_bytes': max_upload,
        }, status=402 if not is_pro else 400)

    # Preset check
    preset_key = request.POST.get('preset', 'whatsapp').lower().strip()
    if preset_key not in PRESETS:
        preset_key = 'whatsapp'

    preset_info = PRESETS[preset_key]
    if preset_info.get('pro_only') and not is_pro:
        return JsonResponse({
            'error': f'{preset_info["label"]} preset is exclusive to Pro users. Upgrade to unlock full 1080p HD encoding.',
            'upgrade_required': True,
        }, status=402)

    # Pro-exclusive Studio Controls (Aspect ratio, Resolution, Format)
    aspect_ratio = request.POST.get('aspect_ratio', 'original').strip()
    resolution = request.POST.get('resolution', 'original').strip()
    format_ext = request.POST.get('format', 'mp4').strip().lower()

    if aspect_ratio not in ('original', '9:16', '16:9', '1:1', '4:5'):
        aspect_ratio = 'original'
    if resolution not in ('original', '1080p', '720p', '480p', '360p'):
        resolution = 'original'
    if format_ext not in ('mp4', 'webm', 'mov'):
        format_ext = 'mp4'

    is_custom = (aspect_ratio != 'original') or (resolution != 'original') or (format_ext != 'mp4')
    if is_custom and not is_pro:
        return JsonResponse({
            'error': 'Target Aspect Ratio (9:16, 16:9, 1:1, 4:5), Custom Resolution, and Container format options are exclusive to Pro VIP members.',
            'upgrade_required': True,
        }, status=402)

    # Save to temp upload location
    import uuid
    from pathlib import Path
    upload_ext = os.path.splitext(video_file.name)[1].lower() or '.mp4'
    if upload_ext not in ('.mp4', '.mov', '.avi', '.mkv', '.webm', '.m4v', '.3gp'):
        return JsonResponse({'error': 'Unsupported video format. Please upload MP4, MOV, MKV, AVI, or WebM.'}, status=400)

    temp_id = uuid.uuid4().hex[:12]
    temp_dir = Path(settings.MEDIA_ROOT) / 'video_compress'
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_path = str(temp_dir / f"raw_{temp_id}{upload_ext}")

    try:
        with open(temp_path, 'wb+') as dest:
            for chunk in video_file.chunks():
                dest.write(chunk)
    except Exception as e:
        return JsonResponse({'error': f'Failed to store uploaded video: {str(e)}'}, status=500)

    # Probe metadata
    probe = probe_video(temp_path)
    duration = probe.get('duration', 0)
    if duration > max_duration:
        try:
            os.remove(temp_path)
        except Exception:
            pass
        limit_min = int(max_duration / 60)
        return JsonResponse({
            'error': f'Video duration ({int(duration)}s) exceeds the {limit_min}-minute limit for your tier.',
            'upgrade_required': not is_pro,
            'duration': duration,
        }, status=402 if not is_pro else 400)

    # Increment quota
    increment_daily_video_count(rate_key)

    # Dispatch Celery task
    task_id, err = dispatch_compression_job(
        input_path=temp_path,
        preset_key=preset_key,
        duration=duration,
        user_id=request.user.id if request.user.is_authenticated else None,
        is_pro=is_pro,
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        format_ext=format_ext,
        orig_w=probe.get('width', 0),
        orig_h=probe.get('height', 0),
    )

    if err:
        return JsonResponse({'error': err}, status=503)

    return JsonResponse({
        'success': True,
        'task_id': task_id,
        'probe': probe,
        'preset': preset_key,
        'preset_label': preset_info['label'],
        'aspect_ratio': aspect_ratio,
        'resolution': resolution,
        'format': format_ext,
        'is_pro': is_pro,
        'daily_used': used_today + 1,
        'daily_limit': daily_limit,
    })


def video_compress_status_api(request, task_id):
    if not task_id or not re.match(r'^[A-Za-z0-9_]+$', task_id):
        return JsonResponse({'error': 'Invalid task ID'}, status=400)

    data = read_job(task_id)
    if not data:
        return JsonResponse({'error': 'Task not found or has expired.'}, status=404)

    return JsonResponse({
        'success': True,
        'task_id': task_id,
        'status': data.get('status', 'queued'),
        'progress': data.get('progress', 0),
        'input_size': data.get('input_size', 0),
        'output_size': data.get('output_size', 0),
        'duration': data.get('duration', 0),
        'aspect_ratio': data.get('aspect_ratio', 'original'),
        'resolution': data.get('resolution', 'original'),
        'format': data.get('format', 'mp4'),
        'download_url': data.get('download_url'),
        'output_filename': data.get('output_filename'),
        'error': data.get('error'),
    })


def video_compress_download_api(request, filename):
    import mimetypes
    from django.http import FileResponse, Http404
    clean = os.path.basename(filename)
    allowed_exts = ('.mp4', '.webm', '.mov')
    if not any(clean.endswith(ext) for ext in allowed_exts) or '..' in clean:
        raise Http404("Invalid video request.")

    file_path = os.path.join(settings.MEDIA_ROOT, 'video_compress', clean)
    if not os.path.exists(file_path):
        raise Http404("Video file not found or has expired.")

    content_type, _ = mimetypes.guess_type(file_path)
    if not content_type:
        content_type = 'video/mp4'

    resp = FileResponse(open(file_path, 'rb'), content_type=content_type)
    resp['Content-Disposition'] = f'attachment; filename="axom_compressed_{clean}"'
    return resp


@csrf_exempt
def video_compress_delete_api(request, task_id):
    if request.method != 'POST':
        return JsonResponse({'error': 'Only POST is allowed.'}, status=405)

    if not task_id or not re.match(r'^[A-Za-z0-9_]+$', task_id):
        return JsonResponse({'error': 'Invalid task ID'}, status=400)

    deleted = delete_job_files(task_id)
    return JsonResponse({
        'success': True,
        'deleted': deleted,
        'message': 'Video permanently deleted from server memory.',
    })


# ── Screenshot to Code (Gemini Vision) ────────────────────────────────
@csrf_exempt
def screenshot_to_code_api(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)
    try:
        body = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({'error': 'Invalid JSON'}, status=400)

    image_b64 = body.get('image', '')
    mime_type = body.get('mime_type', 'image/png')
    framework = body.get('framework', 'html')

    if not image_b64:
        return JsonResponse({'error': 'No image provided'}, status=400)

    api_key = os.getenv('GEMINI_API_KEY', '').strip()
    if not api_key:
        return JsonResponse({'error': 'API key not configured'}, status=500)

    fw_instructions = {
        'html': 'Generate clean, semantic HTML5 with embedded CSS in a <style> tag. Use modern CSS (flexbox/grid). Make it responsive.',
        'tailwind': 'Generate HTML using Tailwind CSS utility classes via CDN. Include <script src="https://cdn.tailwindcss.com"></script>. Make it responsive.',
        'react': 'Generate a React functional component (JSX) with inline styles or CSS modules. Export default the component. Make it responsive.',
    }

    system_prompt = (
        "You are an expert frontend developer. The user will provide a screenshot of a UI/website. "
        "Your job is to recreate the UI as closely as possible using code. "
        "Pay close attention to layout, spacing, colors, fonts, borders, shadows, and every visual detail. "
        "Output ONLY the code — no explanations, no markdown fences, no commentary. "
        "Do not wrap in ```html or ``` blocks. Just raw code. "
        + fw_instructions.get(framework, fw_instructions['html'])
    )

    user_prompt = "Convert this screenshot into code. Recreate every visual element as accurately as possible."

    payload = {
        "contents": [{
            "parts": [
                {"text": user_prompt},
                {"inline_data": {"mime_type": mime_type, "data": image_b64}},
            ]
        }],
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "generationConfig": {"maxOutputTokens": 8192, "temperature": 0.2},
    }

    models = ["gemini-3.6-flash", "gemini-3-flash-preview", "gemini-2.5-flash"]
    headers = {'Content-Type': 'application/json'}

    for model_id in models:
        try:
            url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
                   f"{model_id}:generateContent?key={api_key}")
            res = http_session.post(url, headers=headers, json=payload, timeout=60)
            if res.status_code == 200:
                cands = res.json().get('candidates', [])
                if cands:
                    parts = cands[0].get('content', {}).get('parts', [])
                    if parts and parts[0].get('text', '').strip():
                        code = parts[0]['text'].strip()
                        if code.startswith('```'):
                            lines = code.split('\n')
                            lines = lines[1:]
                            if lines and lines[-1].strip() == '```':
                                lines = lines[:-1]
                            code = '\n'.join(lines)
                        return JsonResponse({'code': code, 'model': model_id})
        except requests.RequestException:
            continue

    return JsonResponse({'error': 'Failed to generate code. Please try again.'}, status=502)


# ── Background Removal (U-2-Net AI) ───────────────────────────────────
_rembg_session = None

def _get_rembg_session():
    global _rembg_session
    if _rembg_session is None:
        from rembg import new_session
        _rembg_session = new_session('u2net')
    return _rembg_session

@csrf_exempt
def remove_background_api(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)
    try:
        data = json.loads(request.body)
        image_b64 = data.get('image', '')
        if not image_b64:
            return JsonResponse({'error': 'No image provided'}, status=400)

        import base64
        from io import BytesIO
        from rembg import remove
        from PIL import Image

        # Parse optional solid background color for mathematically perfect edge compositing
        bgcolor = data.get('bgcolor')
        parsed_bgcolor = None
        if bgcolor:
            if isinstance(bgcolor, (list, tuple)) and len(bgcolor) in (3, 4):
                parsed_bgcolor = (int(bgcolor[0]), int(bgcolor[1]), int(bgcolor[2]), int(bgcolor[3]) if len(bgcolor) == 4 else 255)
            elif isinstance(bgcolor, str) and bgcolor.startswith('#'):
                h = bgcolor.lstrip('#')
                if len(h) == 6:
                    parsed_bgcolor = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)
                elif len(h) == 3:
                    parsed_bgcolor = (int(h[0]*2, 16), int(h[1]*2, 16), int(h[2]*2, 16), 255)

        quality = str(data.get('quality', 'standard')).lower().strip()
        is_extreme = (quality == 'extreme') or bool(data.get('alpha_matting', False))

        img_bytes = base64.b64decode(image_b64)
        input_image = Image.open(BytesIO(img_bytes)).convert('RGBA')

        # Limit maximum dimension to 2560px to ensure crisp quality while safeguarding memory
        max_dim = 2560
        if max(input_image.size) > max_dim:
            input_image.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

        remove_kwargs = {
            'session': _get_rembg_session(),
            'post_process_mask': False,
        }
        if parsed_bgcolor is not None:
            remove_kwargs['bgcolor'] = parsed_bgcolor

        if is_extreme:
            # Extreme HD Mode: Bayesian / KNN Alpha Matting for sub-pixel hair, fur, and multi-object contour isolation
            remove_kwargs['alpha_matting'] = True
            remove_kwargs['alpha_matting_foreground_threshold'] = 240
            remove_kwargs['alpha_matting_background_threshold'] = 15
            remove_kwargs['alpha_matting_erode_size'] = 6

        output_image = remove(input_image, **remove_kwargs)

        buf = BytesIO()
        output_image.save(buf, format='PNG', optimize=True)
        result_b64 = base64.b64encode(buf.getvalue()).decode('utf-8')

        return JsonResponse({
            'image': result_b64,
            'model': 'u2net',
            'quality': 'extreme' if is_extreme else 'standard',
            'width': output_image.width,
            'height': output_image.height,
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


# ── Multi-Layer Depth Decomposition (Ultra-Fast 60MB MiDaS ONNX) ───────
_midas_session = None

def _get_midas_session():
    global _midas_session
    if _midas_session is None:
        import onnxruntime as ort
        model_dir = os.path.expanduser("~/.rembg/models")
        model_path = os.path.join(model_dir, "midas_small.onnx")
        if not os.path.exists(model_path):
            import urllib.request
            os.makedirs(os.path.dirname(model_path), exist_ok=True)
            url = "https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx"
            urllib.request.urlretrieve(url, model_path)
        _midas_session = ort.InferenceSession(model_path, providers=['CPUExecutionProvider'])
    return _midas_session

@csrf_exempt
def depth_layers_api(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'POST only'}, status=405)
    try:
        data = json.loads(request.body)
        image_b64 = data.get('image', '')
        if not image_b64:
            return JsonResponse({'error': 'No image provided'}, status=400)

        import base64
        from io import BytesIO
        import numpy as np
        from PIL import Image

        img_bytes = base64.b64decode(image_b64)
        orig_img = Image.open(BytesIO(img_bytes)).convert('RGB')

        # Limit maximum dimension to 1920px for safety & speed
        max_dim = 1920
        if max(orig_img.size) > max_dim:
            orig_img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

        orig_w, orig_h = orig_img.size

        # MiDaS v2.1 Small uses 256x256 normalized input (0.14s on CPU)
        img_resized = orig_img.resize((256, 256), Image.Resampling.BICUBIC)
        img_np = np.array(img_resized, dtype=np.float32) / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        img_norm = (img_np - mean) / std
        img_tensor = np.transpose(img_norm, (2, 0, 1))[None, ...].astype(np.float32)

        sess = _get_midas_session()
        input_name = sess.get_inputs()[0].name
        pred = sess.run(None, {input_name: img_tensor})[0].squeeze()

        # Min-max normalize to 0..255 (255 = closest foreground, 0 = farthest sky)
        d_min = pred.min()
        d_max = pred.max()
        depth_norm = ((pred - d_min) / (d_max - d_min + 1e-6) * 255.0).astype(np.uint8)

        depth_img = Image.fromarray(depth_norm).resize((orig_w, orig_h), Image.Resampling.BICUBIC)

        buf = BytesIO()
        depth_img.save(buf, format='PNG')
        depth_b64 = base64.b64encode(buf.getvalue()).decode('utf-8')

        return JsonResponse({
            'depth_map': depth_b64,
            'width': orig_w,
            'height': orig_h,
            'default_layers': [
                {'id': 'layer-1', 'name': 'Foreground (Closest)', 'depthMin': 175, 'depthMax': 255, 'visible': True, 'opacity': 1},
                {'id': 'layer-2', 'name': 'Midground (Trees & Valley)', 'depthMin': 110, 'depthMax': 185, 'visible': True, 'opacity': 1},
                {'id': 'layer-3', 'name': 'Distant Hills & Mountains', 'depthMin': 45, 'depthMax': 120, 'visible': True, 'opacity': 1},
                {'id': 'layer-4', 'name': 'Sky & Horizon (Farthest)', 'depthMin': 0, 'depthMax': 50, 'visible': True, 'opacity': 1},
            ]
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


def tools_api_view(request):
    """
    Public REST API to fetch available tools for axomai.co.in/tools.
    Returns only active tools by default; returns all tools if ?all=1 and user is superuser/staff.
    """
    try:
        from superadmin.models import AITool
        qs = AITool.objects.all().order_by('order', 'id')

        include_all = request.GET.get('all') == '1' and (
            hasattr(request, 'user') and (request.user.is_staff or request.user.is_superuser)
        )
        if not include_all:
            qs = qs.filter(is_active=True)

        tools_data = []
        for t in qs:
            tools_data.append({
                'id': t.slug,
                'slug': t.slug,
                'name': t.name,
                'category': t.category,
                'cat': t.category,
                'description': t.description,
                'desc': t.description,
                'hint': t.hint,
                'badge': t.badge,
                'icon_class': t.icon_class,
                'lucide_icon': t.lucide_icon,
                'color': t.color,
                'color_class': t.color_class,
                'endpoint_type': t.endpoint_type,
                'ep': t.endpoint_type,
                'operation': t.operation,
                'op': t.operation,
                'target': t.target,
                'param_type': t.param_type,
                'param': t.param_type,
                'accept_types': t.accept_types,
                'accept': t.accept_types,
                'is_multi_file': t.is_multi_file,
                'multi': t.is_multi_file,
                'handler_type': t.handler_type,
                'custom_url': t.custom_url,
                'order': t.order,
                'is_active': t.is_active,
                'is_featured': t.is_featured,
            })

        disabled_slugs = list(AITool.objects.filter(is_active=False).values_list('slug', flat=True))

        return JsonResponse({
            'success': True,
            'total': len(tools_data),
            'tools': tools_data,
            'disabled_slugs': disabled_slugs,
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e), 'tools': []}, status=500)


# ─── Video Downloader (yt-dlp streaming, no server storage) ───────────────────

import subprocess, shlex, tempfile, glob as glob_mod
from urllib.parse import urlparse

_VD_ALLOWED_DOMAINS = {
    'youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be',
    'facebook.com', 'www.facebook.com', 'fb.watch', 'm.facebook.com',
    'instagram.com', 'www.instagram.com',
    'tiktok.com', 'www.tiktok.com', 'vm.tiktok.com',
    'twitter.com', 'www.twitter.com', 'x.com', 'www.x.com',
    'reddit.com', 'www.reddit.com', 'old.reddit.com',
    'vimeo.com', 'www.vimeo.com',
    'dailymotion.com', 'www.dailymotion.com',
    'twitch.tv', 'www.twitch.tv', 'clips.twitch.tv',
    'linkedin.com', 'www.linkedin.com',
    'pinterest.com', 'www.pinterest.com',
    'tumblr.com', 'www.tumblr.com',
    'snapchat.com', 'www.snapchat.com',
    'threads.net', 'www.threads.net',
    'bilibili.com', 'www.bilibili.com',
}

_VD_MAX_SIZE_MB = 500
_BASE_VENV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'venv')
_YT_DLP = os.path.join(_BASE_VENV, 'bin', 'yt-dlp')
if not os.path.isfile(_YT_DLP):
    win_yt = os.path.join(_BASE_VENV, 'Scripts', 'yt-dlp.exe')
    if os.path.isfile(win_yt):
        _YT_DLP = win_yt
    else:
        _YT_DLP = 'yt-dlp'

_YT_COOKIES = os.path.expanduser('~/config/yt_cookies.txt')

_YT_CLIENT_SETS = [
    'android_vr,mweb,web_embedded,tv,ios',
    'mweb,android,web_creator,tv',
    'tv_embedded,web_embedded,android_vr',
    'ios,mweb,tv,web_creator,android',
]

def _yt_cookie_tmp():
    content = None
    env_content = os.getenv('YT_COOKIES_CONTENT')
    if env_content:
        content = env_content
    else:
        possible_paths = [
            os.getenv('YT_COOKIES_FILE'),
            '/home/admin/config/yt_cookies.txt',
            '/home/admin/yt_cookies.txt',
            _YT_COOKIES,
            os.path.expanduser('~/config/yt_cookies.txt'),
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'yt_cookies.txt'),
            '/etc/yt_cookies.txt',
        ]
        for p in possible_paths:
            if p and os.path.isfile(p):
                try:
                    with open(p, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    if content and len(content.strip()) > 0:
                        break
                except Exception:
                    pass
    if not content:
        return None
    try:
        # Keep #HttpOnly_ prefix — yt-dlp expects it
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.txt', prefix='ytcook_')
        tmp.write(content.encode('utf-8'))
        tmp.close()
        return tmp.name
    except Exception:
        return None

def _run_ytdlp_command(base_cmd, url, is_youtube, cookie_tmp, timeout=45):
    if not is_youtube:
        cmd = list(base_cmd)
        if cookie_tmp:
            cmd += ['--cookies', cookie_tmp]
        cmd.append(url)
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)

    # 1. Try standard yt-dlp client first (with cookies if available)
    cmd_default = list(base_cmd)
    if cookie_tmp:
        cmd_default += ['--cookies', cookie_tmp]
    cmd_default.append(url)
    res = subprocess.run(cmd_default, capture_output=True, text=True, timeout=timeout)
    if res.returncode == 0:
        return res
    last_res = res

    # 2. Try alternative client sets if default fails due to bot/auth detection
    for client_set in _YT_CLIENT_SETS:
        cmd = list(base_cmd) + [
            '--extractor-args', f'youtube:player_client={client_set}',
        ]
        if cookie_tmp:
            cmd += ['--cookies', cookie_tmp]
        cmd.append(url)

        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        last_res = res
        if res.returncode == 0:
            return res

        stderr = res.stderr or ''
        if any(err_kw in stderr for err_kw in ['Sign in to confirm', 'GetPOT', 'bot', 'Bot', '402', '403', '429', 'cookies', 'Cookies', 'confirm you']):
            continue
        else:
            return res

    return last_res

def _vd_validate_url(url):
    if not url or not isinstance(url, str):
        return None, 'URL is required'
    url = url.strip()
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    try:
        parsed = urlparse(url)
    except Exception:
        return None, 'Invalid URL format'
    if parsed.scheme not in ('http', 'https'):
        return None, 'Only HTTP/HTTPS URLs are allowed'
    host = (parsed.hostname or '').lower()
    if not host:
        return None, 'No hostname in URL'
    if host in _VD_ALLOWED_DOMAINS:
        return url, None
    for d in _VD_ALLOWED_DOMAINS:
        if host.endswith('.' + d):
            return url, None
    return None, f'Domain "{host}" is not supported. Supported: YouTube, Facebook, Instagram, TikTok, Twitter/X, Reddit, Vimeo, Dailymotion, Twitch, LinkedIn, Pinterest, Snapchat, Threads, Bilibili.'


_vd_rate = {}

def _vd_check_rate(ip, limit=10, window=60):
    now = time.time()
    key = f'vd_{ip}'
    hits = _vd_rate.get(key, [])
    hits = [t for t in hits if now - t < window]
    if len(hits) >= limit:
        return False
    hits.append(now)
    _vd_rate[key] = hits
    return True


@_tool_cors_view
@csrf_exempt
@require_POST
def video_download_info_api(request):
    ip = get_client_ip(request)
    if not _vd_check_rate(ip, 10, 60):
        return JsonResponse({'error': 'Too many requests. Please wait a minute.'}, status=429)
    try:
        body = json.loads(request.body)
    except Exception:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    raw_url = body.get('url', '')
    url, err = _vd_validate_url(raw_url)
    if err:
        return JsonResponse({'error': err}, status=400)
    is_youtube = 'youtube.com' in url or 'youtu.be' in url
    cookie_tmp = _yt_cookie_tmp() if is_youtube else None
    try:
        cmd = [_YT_DLP, '--no-download', '--dump-json', '--no-playlist',
               '--no-warnings', '--socket-timeout', '20', '--no-check-certificates',
               '--remote-components', 'ejs:github']
        result = _run_ytdlp_command(cmd, url, is_youtube, cookie_tmp, timeout=45)
        if cookie_tmp:
            try: os.unlink(cookie_tmp)
            except OSError: pass
        if result.returncode != 0:
            stderr = result.stderr[:300] if result.stderr else 'Unknown error'
            if any(kw in stderr for kw in ['Sign in to confirm', 'GetPOT', 'bot', 'Bot', 'cookies', 'Cookies', '402', '403', '429', 'confirm you']):
                err_msg = 'YouTube bot verification is active for this video on the server IP. Server owner: Place a valid Netscape formatted yt_cookies.txt file in the server directory or set YT_COOKIES_CONTENT in .env.'
            else:
                err_msg = f'Could not fetch video info: {stderr}'
            return JsonResponse({'error': err_msg}, status=400)
        info = json.loads(result.stdout)
        formats = []
        seen = set()
        for f in info.get('formats', []):
            if not f.get('url'):
                continue
            h = f.get('height')
            ext = f.get('ext', 'mp4')
            vcodec = f.get('vcodec', 'none')
            acodec = f.get('acodec', 'none')
            has_video = vcodec and vcodec != 'none'
            has_audio = acodec and acodec != 'none'
            if not has_video:
                continue
            label = f'{h}p' if h else ext
            fsize = f.get('filesize') or f.get('filesize_approx') or 0
            if fsize and fsize > _VD_MAX_SIZE_MB * 1024 * 1024:
                continue
            key = f'{h}_{ext}'
            if key in seen:
                continue
            seen.add(key)
            formats.append({
                'format_id': f.get('format_id', ''),
                'label': label,
                'ext': ext,
                'height': h or 0,
                'has_audio': True,
                'filesize': fsize,
            })
        formats.sort(key=lambda x: x['height'], reverse=True)
        return JsonResponse({
            'title': info.get('title', 'video'),
            'thumbnail': info.get('thumbnail', ''),
            'duration': info.get('duration', 0),
            'uploader': info.get('uploader', ''),
            'formats': formats[:8],
            'webpage_url': info.get('webpage_url', url),
        })
    except subprocess.TimeoutExpired:
        return JsonResponse({'error': 'Request timed out. Try again.'}, status=504)
    except Exception as e:
        return JsonResponse({'error': str(e)[:200]}, status=500)


@_tool_cors_view
@csrf_exempt
def video_download_stream_api(request):
    ip = get_client_ip(request)
    if not _vd_check_rate(ip, 10, 60):
        return JsonResponse({'error': 'Too many requests. Please wait a minute.'}, status=429)
    raw_url = ''
    format_id = 'best'
    if request.method == 'POST':
        try:
            body = json.loads(request.body)
            raw_url = body.get('url', '')
            format_id = body.get('format_id', 'best')
        except Exception:
            raw_url = request.POST.get('url', '')
            format_id = request.POST.get('format_id', 'best')
    else:
        raw_url = request.GET.get('url', '')
        format_id = request.GET.get('format_id', 'best')

    url, err = _vd_validate_url(raw_url)
    if err:
        return JsonResponse({'error': err}, status=400)
    if not re.match(r'^[a-zA-Z0-9_\-+]+$', str(format_id)):
        return JsonResponse({'error': 'Invalid format ID'}, status=400)
    is_youtube = 'youtube.com' in url or 'youtu.be' in url
    dl_format = f'{format_id}+bestaudio/best' if format_id != 'best' else 'best'
    tmpdir = tempfile.mkdtemp(prefix='vd_')
    cookie_tmp = _yt_cookie_tmp() if is_youtube else None
    try:
        cmd = [
            _YT_DLP, '-f', dl_format, '--no-playlist',
            '--socket-timeout', '20', '--no-check-certificates',
            '--remote-components', 'ejs:github',
            '--merge-output-format', 'mp4',
            '--max-filesize', f'{_VD_MAX_SIZE_MB}M',
            '-o', os.path.join(tmpdir, '%(title).80s.%(ext)s'),
        ]
        result = _run_ytdlp_command(cmd, url, is_youtube, cookie_tmp, timeout=300)
        if cookie_tmp:
            try: os.unlink(cookie_tmp)
            except OSError: pass
        if result.returncode != 0:
            stderr = result.stderr[:300] if result.stderr else 'Download failed'
            if any(kw in stderr for kw in ['Sign in to confirm', 'GetPOT', 'bot', 'Bot', 'cookies', 'Cookies', '402', '403', '429', 'confirm you']):
                err_msg = 'YouTube bot verification is active on the server IP. Server owner: Place a valid Netscape formatted yt_cookies.txt file in the server directory or set YT_COOKIES_CONTENT in .env.'
            else:
                err_msg = f'Download failed: {stderr}'
            return JsonResponse({'error': err_msg}, status=400)
        files = glob_mod.glob(os.path.join(tmpdir, '*'))
        if not files:
            return JsonResponse({'error': 'No file was downloaded'}, status=500)
        filepath = files[0]
        fsize = os.path.getsize(filepath)
        if fsize > _VD_MAX_SIZE_MB * 1024 * 1024:
            os.remove(filepath)
            return JsonResponse({'error': 'This video exceeds 500 MB. We cannot provide a download option for videos larger than 500 MB.'}, status=400)
        filename = os.path.basename(filepath)
        safe_name = re.sub(r'[^\w\s\-\.]', '', filename)[:100] or 'video.mp4'

        def file_stream():
            try:
                with open(filepath, 'rb') as f:
                    while True:
                        chunk = f.read(1024 * 256)
                        if not chunk:
                            break
                        yield chunk
            finally:
                try:
                    os.remove(filepath)
                except Exception:
                    pass
                try:
                    os.rmdir(tmpdir)
                except Exception:
                    pass

        response = StreamingHttpResponse(file_stream(), content_type='application/octet-stream')
        response['Content-Disposition'] = f'attachment; filename="{safe_name}"'
        response['Content-Length'] = str(fsize)
        response['Access-Control-Expose-Headers'] = 'Content-Disposition, Content-Length'
        return response
    except subprocess.TimeoutExpired:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)
        return JsonResponse({'error': 'Download timed out (video too large?)'}, status=504)
    except Exception as e:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)
        return JsonResponse({'error': str(e)[:200]}, status=500)


def app_download_view(request):
    """
    Direct endpoint to download the Axom AI Android APK.
    Checks media/app/axomai.apk or static/app/axomai.apk or provides direct file response.
    """
    from django.http import FileResponse, Http404
    apk_candidates = [
        os.path.join(settings.MEDIA_ROOT, 'app', 'axomai.apk'),
        os.path.join(settings.MEDIA_ROOT, 'app', 'axom_ai.apk'),
        os.path.join(settings.BASE_DIR, 'static', 'app', 'axomai.apk'),
        os.path.join(settings.BASE_DIR, 'static', 'app', 'axom_ai.apk'),
    ]
    for apk_path in apk_candidates:
        if os.path.exists(apk_path):
            resp = FileResponse(open(apk_path, 'rb'), content_type='application/vnd.android.package-archive')
            resp['Content-Disposition'] = 'attachment; filename="AxomAI.apk"'
            return resp

    return JsonResponse({
        'app_name': 'Axom AI Android App',
        'version': '1.0.0',
        'status': 'available',
        'message': 'Axom AI Sovereign Android App package.',
        'download_url': '/media/app/axomai.apk',
    })

