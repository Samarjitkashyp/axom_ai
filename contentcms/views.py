import os
import re
import uuid
import json




DEFAULT_BREAKTHROUGH_CARDS = [{"number": "01", "badge": "Linguistic Foundation", "title": "Native Assamese Tokenizer", "metrics": "68,096 Vocabulary Tokens • 6.19M Cultural Records", "description": "Engineered 68,096 native Assamese tokens across 6.19M cultural records, eliminating token fragmentation and Bengali character substitution seen in generic global models.", "footer_label": "Research Paper:", "link_text": "Progya Tokenizer Architecture", "link_url": "https://axomai.co.in/research/axomai-brain-progya/", "theme": "fuchsia"}, {"number": "02", "badge": "Generative Voice AI", "title": "24kHz Flow-Matching Voice Synthesis", "metrics": "Studio-Grade 24,000 Hz Audio • Zero Audio Hallucination", "description": "Axom AI Puhor (পোহৰ) delivers studio-grade 24,000 Hz Flow-Matching Diffusion Transformer (DiT) voice synthesis with zero audio hallucination and native Assamese emotional cadence.", "footer_label": "Research Paper:", "link_text": "Puhor Flow-Matching Paper", "link_url": "https://axomai.co.in/research/axomai-voice-puhor/", "theme": "purple"}, {"number": "03", "badge": "Vernacular Speech Recognition", "title": "High-Noise Vernacular Speech Recognition", "metrics": "0.261x Real-Time Factor • Low-Cost CPU Compute", "description": "Axom AI Xuna achieves 0.261x Real-Time Factor (3.8x faster than live speech) on low-cost CPU instances, providing robust transcription across diverse regional accents and high-noise environments.", "footer_label": "Research Paper:", "link_text": "Xuna Conformer Benchmarks", "link_url": "https://axomai.co.in/research/axomai-speech-xuna/", "theme": "sky"}, {"number": "04", "badge": "Neural Translation Bridge", "title": "38.6 BLEU Neural Translation Engine", "metrics": "Grammatical Vibhakti • Classical Orthography Preservation", "description": "Axom AI Xetu achieves 38.6 BLEU on English-Assamese translation benchmarks while strictly preserving grammatical vibhakti, case markers, and classical orthography.", "footer_label": "Research Paper:", "link_text": "Xetu Translation Evaluation", "link_url": "https://axomai.co.in/research/axomai-trans-xetu/", "theme": "emerald"}]

DEFAULT_ADVANTAGE_CARDS = [{"number": "01", "badge": "Linguistic Precision", "title": "Native Assamese Linguistic Sovereignty", "metrics": "99.4% Script Precision • 68,096 Vocabulary Tokens", "description": "Eliminates Bengali script overlap (correcting Bengali ‘র’ contamination into authentic Assamese ‘ৰ’ and ‘ৱ’). Preserves authentic grammatical cases (vibhakti) and classical literary syntax across 6.19 million cultural training tokens.", "footer_label": "Research Model:", "link_text": "Xetu Translation & Progya Tokenizer", "link_url": "https://axomai.co.in/research/axomai-trans-xetu/", "theme": "emerald"}, {"number": "02", "badge": "Vernacular Multimodal", "title": "Proprietary Vernacular Speech & Voice AI", "metrics": "Puhor 24kHz Voice • Xuna Conformer ASR", "description": "First-of-its-kind Flow-Matching Diffusion Transformer voice synthesis delivering studio-grade 24,000 Hz audio with zero hallucination and authentic Assamese emotional cadence, paired with 0.26x Real-Time Factor vernacular speech recognition.", "footer_label": "Research Model:", "link_text": "Puhor Voice & Xuna ASR Models", "link_url": "https://axomai.co.in/research/axomai-voice-puhor/", "theme": "purple"}, {"number": "03", "badge": "Actionable Intelligence", "title": "Verified Public Utility Engines", "metrics": "Zero Hallucination • Deterministic Public Utilities", "description": "Moving beyond open-ended chat prompts to verified public utilities: India's authoritative Axom FuelCheck™ (E5–E100 compatibility across 15+ OEMs with official manual citations) and pedagogical AI Notes Generator with native Microsoft Word (.docx) export for APSC, AHSEC, and SEBA.", "footer_label": "Production Tools:", "link_text": "Explore 20+ Production AI Tools", "link_url": "/tools", "theme": "teal"}, {"number": "04", "badge": "Data Sovereignty & Access", "title": "Sovereign Data Residency & Indian Pricing", "metrics": "DPDP Act 2023 Compliant • ₹0 Free Tier • UPI from ₹199", "description": "Full data residency under Indian jurisdiction with low-latency edge compute. Zero foreign USD credit-card friction — democratizing advanced AI across Assam and Northeast India with genuine ₹0 free tiers and domestic UPI via Razorpay.", "footer_label": "Accessibility:", "link_text": "View Transparent Indian Pricing", "link_url": "/pricing", "theme": "amber"}]

DEFAULT_RESEARCH_MODELS = [{"badge": "2B Foundation LLM", "title": "Axom AI Brain — Progya (প্ৰজ্ঞা)", "subtitle": "2 Billion Parameter Dense Assamese Large Language Model", "description": "Assam’s sovereign 2 Billion parameter dense foundation model. Engineered with 68,096 native Assamese tokens, grounded in 6.19M cultural records, and running on 8 GB CPU inference with strict zero-hallucination guardrails.", "link_text": "Read Model Research", "link_url": "https://axomai.co.in/research/axomai-brain-progya/", "icon": "cpu"}, {"badge": "Full-Duplex Multimodal", "title": "Axom AI Master — XUWOR (সুঁৱৰ)", "subtitle": "Sovereign Conversational Multimodal Intelligence", "description": "The first full-duplex conversational AI ecosystem for Assam, orchestrating low-latency ASR, the 2B cognitive Progya brain, Flow-Matching voice synthesis, and translation under 3.8 GB RAM footprint.", "link_text": "Read Model Research", "link_url": "https://axomai.co.in/research/axomai-multimodal-xuwor/", "icon": "layers"}, {"badge": "Speech & Translation", "title": "Axom AI Xuna (শুনা) & Xetu (সেতু)", "subtitle": "600M Conformer ASR & 200M Translation Engine", "description": "600M parameter hybrid Conformer-CTC speech recognition engine running at 0.261x RTF (3.8x faster than live speech) paired with the 200M Xetu neural bridge achieving 38.6 BLEU with morphological case preservation.", "link_text": "Read Model Research", "link_url": "https://axomai.co.in/research/axomai-speech-xuna/", "icon": "languages"}]

DEFAULT_ENTITY_LINKS = [
    {"title": "Axom AI Speech — Xuna", "url": "https://axomai.co.in/research/axomai-speech-xuna/"},
    {"title": "Axom AI Master — XUWOR (সুঁৱৰ)", "url": "https://axomai.co.in/research/axomai-multimodal-xuwor/"},
    {"title": "Axom AI Brain — Progya (প্ৰজ্ঞা)", "url": "https://axomai.co.in/research/axomai-brain-progya/"},
    {"title": "Axom AI Voice — Puhor (পোহৰ)", "url": "https://axomai.co.in/research/axomai-voice-puhor/"},
    {"title": "Axom AI Bridge — Xetu (সেতু)", "url": "https://axomai.co.in/research/axomai-trans-xetu/"},
]
from datetime import datetime
from html.parser import HTMLParser
from io import BytesIO
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import user_passes_test
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import ensure_csrf_cookie
from PIL import Image, ImageOps, ImageFilter, ImageEnhance

from .models import (
    SiteHeroConfig,
    PartnerLogo,
    AnnouncementBanner,
    InsightArticle,
    LandingFeature,
    LandingUseCase,
    Testimonial,
    LandingFAQ, HomeFAQ,
    FAQPageConfig,
    SiteSEOSetting,
    LandingPricingPlan,
    PricingComparisonCategory,
    PricingComparisonRow,
    HeaderSettings,
    HeaderNavItem,
    HeaderMegaMenuItem,
    FooterSettings,
    FooterColumn,
    FooterColumnLink,
    FooterSocialLink,
    AboutPageConfig,
    WordToPdfToolConfig,
    WordToPdfFAQ,
    ConverterToolConfig,
    ConverterToolFAQ,
    PricingFAQ,
    UseCasesPageConfig,
    UseCaseSector,
    UseCaseFAQ,
    ContactPageConfig,
    ContactChannelItem,
    ContactFAQItem,
    PrivacyPageConfig,
    PrivacySectionModel,
    PrivacyFAQItem,
    TermsPageConfig,
    TermsSectionModel,
    TermsFAQItem,
    CMSLoginAttempt,
)
from .converter_defaults import (
    CONVERTER_TOOLS_METADATA,
    CONVERTER_TOOLS_DEFAULTS,
    ensure_converter_tool_defaults,
)
from .usecases_defaults import (
    DEFAULT_SECTORS,
    DEFAULT_USECASES_FAQS,
    ensure_usecases_defaults,
)
from .contact_defaults import (
    DEFAULT_CONTACT_CHANNELS,
    DEFAULT_CONTACT_FAQS,
    ensure_contact_defaults,
)
from .privacy_defaults import (
    DEFAULT_PRIVACY_SECTIONS,
    DEFAULT_PRIVACY_FAQS,
    ensure_privacy_defaults,
)
from .terms_defaults import (
    DEFAULT_TERMS_SECTIONS,
    DEFAULT_TERMS_FAQS,
    ensure_terms_defaults,
)
from django.db.models import Q, Max
from datetime import timedelta
from .menu_utils import (
    build_menu_tree,
    serialize_nav_item,
    serialize_mega_item,
    flatten_tree_options,
    would_create_cycle,
    apply_menu_reorder,
)


def _is_staff_or_admin(u):
    return u.is_authenticated and (u.is_staff or u.is_superuser)


content_admin_required = user_passes_test(_is_staff_or_admin, login_url='/axomai-content/login/')


def _get_client_ip(request):
    """The visitor's address as nginx saw it (X-Real-IP); one shared, trusted helper: axom_ai.security.get_client_ip."""
    from axom_ai.security import get_client_ip
    return (get_client_ip(request) or '127.0.0.1')[:64]


def _sanitize_input(val, max_len=150):
    """Sanitize input against null bytes, control characters and length overflows."""
    if not val:
        return ''
    cleaned = str(val).replace('\x00', '').strip()
    return cleaned[:max_len]


def _get_active_lockout(ip, username):
    """Check if IP or username is currently locked out."""
    now = timezone.now()
    filters = Q(ip_address=ip)
    if username:
        filters |= Q(username=username)
    
    attempts = CMSLoginAttempt.objects.filter(filters, is_locked=True)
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
            # Lockout expired, automatically reset
            record.is_locked = False
            record.failed_count = 0
            record.locked_until = None
            record.save(update_fields=['is_locked', 'failed_count', 'locked_until', 'updated_at'])
            
    return {'is_locked': False}


def _record_failed_attempt(ip, username, user_agent):
    """Record a failed login attempt and apply 24-hour lockout on 3rd failure."""
    now = timezone.now()
    # Find or create record by IP
    record, _ = CMSLoginAttempt.objects.get_or_create(
        ip_address=ip,
        defaults={'username': username, 'user_agent': user_agent[:500]}
    )
    
    # If previously locked but time passed, reset count
    if record.locked_until and record.locked_until <= now:
        record.failed_count = 0
        record.is_locked = False
        record.locked_until = None

    record.failed_count += 1
    record.username = username or record.username
    record.user_agent = user_agent[:500]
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


def _clear_failed_attempts(ip, username):
    """Clear failed attempts upon successful login."""
    filters = Q(ip_address=ip)
    if username:
        filters |= Q(username=username)
    CMSLoginAttempt.objects.filter(filters).update(
        failed_count=0,
        is_locked=False,
        locked_until=None
    )


def login_view(request):
    if request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser):
        return redirect('contentcms:dashboard')

    client_ip = _get_client_ip(request)
    user_agent = request.META.get('HTTP_USER_AGENT', '')
    error = None
    lockout_info = None
    remaining_attempts = 3

    # Check pre-existing lockout
    active_lock = _get_active_lockout(client_ip, '')
    if active_lock.get('is_locked'):
        lockout_info = active_lock
        h, m = active_lock['hours'], active_lock['mins']
        error = f"Security Lockout Active: Too many failed login attempts. This IP address is locked for 24 hours ({h}h {m}m remaining). For security, unauthorized brute force requests are blocked."
        return render(request, 'contentcms/login.html', {
            'error': error,
            'is_locked': True,
            'lockout_info': lockout_info,
            'remaining_attempts': 0,
            'client_ip': client_ip
        })

    if request.method == 'POST':
        raw_u = request.POST.get('username', '')
        raw_p = request.POST.get('password', '')
        
        u = _sanitize_input(raw_u, max_len=150)
        p = _sanitize_input(raw_p, max_len=256)

        # Check lockout on username specifically
        if u:
            user_lock = _get_active_lockout(client_ip, u)
            if user_lock.get('is_locked'):
                lockout_info = user_lock
                h, m = user_lock['hours'], user_lock['mins']
                error = f"Security Lockout Active: Account '{u}' is locked for 24 hours ({h}h {m}m remaining). Contact administrator at support@axomai.co.in."
                return render(request, 'contentcms/login.html', {
                    'error': error,
                    'is_locked': True,
                    'lockout_info': lockout_info,
                    'remaining_attempts': 0,
                    'client_ip': client_ip,
                    'last_username': u
                })

        user = authenticate(request, username=u, password=p) if (u and p) else None

        if user and (user.is_staff or user.is_superuser):
            _clear_failed_attempts(client_ip, u)
            login(request, user)
            nxt = request.GET.get('next', '/axomai-content/')
            return redirect(nxt)

        # Failed attempt: record and check for 3-strike lockout
        fail_result = _record_failed_attempt(client_ip, u, user_agent)
        if fail_result.get('is_locked'):
            lockout_info = fail_result
            error = "🚨 Extreme Security Lockout: 3 consecutive failed login attempts detected. Your IP address and account have been LOCKED FOR 24 HOURS. All further attempts are automatically dropped."
            remaining_attempts = 0
            return render(request, 'contentcms/login.html', {
                'error': error,
                'is_locked': True,
                'lockout_info': lockout_info,
                'remaining_attempts': 0,
                'client_ip': client_ip,
                'last_username': u
            })
        else:
            rem = fail_result.get('remaining_attempts', 1)
            remaining_attempts = rem
            error = f"Invalid operator credentials. Warning: {rem} attempt{'s' if rem != 1 else ''} remaining before a mandatory 24-HOUR SECURITY LOCKOUT."

    return render(request, 'contentcms/login.html', {
        'error': error,
        'is_locked': False,
        'lockout_info': lockout_info,
        'remaining_attempts': remaining_attempts,
        'client_ip': client_ip
    })


def logout_view(request):
    logout(request)
    return redirect('contentcms:login')


@content_admin_required
def dashboard(request):
    from django.db.models import Count
    hero = SiteHeroConfig.objects.filter(is_active=True).first()
    banner = AnnouncementBanner.objects.first()
    articles_count = InsightArticle.objects.count()
    published_articles = InsightArticle.objects.filter(is_published=True).count()
    draft_articles = max(0, articles_count - published_articles)
    features_count = LandingFeature.objects.filter(is_active=True).count()
    usecases_count = LandingUseCase.objects.filter(is_active=True).count()
    testimonials_count = Testimonial.objects.filter(is_active=True).count()
    faqs_count = LandingFAQ.objects.filter(is_active=True).count()
    recent_articles = InsightArticle.objects.all()[:5]
    seo = SiteSEOSetting.objects.first()

    cat_map = dict(InsightArticle.CATEGORY_CHOICES) if hasattr(InsightArticle, 'CATEGORY_CHOICES') else {}
    cat_qs = InsightArticle.objects.values('category').annotate(total=Count('id')).order_by('-total')
    category_labels = [cat_map.get(r['category'], r['category'] or 'Other') for r in cat_qs]
    category_counts = [r['total'] for r in cat_qs]

    context = {
        'active': 'dashboard',
        'hero': hero,
        'banner': banner,
        'articles_count': articles_count,
        'published_articles': published_articles,
        'draft_articles': draft_articles,
        'features_count': features_count,
        'usecases_count': usecases_count,
        'testimonials_count': testimonials_count,
        'faqs_count': faqs_count,
        'recent_articles': recent_articles,
        'seo': seo,
        'category_labels_json': json.dumps(category_labels),
        'category_counts_json': json.dumps(category_counts),
    }
    return render(request, 'contentcms/dashboard.html', context)


@content_admin_required


def hero_editor(request):
    hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
    banner, _ = AnnouncementBanner.objects.get_or_create(id=1)
    logos = PartnerLogo.objects.all().order_by('order', 'id')
    try:
        entity_links = json.loads(hero.entity_links_json) if hero.entity_links_json else DEFAULT_ENTITY_LINKS
        if not isinstance(entity_links, list):
            entity_links = DEFAULT_ENTITY_LINKS
    except Exception:
        entity_links = DEFAULT_ENTITY_LINKS
    return render(request, 'contentcms/hero_editor.html', {
        'active': 'hero',
        'hero': hero,
        'banner': banner,
        'logos': logos,
        'entity_links_json': json.dumps(entity_links, ensure_ascii=False),
    })


@content_admin_required
@require_POST
def save_hero_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        hero.badge_text = data.get('badge_text', hero.badge_text)
        hero.badge_link = data.get('badge_link', hero.badge_link)
        hero.main_heading_prefix = data.get('main_heading_prefix', hero.main_heading_prefix)
        hero.main_heading_highlight = data.get('main_heading_highlight', hero.main_heading_highlight)
        hero.subheading_assamese = data.get('subheading_assamese', hero.subheading_assamese)
        hero.subheading_english = data.get('subheading_english', hero.subheading_english)
        hero.cta_primary_text = data.get('cta_primary_text', hero.cta_primary_text)
        hero.cta_primary_url = data.get('cta_primary_url', hero.cta_primary_url)
        hero.cta_secondary_text = data.get('cta_secondary_text', hero.cta_secondary_text)
        hero.cta_secondary_url = data.get('cta_secondary_url', hero.cta_secondary_url)
        hero.trust_badge_1 = data.get('trust_badge_1', hero.trust_badge_1)
        hero.trust_badge_2 = data.get('trust_badge_2', hero.trust_badge_2)
        hero.hero_bg_image_url = data.get('hero_bg_image_url', hero.hero_bg_image_url)
        hero.logo_strip_headline = data.get('logo_strip_headline', hero.logo_strip_headline)
        if 'logo_strip_active' in data:
            hero.logo_strip_active = bool(data.get('logo_strip_active'))
        hero.entity_badge_text = data.get('entity_badge_text', hero.entity_badge_text)
        hero.entity_verified_text = data.get('entity_verified_text', hero.entity_verified_text)
        hero.entity_heading = data.get('entity_heading', hero.entity_heading)
        hero.entity_description = data.get('entity_description', hero.entity_description)
        if 'entity_links_heading' in data:
            hero.entity_links_heading = data.get('entity_links_heading', hero.entity_links_heading)
        if 'entity_links' in data and isinstance(data['entity_links'], list):
            cleaned_links = [{'title': str(x.get('title', '')).strip(), 'url': str(x.get('url', '')).strip()} for x in data['entity_links'] if isinstance(x, dict) and str(x.get('title', '')).strip()]
            hero.entity_links_json = json.dumps(cleaned_links, ensure_ascii=False)
        hero.entity_attr1_label = data.get('entity_attr1_label', hero.entity_attr1_label)
        hero.entity_attr1_value = data.get('entity_attr1_value', hero.entity_attr1_value)
        hero.entity_attr2_label = data.get('entity_attr2_label', hero.entity_attr2_label)
        hero.entity_attr2_value = data.get('entity_attr2_value', hero.entity_attr2_value)
        hero.entity_attr3_label = data.get('entity_attr3_label', hero.entity_attr3_label)
        hero.entity_attr3_value = data.get('entity_attr3_value', hero.entity_attr3_value)
        hero.entity_attr4_label = data.get('entity_attr4_label', hero.entity_attr4_label)
        hero.entity_attr4_value = data.get('entity_attr4_value', hero.entity_attr4_value)
        if 'entity_section_active' in data:
            hero.entity_section_active = bool(data.get('entity_section_active'))
        hero.is_active = bool(data.get('is_active', True))
        hero.save()
        return JsonResponse({'success': True, 'message': 'Hero section updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


import os
import uuid
from django.core.files.storage import default_storage

@content_admin_required
@require_POST
def save_logo_api(request):
    try:
        if request.content_type and 'multipart/form-data' in request.content_type:
            logo_id = request.POST.get('id')
            name = request.POST.get('name', '').strip()
            order = int(request.POST.get('order', 0))
            is_active = request.POST.get('is_active') in ('true', 'True', '1', True, 'on')
            remove_logo = request.POST.get('remove_logo') in ('true', 'True', '1', True, 'on')
            uploaded_file = request.FILES.get('logo_file')
        else:
            data = json.loads(request.body.decode('utf-8'))
            logo_id = data.get('id')
            name = data.get('name', '').strip()
            order = int(data.get('order', 0))
            is_active = bool(data.get('is_active', True))
            remove_logo = bool(data.get('remove_logo', False))
            uploaded_file = None

        if not name:
            return JsonResponse({'success': False, 'error': 'Partner / brand name is required.'}, status=400)

        if logo_id:
            logo = get_object_or_404(PartnerLogo, id=logo_id)
        else:
            logo = PartnerLogo()

        logo.name = name
        logo.order = order
        logo.is_active = is_active

        if uploaded_file:
            ext = os.path.splitext(uploaded_file.name)[1].lower()
            if not ext:
                ext = '.png'
            safe_name = f"partner_logos/{uuid.uuid4().hex[:12]}{ext}"
            saved_path = default_storage.save(safe_name, uploaded_file)
            logo.logo_image_url = f"/media/{saved_path}"
        elif remove_logo:
            logo.logo_image_url = None

        logo.save()
        return JsonResponse({
            'success': True,
            'message': 'Partner / Tech logo saved successfully!',
            'id': logo.id,
            'logo_image_url': logo.logo_image_url or ''
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_logo_api(request, logo_id):
    try:
        logo = get_object_or_404(PartnerLogo, id=logo_id)
        logo.delete()
        return JsonResponse({'success': True, 'message': 'Logo removed.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_banner_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        banner, _ = AnnouncementBanner.objects.get_or_create(id=1)
        banner.badge_label = data.get('badge_label', banner.badge_label)
        banner.message = data.get('message', banner.message)
        banner.action_text = data.get('action_text', banner.action_text)
        banner.action_url = data.get('action_url', banner.action_url)
        banner.is_active = bool(data.get('is_active', banner.is_active))
        banner.save()
        return JsonResponse({'success': True, 'message': 'Announcement banner updated!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
def articles_page(request):
    hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
    q = request.GET.get('q', '').strip()
    cat = request.GET.get('cat', '')
    status = request.GET.get('status', '')

    qs = InsightArticle.objects.all()
    if q:
        qs = qs.filter(title__icontains=q)
    if cat:
        qs = qs.filter(category=cat)
    if status == 'published':
        qs = qs.filter(is_published=True)
    elif status == 'draft':
        qs = qs.filter(is_published=False)

    return render(request, 'contentcms/articles.html', {
        'active': 'articles',
        'hero': hero,
        'articles': qs,
        'q': q,
        'cat': cat,
        'status': status,
        'categories': InsightArticle.CATEGORY_CHOICES,
    })


@content_admin_required
@require_POST
def save_insights_header_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        hero.insights_badge = data.get('insights_badge', hero.insights_badge).strip()
        hero.insights_title_prefix = data.get('insights_title_prefix', hero.insights_title_prefix).strip()
        hero.insights_title_highlight = data.get('insights_title_highlight', hero.insights_title_highlight).strip()
        hero.insights_subheading = data.get('insights_subheading', hero.insights_subheading).strip()
        hero.insights_view_all_text = data.get('insights_view_all_text', hero.insights_view_all_text).strip()
        hero.insights_view_all_url = data.get('insights_view_all_url', hero.insights_view_all_url).strip()
        if 'insights_section_active' in data:
            hero.insights_section_active = bool(data.get('insights_section_active'))
        hero.save()
        return JsonResponse({'success': True, 'message': 'Insights header settings updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


# ---------------------------------------------------------
# Security / HTML Sanitization for Rich Text Articles
# ---------------------------------------------------------
ALLOWED_TAGS = {
    'p', 'br', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'strong', 'b', 'em', 'i', 'u', 's', 'strike', 'sub', 'sup',
    'span', 'div', 'blockquote', 'pre', 'code',
    'ul', 'ol', 'li',
    'a', 'img',
    'table', 'thead', 'tbody', 'tfoot', 'tr', 'th', 'td',
    'hr', 'figure', 'figcaption', 'section', 'article', 'mark', 'small'
}

ALLOWED_ATTRS = {
    'a': {'href', 'title', 'target', 'rel', 'class', 'style', 'id'},
    'img': {'src', 'alt', 'title', 'width', 'height', 'style', 'class', 'id', 'loading'},
    'table': {'class', 'style', 'border', 'cellpadding', 'cellspacing', 'id'},
    'th': {'colspan', 'rowspan', 'style', 'class', 'scope'},
    'td': {'colspan', 'rowspan', 'style', 'class'},
    'span': {'style', 'class'},
    'div': {'style', 'class'},
    'p': {'style', 'class'},
    'h1': {'style', 'class', 'id'},
    'h2': {'style', 'class', 'id'},
    'h3': {'style', 'class', 'id'},
    'h4': {'style', 'class', 'id'},
    'h5': {'style', 'class', 'id'},
    'h6': {'style', 'class', 'id'},
    'blockquote': {'style', 'class'},
    'pre': {'style', 'class'},
    'code': {'style', 'class'},
    'ul': {'style', 'class'},
    'ol': {'style', 'class'},
    'li': {'style', 'class'},
    'hr': {'style', 'class'},
    'figure': {'style', 'class'},
    'figcaption': {'style', 'class'},
}

def is_safe_url(url, allow_data_image=False):
    if not url:
        return False
    url = url.strip()
    if url.startswith(('http://', 'https://', 'mailto:', 'tel:', '/', '#')):
        return True
    if allow_data_image and url.startswith('data:image/'):
        return True
    return False

class SafeHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.result = []
        self.skip_depth = 0
        self.disallowed_tags_with_content = {'script', 'style', 'iframe', 'object', 'embed', 'applet', 'noscript', 'form'}

    def handle_starttag(self, tag, attrs):
        tag_lower = tag.lower()
        if tag_lower in self.disallowed_tags_with_content:
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return
        if tag_lower in ALLOWED_TAGS:
            allowed_tag_attrs = ALLOWED_ATTRS.get(tag_lower, {'class', 'style', 'id'})
            clean_attrs = []
            for name, val in attrs:
                name_lower = name.lower()
                if name_lower.startswith('on'):
                    continue
                if name_lower not in allowed_tag_attrs and name_lower not in {'class', 'style', 'id'}:
                    continue
                if val is None:
                    clean_attrs.append(name)
                    continue
                val_clean = str(val).strip()
                if 'javascript:' in val_clean.lower() or 'expression(' in val_clean.lower():
                    continue
                if name_lower == 'href':
                    if not is_safe_url(val_clean):
                        continue
                elif name_lower == 'src':
                    if not is_safe_url(val_clean, allow_data_image=True):
                        continue
                escaped_val = val_clean.replace('"', '&quot;')
                clean_attrs.append(f'{name}="{escaped_val}"')
            
            if tag_lower == 'a':
                has_blank = any('target="_blank"' in ca for ca in clean_attrs)
                has_rel = any(ca.startswith('rel=') for ca in clean_attrs)
                if has_blank and not has_rel:
                    clean_attrs.append('rel="noopener noreferrer"')

            attr_str = (' ' + ' '.join(clean_attrs)) if clean_attrs else ''
            if tag_lower in {'br', 'hr', 'img'}:
                self.result.append(f'<{tag_lower}{attr_str} />')
            else:
                self.result.append(f'<{tag_lower}{attr_str}>')

    def handle_endtag(self, tag):
        tag_lower = tag.lower()
        if tag_lower in self.disallowed_tags_with_content:
            if self.skip_depth > 0:
                self.skip_depth -= 1
            return
        if self.skip_depth > 0:
            return
        if tag_lower in ALLOWED_TAGS and tag_lower not in {'br', 'hr', 'img'}:
            self.result.append(f'</{tag_lower}>')

    def handle_data(self, data):
        if self.skip_depth == 0:
            self.result.append(data)

    def handle_entityref(self, name):
        if self.skip_depth == 0:
            self.result.append(f'&{name};')

    def handle_charref(self, name):
        if self.skip_depth == 0:
            self.result.append(f'&#{name};')

def sanitize_html(content):
    if not content or not isinstance(content, str):
        return ''
    parser = SafeHTMLParser()
    try:
        parser.feed(content)
        parser.close()
        return ''.join(parser.result)
    except Exception:
        clean = re.sub(r'<(script|style|iframe|object|embed)[^>]*>.*?</\1>', '', content, flags=re.DOTALL | re.IGNORECASE)
        clean = re.sub(r'on\w+\s*=\s*["\'][^"\']*["\']', '', clean, flags=re.IGNORECASE)
        return clean


@content_admin_required
def article_edit_page(request, article_id=None):
    article = None
    if article_id:
        article = get_object_or_404(InsightArticle, id=article_id)

    return render(request, 'contentcms/article_edit.html', {
        'active': 'articles',
        'article': article,
        'categories': InsightArticle.CATEGORY_CHOICES,
    })


@content_admin_required
@require_POST
def upload_article_image_api(request):
    """
    Handles image uploads directly from TinyMCE rich text editor.
    """
    try:
        uploaded_file = request.FILES.get('upload') or request.FILES.get('file') or request.FILES.get('image')
        if not uploaded_file:
            return JsonResponse({'error': 'No image file uploaded.'}, status=400)

        ext = os.path.splitext(uploaded_file.name)[1].lower()
        allowed_exts = ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg']
        if ext not in allowed_exts:
            return JsonResponse({'error': f'Unsupported file type {ext}. Use JPG, PNG, WEBP, GIF, or SVG.'}, status=400)

        # Max file size 15MB
        if uploaded_file.size > 15 * 1024 * 1024:
            return JsonResponse({'error': 'Image size exceeds 15MB limit.'}, status=400)

        clean_orig = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', uploaded_file.name)
        safe_name = f"article_images/{uuid.uuid4().hex[:12]}_{clean_orig}"
        saved_path = default_storage.save(safe_name, uploaded_file)
        full_url = f"/media/{saved_path}"

        # Return CKEditor (url, uploaded) and TinyMCE (location) standard keys
        return JsonResponse({
            'url': full_url,
            'location': full_url,
            'uploaded': 1,
            'fileName': clean_orig,
            'success': True
        })
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_article_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        art_id = data.get('id')
        if art_id:
            article = get_object_or_404(InsightArticle, id=art_id)
        else:
            article = InsightArticle()

        article.title = data.get('title', '').strip()
        if not article.title:
            return JsonResponse({'success': False, 'error': 'Title is required'}, status=400)

        article.category = data.get('category', 'product_update')
        article.excerpt = data.get('excerpt', '').strip()

        user_slug = data.get('slug', '').strip()
        if user_slug:
            base_slug = slugify(user_slug) or 'article'
            unique_slug = base_slug
            counter = 1
            while InsightArticle.objects.filter(slug=unique_slug).exclude(pk=article.pk).exists():
                unique_slug = f"{base_slug}-{counter}"
                counter += 1
            article.slug = unique_slug
        
        # Proper sanitization of rich HTML content
        raw_content = data.get('content', '')
        article.content = sanitize_html(raw_content)

        # Handle FAQs list
        raw_faqs = data.get('faqs', [])
        clean_faqs = []
        if isinstance(raw_faqs, list):
            for item in raw_faqs:
                if isinstance(item, dict):
                    q = str(item.get('question', '')).strip()
                    raw_a = str(item.get('answer', '')).strip()
                    if q and raw_a:
                        clean_a = sanitize_html(raw_a)
                        clean_faqs.append({'question': q, 'answer': clean_a})
        article.faqs = clean_faqs

        article.read_time = data.get('read_time', '4 min read').strip()
        article.cover_image_url = data.get('cover_image_url', '').strip() or None
        article.gradient_from = data.get('gradient_from', '#a855f7').strip()
        article.gradient_to = data.get('gradient_to', '#ec4899').strip()
        article.author_name = data.get('author_name', 'Axom AI Team').strip()
        article.external_link = data.get('external_link', '').strip()
        article.is_published = bool(data.get('is_published', True))
        article.order = int(data.get('order', 0))

        if data.get('published_at'):
            try:
                article.published_at = datetime.strptime(data['published_at'], '%Y-%m-%d').date()
            except Exception:
                pass

        article.save()
        return JsonResponse({'success': True, 'id': article.id, 'message': 'Article saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_article_api(request, article_id):
    try:
        article = get_object_or_404(InsightArticle, id=article_id)
        article.delete()
        return JsonResponse({'success': True, 'message': 'Article deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_article_status_api(request, article_id):
    try:
        article = get_object_or_404(InsightArticle, id=article_id)
        article.is_published = not article.is_published
        article.save()
        return JsonResponse({'success': True, 'is_published': article.is_published})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
def features_page(request):
    hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
    features = LandingFeature.objects.all().order_by('order', 'id')
    return render(request, 'contentcms/features.html', {
        'active': 'explore',
        'hero': hero,
        'features': features,
    })


@content_admin_required
@require_POST
def save_explore_header_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        hero.explore_badge = data.get('explore_badge', hero.explore_badge).strip()
        hero.explore_title_prefix = data.get('explore_title_prefix', hero.explore_title_prefix).strip()
        hero.explore_title_highlight = data.get('explore_title_highlight', hero.explore_title_highlight).strip()
        hero.explore_subheading = data.get('explore_subheading', hero.explore_subheading).strip()
        if 'explore_section_active' in data:
            hero.explore_section_active = bool(data.get('explore_section_active'))
        hero.save()
        return JsonResponse({'success': True, 'message': 'Explore header updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_feature_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        fid = data.get('id')
        feature = get_object_or_404(LandingFeature, id=fid) if fid else LandingFeature()
        feature.title = data.get('title', '').strip()
        feature.tagline = data.get('tagline', '').strip()
        feature.description = data.get('description', '').strip()
        feature.badge = data.get('badge', '').strip()
        feature.icon_class = data.get('icon_class', 'fa-solid fa-wand-magic-sparkles').strip()
        feature.gradient_color = data.get('gradient_color', 'from-purple-500 to-indigo-500').strip()
        feature.action_url = data.get('action_url', 'https://axomai.co.in/tools').strip()
        feature.order = int(data.get('order', 0))
        if 'is_active' in data:
            feature.is_active = bool(data.get('is_active'))

        if not feature.title:
            return JsonResponse({'success': False, 'error': 'Title is required'}, status=400)

        feature.save()
        return JsonResponse({'success': True, 'message': 'Feature card saved!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_feature_api(request, feature_id):
    try:
        feature = get_object_or_404(LandingFeature, id=feature_id)
        feature.delete()
        return JsonResponse({'success': True, 'message': 'Feature deleted.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
def usecases_page(request):
    hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
    usecases = LandingUseCase.objects.all().order_by('order', 'id')
    return render(request, 'contentcms/usecases.html', {
        'active': 'usecases',
        'hero': hero,
        'usecases': usecases,
    })


@content_admin_required
@require_POST
def save_usecases_header_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        hero.usecases_badge = data.get('usecases_badge', hero.usecases_badge).strip()
        hero.usecases_title_prefix = data.get('usecases_title_prefix', hero.usecases_title_prefix).strip()
        hero.usecases_title_highlight = data.get('usecases_title_highlight', hero.usecases_title_highlight).strip()
        hero.usecases_subheading = data.get('usecases_subheading', hero.usecases_subheading).strip()
        if 'usecases_section_active' in data:
            hero.usecases_section_active = bool(data.get('usecases_section_active'))
        hero.save()
        return JsonResponse({'success': True, 'message': 'Use Cases section header saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_usecase_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        uid = data.get('id')
        usecase = get_object_or_404(LandingUseCase, id=uid) if uid else LandingUseCase()
        
        tab_title = data.get('tab_title', '').strip()
        if not tab_title:
            return JsonResponse({'success': False, 'error': 'Tab title is required'}, status=400)
            
        usecase.tab_title = tab_title
        usecase.audience_key = data.get('audience_key', slugify(tab_title))
        usecase.icon_class = data.get('icon_class', 'fa-solid fa-graduation-cap').strip()
        
        if isinstance(data.get('cards'), list):
            clean_cards = []
            for idx, c in enumerate(data.get('cards')):
                if not isinstance(c, dict):
                    continue
                clean_cards.append({
                    'title': str(c.get('title', '')).strip() or f'Card {idx + 1}',
                    'desc': str(c.get('desc', '')).strip(),
                    'icon': str(c.get('icon', 'fa-solid fa-star')).strip() or 'fa-solid fa-star',
                    'color': str(c.get('color', 'text-indigo-600')).strip() or 'text-indigo-600',
                    'badge': str(c.get('badge', '')).strip(),
                    'action_text': str(c.get('action_text', '')).strip(),
                    'action_url': str(c.get('action_url', '')).strip(),
                })
            usecase.cards_json = clean_cards
            if len(clean_cards) > 0:
                usecase.card_1_title = clean_cards[0]['title']
                usecase.card_1_desc = clean_cards[0]['desc']
                usecase.card_1_icon = clean_cards[0]['icon']
                usecase.card_1_color = clean_cards[0]['color']
            if len(clean_cards) > 1:
                usecase.card_2_title = clean_cards[1]['title']
                usecase.card_2_desc = clean_cards[1]['desc']
                usecase.card_2_icon = clean_cards[1]['icon']
                usecase.card_2_color = clean_cards[1]['color']
            if len(clean_cards) > 2:
                usecase.card_3_title = clean_cards[2]['title']
                usecase.card_3_desc = clean_cards[2]['desc']
                usecase.card_3_icon = clean_cards[2]['icon']
                usecase.card_3_color = clean_cards[2]['color']
        else:
            # Card 1
            usecase.card_1_title = data.get('card_1_title', '').strip()
            usecase.card_1_desc = data.get('card_1_desc', '').strip()
            usecase.card_1_icon = data.get('card_1_icon', 'fa-solid fa-graduation-cap').strip()
            usecase.card_1_color = data.get('card_1_color', 'text-fuchsia-400').strip()

            # Card 2
            usecase.card_2_title = data.get('card_2_title', '').strip()
            usecase.card_2_desc = data.get('card_2_desc', '').strip()
            usecase.card_2_icon = data.get('card_2_icon', 'fa-solid fa-file-pdf').strip()
            usecase.card_2_color = data.get('card_2_color', 'text-purple-400').strip()

            # Card 3
            usecase.card_3_title = data.get('card_3_title', '').strip()
            usecase.card_3_desc = data.get('card_3_desc', '').strip()
            usecase.card_3_icon = data.get('card_3_icon', 'fa-solid fa-pen-nib').strip()
            usecase.card_3_color = data.get('card_3_color', 'text-pink-400').strip()

        usecase.order = int(data.get('order', 0))
        if 'is_active' in data:
            usecase.is_active = bool(data.get('is_active'))
            
        usecase.save()
        return JsonResponse({'success': True, 'message': 'Audience tab saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_usecase_api(request, usecase_id):
    try:
        usecase = get_object_or_404(LandingUseCase, id=usecase_id)
        usecase.delete()
        return JsonResponse({'success': True, 'message': 'Audience tab deleted.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
def testimonials_page(request):
    hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
    testimonials = Testimonial.objects.all().order_by('order', 'id')
    return render(request, 'contentcms/testimonials.html', {
        'active': 'testimonials',
        'hero': hero,
        'testimonials': testimonials,
    })


@content_admin_required
@require_POST
def save_testimonials_header_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        hero.testimonials_badge = data.get('testimonials_badge', hero.testimonials_badge).strip()
        hero.testimonials_title_prefix = data.get('testimonials_title_prefix', hero.testimonials_title_prefix).strip()
        hero.testimonials_title_highlight = data.get('testimonials_title_highlight', hero.testimonials_title_highlight).strip()
        hero.testimonials_subheading = data.get('testimonials_subheading', hero.testimonials_subheading).strip()
        if 'testimonials_section_active' in data:
            hero.testimonials_section_active = bool(data.get('testimonials_section_active'))
        hero.save()
        return JsonResponse({'success': True, 'message': 'Testimonials header updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


def testimonials_faqs_page(request):
    return testimonials_page(request)


@content_admin_required
@require_POST
def save_testimonial_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        tid = data.get('id')
        t = get_object_or_404(Testimonial, id=tid) if tid else Testimonial()
        t.name = data.get('name', '').strip()
        t.role_designation = data.get('role_designation', '').strip()
        t.avatar_initials = data.get('avatar_initials', 'AK').strip()
        t.quote_assamese = data.get('quote_assamese', '').strip()
        t.quote_english = data.get('quote_english', '').strip()
        t.rating = int(data.get('rating', 5))
        t.order = int(data.get('order', 0))
        t.is_active = bool(data.get('is_active', True))
        t.save()
        return JsonResponse({'success': True, 'message': 'Testimonial saved!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_testimonial_api(request, testimonial_id):
    try:
        t = get_object_or_404(Testimonial, id=testimonial_id)
        t.delete()
        return JsonResponse({'success': True, 'message': 'Testimonial deleted.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_faq_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        fid = data.get('id')
        faq = get_object_or_404(LandingFAQ, id=fid) if fid else LandingFAQ()
        faq.question = data.get('question', '').strip()
        faq.answer = data.get('answer', '').strip()
        faq.category = data.get('category', 'general')
        faq.order = int(data.get('order', 0))
        faq.is_active = bool(data.get('is_active', True))
        faq.save()
        return JsonResponse({'success': True, 'message': 'FAQ saved!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_faq_api(request, faq_id):
    try:
        faq = get_object_or_404(LandingFAQ, id=faq_id)
        faq.delete()
        return JsonResponse({'success': True, 'message': 'FAQ deleted.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


def _ensure_default_pricing_comparison_data():
    if PricingComparisonCategory.objects.exists():
        return
    
    defaults = [
        {
            'category': 'Core AI Models & Intelligence',
            'order': 1,
            'items': [
                { 'feature': 'Monthly Word Quota', 'free': '5,000 words', 'starter': '50,000 words', 'pro': '250,000 words', 'business': '1,000,000 words (1M)', 'order': 1 },
                { 'feature': 'Basic AI Models (Llama 8B, Gemma 2)', 'free': 'true', 'starter': 'true', 'pro': 'true', 'business': 'true', 'order': 2 },
                { 'feature': 'Flagship Models (Claude 3.5 Sonnet, Llama 70B)', 'free': 'false', 'starter': 'false', 'pro': 'true', 'business': 'true', 'order': 3 },
                { 'feature': 'Native Assamese Fine-Tuning & Nuance', 'free': 'true', 'starter': 'true', 'pro': 'true', 'business': 'true', 'order': 4 },
                { 'feature': 'Real-Time Web Search & Citations', 'free': 'Standard', 'starter': 'Fast', 'pro': 'Ultra-Fast', 'business': 'Instant Priority', 'order': 5 },
            ],
        },
        {
            'category': 'Document & Tool Utilities',
            'order': 2,
            'items': [
                { 'feature': 'Daily Document Conversions', 'free': '5 files / day', 'starter': '50 files / mo', 'pro': 'Unlimited', 'business': 'Unlimited', 'order': 1 },
                { 'feature': 'PDF to Word & Word to PDF Tools', 'free': 'Standard', 'starter': 'Full Access', 'pro': 'Full Access', 'business': 'Full Access', 'order': 2 },
                { 'feature': 'Image Format Converter (JPG, PNG, WebP)', 'free': '20 files / day', 'starter': 'Unlimited', 'pro': 'Batch Mode (20 files)', 'business': 'Batch Mode', 'order': 3 },
                { 'feature': 'Smart OCR (Scanned Assamese/English Docs)', 'free': 'false', 'starter': 'false', 'pro': 'true', 'business': 'true', 'order': 4 },
                { 'feature': 'Interactive Ask-PDF Document Assistant', 'free': 'false', 'starter': 'Up to 10 MB', 'pro': 'Up to 25 MB', 'business': 'Up to 100 MB', 'order': 5 },
            ],
        },
        {
            'category': 'Creative & Multimodal Suites',
            'order': 3,
            'items': [
                { 'feature': 'AI Image Generation (FLUX & Imagen)', 'free': '3 images / day', 'starter': '25 images / mo', 'pro': '100 images / mo', 'business': 'Unlimited', 'order': 1 },
                { 'feature': 'Speech Voice Mode (Assamese Audio)', 'free': 'false', 'starter': 'false', 'pro': 'true', 'business': 'true', 'order': 2 },
                { 'feature': 'Chat History Export (PDF & DOCX)', 'free': 'false', 'starter': 'true', 'pro': 'true', 'business': 'true', 'order': 3 },
            ],
        },
        {
            'category': 'Security, Team & Enterprise',
            'order': 4,
            'items': [
                { 'feature': 'Data Residency in India (DPDP Act 2023)', 'free': 'true', 'starter': 'true', 'pro': 'true', 'business': 'true', 'order': 1 },
                { 'feature': 'Team Member Seats', 'free': '1 user', 'starter': '1 user', 'pro': '1 user', 'business': 'Up to 5 users', 'order': 2 },
                { 'feature': 'Custom Knowledge Base (RAG) Indexing', 'free': 'false', 'starter': 'false', 'pro': 'false', 'business': 'true', 'order': 3 },
                { 'feature': 'Dedicated REST API Keys', 'free': 'false', 'starter': 'false', 'pro': 'false', 'business': 'true', 'order': 4 },
                { 'feature': 'GST Invoicing & Input Tax Credit', 'free': 'false', 'starter': 'true', 'pro': 'true', 'business': 'true', 'order': 5 },
                { 'feature': 'Customer Support SLA', 'free': 'Community', 'starter': 'Email Support', 'pro': '24/7 Priority WhatsApp', 'business': 'Dedicated Account Manager', 'order': 6 },
            ],
        },
    ]

    for cat_data in defaults:
        cat = PricingComparisonCategory.objects.create(name=cat_data['category'], order=cat_data['order'])
        for itm in cat_data['items']:
            PricingComparisonRow.objects.create(
                category=cat,
                feature_name=itm['feature'],
                free_val=itm['free'],
                starter_val=itm['starter'],
                pro_val=itm['pro'],
                business_val=itm['business'],
                order=itm['order']
            )


DEFAULT_PRICING_FAQS = [
    {
        'question': 'How much does Axom AI cost in Indian Rupees (INR)?',
        'answer': 'Axom AI offers four straightforward plans: Free (₹0/month), Starter (₹199/month, or ₹159/mo yearly), Pro (₹499/month, or ₹399/mo yearly), and Business (₹1,499/month, or ₹1,199/mo yearly). All prices are in Indian Rupees (INR) with no hidden conversion or overseas transaction charges.',
        'order': 1,
    },
    {
        'question': 'Is Axom AI free to use?',
        'answer': 'Yes! Axom AI provides a permanently free tier that includes 5,000 words per month, basic Assamese chat, standard document conversions (up to 5 per day), and web chat history retention for 30 days. No credit card is required to sign up.',
        'order': 2,
    },
    {
        'question': 'What payment methods are supported on Axom AI?',
        'answer': 'We accept all major Indian payment methods via Razorpay: UPI (Google Pay, PhonePe, Paytm, BHIM), Debit and Credit Cards (RuPay, Visa, MasterCard), Net Banking across 50+ Indian banks, and digital wallets. Transactions are protected by 256-bit SSL encryption.',
        'order': 3,
    },
    {
        'question': 'How does the monthly word quota work in Axom AI?',
        'answer': 'Each prompt and AI response in Assamese, English, or Hindi counts toward your monthly quota. The counter resets automatically on the 1st of every calendar month. You can check your live remaining word balance anytime in your account dashboard.',
        'order': 4,
    },
    {
        'question': 'Can I cancel or change my plan anytime?',
        'answer': 'Yes, absolutely! There are no long-term contracts or lock-ins. You can upgrade, downgrade, or cancel your subscription at any time with a single click from your Account Settings. If you cancel, your premium benefits remain active until the end of your paid billing period.',
        'order': 5,
    },
    {
        'question': 'Do you offer GST invoices for businesses and companies in India?',
        'answer': 'Yes. On all paid plans (Starter, Pro, and Business), you can enter your company name and GSTIN at checkout or in your Billing Settings to receive automated, GST-compliant tax invoices for input tax credit claims.',
        'order': 6,
    },
    {
        'question': 'What is the advantage of Axom AI Pro compared to OpenAI ChatGPT Plus?',
        'answer': 'ChatGPT Plus costs approximately ₹2,000/month ($20 USD) plus international transaction fees and lacks deep regional Assamese fine-tuning. Axom AI Pro costs just ₹499/month, supports native Assamese idioms, local payment via UPI, and includes 20+ integrated document conversion tools, Assamese OCR, and sub-second Indian edge cloud latency.',
        'order': 7,
    },
    {
        'question': 'Are there discounts for students, educators, and schools in Assam?',
        'answer': 'Yes! We offer special educational programs and group subsidies for students and educational institutions across Assam and the Northeast. Reach out to support@axomai.co.in with your institutional email or student ID to unlock academic pricing.',
        'order': 8,
    },
    {
        'question': 'What happens if I reach my monthly word limit?',
        'answer': 'If you exhaust your monthly quota before the 1st of the month, you can either upgrade to a higher tier with instant prorated activation or top up your quota without losing existing chats and settings.',
        'order': 9,
    },
    {
        'question': 'Is API access included in the pricing plans?',
        'answer': 'Yes. The Business plan includes dedicated REST API keys with high rate limits, allowing developers, agencies, and enterprises to integrate Axom AI’s Assamese LLM and OCR capabilities directly into their web and mobile applications.',
        'order': 10,
    },
]


def _ensure_default_pricing_faqs():
    if PricingFAQ.objects.count() == 0:
        for itm in DEFAULT_PRICING_FAQS:
            PricingFAQ.objects.create(
                question=itm['question'],
                answer=itm['answer'],
                order=itm['order'],
                is_active=True
            )


@content_admin_required
def pricing_page(request):
    _ensure_default_pricing_comparison_data()
    _ensure_default_pricing_faqs()
    hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
    plans = LandingPricingPlan.objects.all().order_by('order', 'id')
    comparison_categories = PricingComparisonCategory.objects.prefetch_related('rows').all().order_by('order', 'id')
    pricing_faqs = PricingFAQ.objects.all().order_by('order', 'id')
    return render(request, 'contentcms/pricing.html', {
        'active': 'pricing',
        'hero': hero,
        'plans': plans,
        'comparison_categories': comparison_categories,
        'pricing_faqs': pricing_faqs,
    })


@content_admin_required
@require_POST
def save_pricing_comparison_header_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        if 'badge' in data:
            hero.pricing_comparison_badge = data.get('badge', '').strip()
        if 'title' in data:
            hero.pricing_comparison_title = data.get('title', '').strip()
        if 'subheading' in data:
            hero.pricing_comparison_subheading = data.get('subheading', '').strip()
        if 'active' in data:
            hero.pricing_comparison_active = bool(data.get('active'))
        hero.save()
        return JsonResponse({'success': True, 'message': 'Comparison table header settings updated!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_pricing_comparison_category_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        cid = data.get('id')
        cat = get_object_or_404(PricingComparisonCategory, id=cid) if cid else PricingComparisonCategory()
        name = data.get('name', '').strip()
        if not name:
            return JsonResponse({'success': False, 'error': 'Category name is required'}, status=400)
        cat.name = name
        cat.order = int(data.get('order', 0))
        cat.is_active = bool(data.get('is_active', True))
        cat.save()
        return JsonResponse({'success': True, 'message': 'Comparison category saved successfully!', 'id': cat.id})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_pricing_comparison_category_api(request, category_id):
    try:
        cat = get_object_or_404(PricingComparisonCategory, id=category_id)
        cat.delete()
        return JsonResponse({'success': True, 'message': 'Comparison category deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_pricing_comparison_row_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        rid = data.get('id')
        row = get_object_or_404(PricingComparisonRow, id=rid) if rid else PricingComparisonRow()
        cat_id = data.get('category_id')
        if cat_id:
            row.category = get_object_or_404(PricingComparisonCategory, id=cat_id)
        feature_name = data.get('feature_name', '').strip()
        if not feature_name:
            return JsonResponse({'success': False, 'error': 'Feature name is required'}, status=400)
        row.feature_name = feature_name
        row.free_val = data.get('free_val', 'true').strip()
        row.starter_val = data.get('starter_val', 'true').strip()
        row.pro_val = data.get('pro_val', 'true').strip()
        row.business_val = data.get('business_val', 'true').strip()
        row.order = int(data.get('order', 0))
        row.is_active = bool(data.get('is_active', True))
        row.save()
        return JsonResponse({'success': True, 'message': 'Comparison feature row saved successfully!', 'id': row.id})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_pricing_comparison_row_api(request, row_id):
    try:
        row = get_object_or_404(PricingComparisonRow, id=row_id)
        row.delete()
        return JsonResponse({'success': True, 'message': 'Comparison feature row deleted.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_pricing_comparison_row_api(request, row_id):
    try:
        row = get_object_or_404(PricingComparisonRow, id=row_id)
        row.is_active = not row.is_active
        row.save()
        status_text = "Active (Visible on frontend)" if row.is_active else "Inactive (Hidden from frontend)"
        return JsonResponse({'success': True, 'is_active': row.is_active, 'message': f"Feature '{row.feature_name}' is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_pricing_header_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        hero.pricing_badge = data.get('pricing_badge', hero.pricing_badge).strip()
        hero.pricing_title_prefix = data.get('pricing_title_prefix', hero.pricing_title_prefix).strip()
        hero.pricing_title_highlight = data.get('pricing_title_highlight', hero.pricing_title_highlight).strip()
        hero.pricing_subheading = data.get('pricing_subheading', hero.pricing_subheading).strip()
        hero.pricing_yearly_discount_badge = data.get('pricing_yearly_discount_badge', hero.pricing_yearly_discount_badge).strip()
        hero.pricing_footer_note = data.get('pricing_footer_note', hero.pricing_footer_note).strip()
        if 'pricing_glance_title' in data:
            hero.pricing_glance_title = data.get('pricing_glance_title', '').strip()
        if 'pricing_glance_badge' in data:
            hero.pricing_glance_badge = data.get('pricing_glance_badge', '').strip()
        if 'pricing_glance_text' in data:
            hero.pricing_glance_text = data.get('pricing_glance_text', '').strip()
        if 'pricing_glance_active' in data:
            hero.pricing_glance_active = bool(data.get('pricing_glance_active'))
        if 'pricing_section_active' in data:
            hero.pricing_section_active = bool(data.get('pricing_section_active'))
        hero.save()
        return JsonResponse({'success': True, 'message': 'Pricing header & glance settings updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_pricing_extra_cards_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)

        # Trust Cards
        if 'pricing_trust_cards_active' in data:
            hero.pricing_trust_cards_active = bool(data.get('pricing_trust_cards_active'))
        if 'card1_title' in data: hero.pricing_trust_card1_title = data.get('card1_title', '').strip()
        if 'card1_desc' in data: hero.pricing_trust_card1_desc = data.get('card1_desc', '').strip()
        if 'card1_tags' in data: hero.pricing_trust_card1_tags = data.get('card1_tags', '').strip()
        if 'card1_icon' in data: hero.pricing_trust_card1_icon = data.get('card1_icon', '').strip()

        if 'card2_title' in data: hero.pricing_trust_card2_title = data.get('card2_title', '').strip()
        if 'card2_desc' in data: hero.pricing_trust_card2_desc = data.get('card2_desc', '').strip()
        if 'card2_tags' in data: hero.pricing_trust_card2_tags = data.get('card2_tags', '').strip()
        if 'card2_icon' in data: hero.pricing_trust_card2_icon = data.get('card2_icon', '').strip()

        if 'card3_title' in data: hero.pricing_trust_card3_title = data.get('card3_title', '').strip()
        if 'card3_desc' in data: hero.pricing_trust_card3_desc = data.get('card3_desc', '').strip()
        if 'card3_tags' in data: hero.pricing_trust_card3_tags = data.get('card3_tags', '').strip()
        if 'card3_icon' in data: hero.pricing_trust_card3_icon = data.get('card3_icon', '').strip()

        # Student & Enterprise Callout Cards
        if 'pricing_callouts_active' in data:
            hero.pricing_callouts_active = bool(data.get('pricing_callouts_active'))
        if 'student_badge' in data: hero.pricing_student_badge = data.get('student_badge', '').strip()
        if 'student_title' in data: hero.pricing_student_title = data.get('student_title', '').strip()
        if 'student_desc' in data: hero.pricing_student_desc = data.get('student_desc', '').strip()
        if 'student_btn_text' in data: hero.pricing_student_btn_text = data.get('student_btn_text', '').strip()
        if 'student_btn_url' in data: hero.pricing_student_btn_url = data.get('student_btn_url', '').strip()

        if 'enterprise_badge' in data: hero.pricing_enterprise_badge = data.get('enterprise_badge', '').strip()
        if 'enterprise_title' in data: hero.pricing_enterprise_title = data.get('enterprise_title', '').strip()
        if 'enterprise_desc' in data: hero.pricing_enterprise_desc = data.get('enterprise_desc', '').strip()
        if 'enterprise_btn_text' in data: hero.pricing_enterprise_btn_text = data.get('enterprise_btn_text', '').strip()
        if 'enterprise_btn_url' in data: hero.pricing_enterprise_btn_url = data.get('enterprise_btn_url', '').strip()

        # Bottom CTA Banner
        if 'pricing_bottom_cta_active' in data:
            hero.pricing_bottom_cta_active = bool(data.get('pricing_bottom_cta_active'))
        if 'bottom_cta_heading' in data: hero.pricing_bottom_cta_heading = data.get('bottom_cta_heading', '').strip()
        if 'bottom_cta_subheading' in data: hero.pricing_bottom_cta_subheading = data.get('bottom_cta_subheading', '').strip()
        if 'bottom_cta_primary_text' in data: hero.pricing_bottom_cta_primary_text = data.get('bottom_cta_primary_text', '').strip()
        if 'bottom_cta_primary_url' in data: hero.pricing_bottom_cta_primary_url = data.get('bottom_cta_primary_url', '').strip()
        if 'bottom_cta_secondary_text' in data: hero.pricing_bottom_cta_secondary_text = data.get('bottom_cta_secondary_text', '').strip()
        if 'bottom_cta_secondary_url' in data: hero.pricing_bottom_cta_secondary_url = data.get('bottom_cta_secondary_url', '').strip()

        hero.save()
        return JsonResponse({'success': True, 'message': 'Pricing extra feature cards saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_pricing_plan_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        pid = data.get('id')
        plan = get_object_or_404(LandingPricingPlan, id=pid) if pid else LandingPricingPlan()
        
        name = data.get('name', '').strip()
        if not name:
            return JsonResponse({'success': False, 'error': 'Plan name is required'}, status=400)
            
        plan.name = name
        plan.plan_slug = data.get('plan_slug', name.lower().replace(' ', '-')).strip()
        plan.badge = data.get('badge', '').strip()
        plan.icon_class = data.get('icon_class', 'fa-solid fa-sparkles').strip()
        plan.color_class = data.get('color_class', 'text-gray-400').strip()
        plan.description = data.get('description', '').strip()
        plan.monthly_price = int(data.get('monthly_price', 0))
        plan.yearly_price = int(data.get('yearly_price', 0))
        plan.monthly_words = data.get('monthly_words', '5,000 words').strip()
        plan.cta_text = data.get('cta_text', 'Get Started Free').strip()
        plan.cta_url = data.get('cta_url', 'https://chat.axomai.co.in').strip()
        plan.is_featured = bool(data.get('is_featured', False))
        plan.features_list = data.get('features_list', '').strip()
        plan.order = int(data.get('order', 0))
        plan.is_active = bool(data.get('is_active', True))
        plan.save()
        return JsonResponse({'success': True, 'message': 'Pricing plan saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_pricing_plan_api(request, plan_id):
    try:
        plan = get_object_or_404(LandingPricingPlan, id=plan_id)
        plan.delete()
        return JsonResponse({'success': True, 'message': 'Pricing plan deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_pricing_plan_api(request, plan_id):
    try:
        plan = get_object_or_404(LandingPricingPlan, id=plan_id)
        plan.is_active = not plan.is_active
        plan.save()
        status_text = "Active (Visible on frontend)" if plan.is_active else "Inactive (Hidden from frontend)"
        return JsonResponse({
            'success': True,
            'is_active': plan.is_active,
            'message': f"Plan '{plan.name}' is now {status_text}."
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_pricing_faq_header_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        if 'badge' in data: hero.pricing_faq_badge = data.get('badge', '').strip()
        if 'title' in data: hero.pricing_faq_title = data.get('title', '').strip()
        if 'subheading' in data: hero.pricing_faq_subheading = data.get('subheading', '').strip()
        if 'active' in data: hero.pricing_faq_active = bool(data.get('active'))
        hero.save()
        return JsonResponse({'success': True, 'message': 'Pricing FAQ header settings saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_pricing_faq_item_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        faq_id = data.get('id')
        faq = get_object_or_404(PricingFAQ, id=faq_id) if faq_id else PricingFAQ()
        question = data.get('question', '').strip()
        answer = data.get('answer', '').strip()
        if not question:
            return JsonResponse({'success': False, 'error': 'Question is required.'}, status=400)
        if not answer:
            return JsonResponse({'success': False, 'error': 'Answer is required.'}, status=400)
        faq.question = question
        faq.answer = answer
        faq.order = int(data.get('order', 0))
        if 'is_active' in data:
            faq.is_active = bool(data.get('is_active'))
        faq.save()
        return JsonResponse({'success': True, 'message': 'Pricing FAQ question saved successfully!', 'id': faq.id})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_pricing_faq_item_api(request, faq_id):
    try:
        faq = get_object_or_404(PricingFAQ, id=faq_id)
        faq.delete()
        return JsonResponse({'success': True, 'message': 'Pricing FAQ question deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_pricing_faq_active_api(request, faq_id):
    try:
        faq = get_object_or_404(PricingFAQ, id=faq_id)
        faq.is_active = not faq.is_active
        faq.save()
        status_text = "Active (Visible on frontend)" if faq.is_active else "Inactive (Hidden from frontend)"
        return JsonResponse({'success': True, 'is_active': faq.is_active, 'message': f"Question status is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)



@content_admin_required
def seo_page(request):
    seo, _ = SiteSEOSetting.objects.get_or_create(id=1)
    return render(request, 'contentcms/seo.html', {
        'active': 'seo',
        'seo': seo,
    })


@content_admin_required
@require_POST
def save_seo_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        seo, _ = SiteSEOSetting.objects.get_or_create(id=1)
        seo.meta_title = data.get('meta_title', seo.meta_title).strip()
        seo.meta_description = data.get('meta_description', seo.meta_description).strip()
        seo.meta_keywords = data.get('meta_keywords', seo.meta_keywords).strip()
        seo.og_title = data.get('og_title', seo.og_title).strip()
        seo.og_description = data.get('og_description', seo.og_description).strip()
        seo.og_image_url = data.get('og_image_url', seo.og_image_url).strip()
        seo.gtm_container_id = data.get('gtm_container_id', seo.gtm_container_id).strip()
        seo.footer_tagline = data.get('footer_tagline', seo.footer_tagline).strip()
        seo.save()
        return JsonResponse({'success': True, 'message': 'SEO settings updated!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


# ─────────────────────────────────────────────────────────────
# HEADER & NAVBAR SETTINGS
# ─────────────────────────────────────────────────────────────

@content_admin_required
def header_settings_page(request):
    header, _ = HeaderSettings.objects.get_or_create(id=1)
    nav_items = HeaderNavItem.objects.all().order_by('order', 'id')
    mega_items = HeaderMegaMenuItem.objects.all().order_by('order', 'id')
    nav_tree = build_menu_tree(HeaderNavItem, serialize_nav_item, active_only=False, include_is_active=True)
    mega_tree = build_menu_tree(HeaderMegaMenuItem, serialize_mega_item, active_only=False, include_is_active=True)
    nav_parent_options = flatten_tree_options(nav_tree)
    mega_parent_options = flatten_tree_options(mega_tree)

    # Build quick-pick catalog of live site tools (Chat + 31+ Converters + AITool records)
    quick_tools = [
        {
            'title': 'Axom AI Chat',
            'description': 'Assamese & Multilingual AI Chat Workspace',
            'icon_class': 'fa-solid fa-brain',
            'color_class': 'text-fuchsia-400',
            'url': 'https://chat.axomai.co.in/',
            'category': 'AI Assistants',
        },
        {
            'title': 'All AI Tools Directory',
            'description': 'Browse all 34+ AI & PDF tools',
            'icon_class': 'fa-solid fa-cubes',
            'color_class': 'text-emerald-400',
            'url': 'https://axomai.co.in/tools',
            'category': 'AI Assistants',
        },
    ]
    seen_urls = {t['url'] for t in quick_tools}

    for slug, meta in CONVERTER_TOOLS_METADATA.items():
        raw_icon = meta.get('icon', 'fa-solid fa-sparkles text-fuchsia-400')
        parts = raw_icon.split()
        color_cls = next((p for p in parts if p.startswith('text-')), 'text-fuchsia-400')
        icon_cls = ' '.join(p for p in parts if not p.startswith('text-')) or 'fa-solid fa-sparkles'
        t_url = meta.get('target_url') or f"https://axomai.co.in/tools/{slug}"
        if t_url not in seen_urls:
            seen_urls.add(t_url)
            quick_tools.append({
                'title': meta.get('name', slug),
                'description': meta.get('subtitle', ''),
                'icon_class': icon_cls,
                'color_class': color_cls,
                'url': t_url,
                'category': meta.get('cat', 'Tools'),
            })

    try:
        from superadmin.models import AITool
        for t in AITool.objects.filter(is_active=True).order_by('order', 'id'):
            t_url = t.custom_url or f"https://axomai.co.in/tools/{t.slug}"
            if t_url.startswith('/'):
                t_url = f"https://axomai.co.in{t_url}"
            if t_url not in seen_urls:
                seen_urls.add(t_url)
                quick_tools.append({
                    'title': t.name,
                    'description': t.hint or (t.description[:100] if t.description else ''),
                    'icon_class': t.icon_class or 'fa-solid fa-wand-magic-sparkles',
                    'color_class': t.color_class or 'text-fuchsia-400',
                    'url': t_url,
                    'category': t.category or 'AI Tools',
                })
    except Exception:
        pass

    return render(request, 'contentcms/header_settings.html', {
        'active': 'header_settings',
        'header': header,
        'nav_items': nav_items,
        'mega_items': mega_items,
        'nav_tree': nav_tree,
        'mega_tree': mega_tree,
        'nav_tree_json': json.dumps(nav_tree),
        'mega_tree_json': json.dumps(mega_tree),
        'nav_parent_options': nav_parent_options,
        'mega_parent_options': mega_parent_options,
        'quick_tools_json': json.dumps(quick_tools),
    })


@content_admin_required
@require_POST
def save_header_settings_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        header, _ = HeaderSettings.objects.get_or_create(id=1)
        if 'logo_image_url' in data:
            header.logo_image_url = data.get('logo_image_url', '').strip()
        if 'logo_alt_text' in data:
            header.logo_alt_text = data.get('logo_alt_text', '').strip()
        if 'logo_width' in data:
            header.logo_width = data.get('logo_width', '180px').strip()
        if 'logo_height' in data:
            header.logo_height = data.get('logo_height', 'auto').strip()
        if 'logo_fit' in data:
            header.logo_fit = data.get('logo_fit', 'contain').strip()
        if 'cta_signin_text' in data:
            header.cta_signin_text = data.get('cta_signin_text', '').strip()
        if 'cta_signin_url' in data:
            header.cta_signin_url = data.get('cta_signin_url', '').strip()
        if 'cta_chat_text' in data:
            header.cta_chat_text = data.get('cta_chat_text', '').strip()
        if 'cta_chat_url' in data:
            header.cta_chat_url = data.get('cta_chat_url', '').strip()
        header.save()
        return JsonResponse({'success': True, 'message': 'Header settings updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def upload_brand_logo_api(request):
    try:
        f = request.FILES.get('logo') or request.FILES.get('file') or request.FILES.get('image')
        if not f:
            return JsonResponse({'success': False, 'error': 'No file uploaded.'}, status=400)
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in ['.png', '.jpg', '.jpeg', '.webp', '.svg', '.avif']:
            return JsonResponse({'success': False, 'error': f'Unsupported file type {ext}.'}, status=400)
        
        filename = f"logo_{uuid.uuid4().hex[:8]}{ext}"
        save_dir = os.path.join(settings.MEDIA_ROOT, 'brand')
        os.makedirs(save_dir, exist_ok=True)
        file_path = os.path.join(save_dir, filename)
        
        with open(file_path, 'wb+') as destination:
            for chunk in f.chunks():
                destination.write(chunk)
                
        logo_url = f"{settings.MEDIA_URL}brand/{filename}"
        return JsonResponse({'success': True, 'logo_url': logo_url, 'message': 'Logo uploaded successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


def _assign_parent_and_order(model_cls, item, data):
    """Validate optional parent_id (preventing cycles) and assign order."""
    if 'parent_id' in data:
        raw_parent = data.get('parent_id')
        parent_id = int(raw_parent) if raw_parent not in (None, '', 'null', 'root') else None
        if parent_id is not None:
            parent_obj = get_object_or_404(model_cls, id=parent_id)
            if item.pk and would_create_cycle(model_cls, item.pk, parent_obj.id):
                raise ValueError('Cannot nest a menu item inside itself or its descendant.')
            item.parent = parent_obj
        else:
            item.parent = None

    raw_order = data.get('order')
    if raw_order not in (None, ''):
        item.order = int(raw_order)
    elif not item.pk:
        max_order = model_cls.objects.filter(parent_id=item.parent_id).aggregate(m=Max('order'))['m']
        item.order = (max_order + 1) if max_order is not None else 0


@content_admin_required
@require_POST
def save_header_nav_item_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        item_id = data.get('id')
        item = get_object_or_404(HeaderNavItem, id=item_id) if item_id else HeaderNavItem()
        title = data.get('title', '').strip()
        url = data.get('url', '').strip() or '#'
        if not title:
            return JsonResponse({'success': False, 'error': 'Title is required.'}, status=400)
        _assign_parent_and_order(HeaderNavItem, item, data)
        item.title = title
        item.url = url
        if 'is_active' in data:
            item.is_active = bool(data.get('is_active'))
        item.save()
        return JsonResponse({'success': True, 'id': item.id, 'message': 'Navigation item saved successfully!'})
    except ValueError as ve:
        return JsonResponse({'success': False, 'error': str(ve)}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def reorder_header_nav_items_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        count = apply_menu_reorder(HeaderNavItem, data.get('items', []))
        return JsonResponse({'success': True, 'updated': count, 'message': 'Navbar order & nesting saved!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_header_nav_item_api(request, item_id):
    try:
        item = get_object_or_404(HeaderNavItem, id=item_id)
        item.delete()
        return JsonResponse({'success': True, 'message': 'Navigation item deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_header_nav_item_api(request, item_id):
    try:
        item = get_object_or_404(HeaderNavItem, id=item_id)
        item.is_active = not item.is_active
        item.save()
        status_text = "Active (Visible)" if item.is_active else "Inactive (Hidden)"
        return JsonResponse({'success': True, 'is_active': item.is_active, 'message': f"Item '{item.title}' is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_mega_menu_item_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        item_id = data.get('id')
        item = get_object_or_404(HeaderMegaMenuItem, id=item_id) if item_id else HeaderMegaMenuItem()
        title = data.get('title', '').strip()
        if not title:
            return JsonResponse({'success': False, 'error': 'Title is required.'}, status=400)
        _assign_parent_and_order(HeaderMegaMenuItem, item, data)
        item.title = title
        item.description = data.get('description', '').strip()
        item.icon_class = data.get('icon_class', 'fa-solid fa-brain').strip() or 'fa-solid fa-brain'
        item.color_class = data.get('color_class', 'text-fuchsia-400').strip() or 'text-fuchsia-400'
        item.url = data.get('url', '').strip()
        if 'is_active' in data:
            item.is_active = bool(data.get('is_active'))
        item.save()
        return JsonResponse({'success': True, 'id': item.id, 'message': 'AI Tools menu item saved successfully!'})
    except ValueError as ve:
        return JsonResponse({'success': False, 'error': str(ve)}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def reorder_mega_menu_items_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        count = apply_menu_reorder(HeaderMegaMenuItem, data.get('items', []))
        return JsonResponse({'success': True, 'updated': count, 'message': 'AI Tools menu alignment saved!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_mega_menu_item_api(request, item_id):
    try:
        item = get_object_or_404(HeaderMegaMenuItem, id=item_id)
        item.delete()
        return JsonResponse({'success': True, 'message': 'Mega menu tool deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_mega_menu_item_api(request, item_id):
    try:
        item = get_object_or_404(HeaderMegaMenuItem, id=item_id)
        item.is_active = not item.is_active
        item.save()
        status_text = "Active (Visible)" if item.is_active else "Inactive (Hidden)"
        return JsonResponse({'success': True, 'is_active': item.is_active, 'message': f"Tool '{item.title}' is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


# ─────────────────────────────────────────────────────────────
# FOOTER & SOCIAL SETTINGS
# ─────────────────────────────────────────────────────────────

@content_admin_required
def footer_settings_page(request):
    footer, _ = FooterSettings.objects.get_or_create(id=1)
    columns = FooterColumn.objects.all().prefetch_related('links').order_by('order', 'id')
    socials = FooterSocialLink.objects.all().order_by('order', 'id')
    return render(request, 'contentcms/footer_settings.html', {
        'active': 'footer_settings',
        'footer': footer,
        'columns': columns,
        'socials': socials,
    })


@content_admin_required
@require_POST
def save_footer_settings_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        footer, _ = FooterSettings.objects.get_or_create(id=1)
        if 'logo_image_url' in data:
            footer.logo_image_url = data.get('logo_image_url', '').strip()
        if 'logo_width' in data:
            footer.logo_width = data.get('logo_width', '180px').strip()
        if 'logo_height' in data:
            footer.logo_height = data.get('logo_height', 'auto').strip()
        if 'logo_fit' in data:
            footer.logo_fit = data.get('logo_fit', 'contain').strip()
        if 'description' in data:
            footer.description = data.get('description', '').strip()
        if 'tagline' in data:
            footer.tagline = data.get('tagline', '').strip()
        if 'copyright_text' in data:
            footer.copyright_text = data.get('copyright_text', '').strip()
        footer.save()
        return JsonResponse({'success': True, 'message': 'Footer settings updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_footer_column_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        col_id = data.get('id')
        col = get_object_or_404(FooterColumn, id=col_id) if col_id else FooterColumn()
        title = data.get('title', '').strip()
        if not title:
            return JsonResponse({'success': False, 'error': 'Column title is required.'}, status=400)
        col.title = title
        col.order = int(data.get('order', 0))
        if 'is_active' in data:
            col.is_active = bool(data.get('is_active'))
        col.save()
        return JsonResponse({'success': True, 'message': 'Footer column saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_footer_column_api(request, column_id):
    try:
        col = get_object_or_404(FooterColumn, id=column_id)
        col.delete()
        return JsonResponse({'success': True, 'message': 'Footer column deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_footer_link_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        link_id = data.get('id')
        link = get_object_or_404(FooterColumnLink, id=link_id) if link_id else FooterColumnLink()
        column_id = data.get('column_id')
        if not column_id and not link_id:
            return JsonResponse({'success': False, 'error': 'Column ID is required.'}, status=400)
        if column_id:
            link.column = get_object_or_404(FooterColumn, id=column_id)
        title = data.get('title', '').strip()
        url = data.get('url', '').strip()
        if not title or not url:
            return JsonResponse({'success': False, 'error': 'Title and URL are required.'}, status=400)
        link.title = title
        link.url = url
        link.is_external = bool(data.get('is_external', False))
        link.order = int(data.get('order', 0))
        if 'is_active' in data:
            link.is_active = bool(data.get('is_active'))
        link.save()
        return JsonResponse({'success': True, 'message': 'Footer link saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_footer_link_api(request, link_id):
    try:
        link = get_object_or_404(FooterColumnLink, id=link_id)
        link.delete()
        return JsonResponse({'success': True, 'message': 'Footer link deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_footer_link_api(request, link_id):
    try:
        link = get_object_or_404(FooterColumnLink, id=link_id)
        link.is_active = not link.is_active
        link.save()
        status_text = "Active (Visible)" if link.is_active else "Inactive (Hidden)"
        return JsonResponse({'success': True, 'is_active': link.is_active, 'message': f"Link '{link.title}' is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_footer_social_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        social_id = data.get('id')
        soc = get_object_or_404(FooterSocialLink, id=social_id) if social_id else FooterSocialLink()
        platform = data.get('platform', '').strip()
        url = data.get('url', '').strip()
        if not platform or not url:
            return JsonResponse({'success': False, 'error': 'Platform and URL are required.'}, status=400)
        soc.platform = platform
        soc.icon_class = data.get('icon_class', 'fa-brands fa-x-twitter').strip()
        soc.url = url
        soc.order = int(data.get('order', 0))
        if 'is_active' in data:
            soc.is_active = bool(data.get('is_active'))
        soc.save()
        return JsonResponse({'success': True, 'message': 'Social link saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_footer_social_api(request, social_id):
    try:
        soc = get_object_or_404(FooterSocialLink, id=social_id)
        soc.delete()
        return JsonResponse({'success': True, 'message': 'Social link deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_footer_social_api(request, social_id):
    try:
        soc = get_object_or_404(FooterSocialLink, id=social_id)
        soc.is_active = not soc.is_active
        soc.save()
        status_text = "Active (Visible)" if soc.is_active else "Inactive (Hidden)"
        return JsonResponse({'success': True, 'is_active': soc.is_active, 'message': f"Social link '{soc.platform}' is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


# ─────────────────────────────────────────────────────────────
# STANDALONE PAGES: FAQ PAGE MANAGER
# ─────────────────────────────────────────────────────────────

def _ensure_default_faqs():
    """Seed high-quality default FAQs for all 16 questions if missing."""
    default_items = [
        {
            "question": "What is Axom AI and who is it built for?",
            "answer": "Axom AI is Assam's premier artificial intelligence platform designed specifically for students, educators, writers, freelancers, businesses, and developers in Northeast India. It provides native Assamese chat, AI writing, PDF document analysis, FLUX image generation, and coding assistance tailored for regional workflows.",
            "category": "general",
            "order": 1,
            "show_on_homepage": True,
        },
        {
            "question": "How do I start using Axom AI?",
            "answer": "You can start completely free! Simply click 'Open Chat' or 'Sign in' at the top right of the website, create your account with your email or Google login, and immediately begin chatting with AI or using our 12+ creative tools.",
            "category": "general",
            "order": 2,
            "show_on_homepage": True,
        },
        {
            "question": "Do I need any technical or programming knowledge to use Axom AI?",
            "answer": "Not at all. Axom AI is designed with an intuitive, modern interface. You can type in natural English, Assamese (অসমীয়া), or Romanized Assamese (e.g. 'Mur eta essay likhi diya') and the AI will understand and respond naturally.",
            "category": "general",
            "order": 3,
            "show_on_homepage": False,
        },
        {
            "question": "Which AI models power Axom AI?",
            "answer": "Axom AI leverages world-class state-of-the-art models including Gemini 2.5 Pro / Flash for reasoning and web search, FLUX and Pollinations for high-definition image generation, Claude 3.5 Sonnet for advanced code writing, and fine-tuned IndicTrans2 models for high-accuracy Assamese translations.",
            "category": "features",
            "order": 4,
            "show_on_homepage": True,
        },
        {
            "question": "What types of documents can I upload and summarize?",
            "answer": "You can upload PDF files, Microsoft Word (.docx), Excel spreadsheets (.xlsx, .csv), plain text, and images. Axom AI extracts the text, answers questions based on your document, and generates executive summaries or translations.",
            "category": "features",
            "order": 5,
            "show_on_homepage": False,
        },
        {
            "question": "How does live Web Search work in Axom AI?",
            "answer": "When you ask time-sensitive questions or regional inquiries (such as current news, exam schedules, government schemes in Assam, or local events), Axom AI performs real-time web retrieval via Tavily Search and synthesizes up-to-date answers with cited sources.",
            "category": "features",
            "order": 6,
            "show_on_homepage": False,
        },
        {
            "question": "Can I generate AI art and images with Axom AI?",
            "answer": "Yes! Our Image Generator tool lets you create photorealistic portraits, cinematic landscapes, Assamese cultural art, logos, and marketing creatives using top text-to-image models including FLUX.1 and Gemini Imagen.",
            "category": "features",
            "order": 7,
            "show_on_homepage": False,
        },
        {
            "question": "How accurate is Axom AI in Assamese (অসমীয়া)?",
            "answer": "Axom AI uses dedicated regional fine-tuning and Indic language benchmarks to deliver natural, grammatically sound Assamese text without robotic or literal translation errors. It understands idioms, regional proverbs, and local Assam context.",
            "category": "features",
            "order": 8,
            "show_on_homepage": True,
        },
        {
            "question": "Can I write in English and get responses in Assamese (or vice-versa)?",
            "answer": "Absolutely! You can prompt in English and ask the AI to answer in Assamese, or paste Assamese text and receive English summaries. You can also mix languages freely in the same conversation.",
            "category": "features",
            "order": 9,
            "show_on_homepage": False,
        },
        {
            "question": "How does the monthly word quota and free tier work?",
            "answer": "Every free and paid plan includes a generous monthly word limit. Each prompt and AI response counts toward your quota. Your quota automatically resets on the 1st day of every calendar month, and you can track your live balance in your user dashboard.",
            "category": "pricing",
            "order": 10,
            "show_on_homepage": True,
        },
        {
            "question": "What payment methods do you accept?",
            "answer": "We accept all major Indian payment methods via Razorpay, including UPI (Google Pay, PhonePe, Paytm, BHIM), Credit/Debit Cards (Visa, MasterCard, RuPay), Net Banking across 50+ banks, and popular digital wallets.",
            "category": "pricing",
            "order": 11,
            "show_on_homepage": True,
        },
        {
            "question": "Can I upgrade, downgrade, or cancel my subscription anytime?",
            "answer": "Yes, there are no lock-ins. You can upgrade or cancel your plan at any time from your Account Settings. If you cancel, your premium benefits remain active until the end of your current billing cycle.",
            "category": "pricing",
            "order": 12,
            "show_on_homepage": False,
        },
        {
            "question": "Is my personal data and document content kept confidential?",
            "answer": "Yes, user privacy is our highest priority. All communication is encrypted via 256-bit SSL/TLS in transit and encrypted at rest. We do not sell your personal data or use your private documents to train public third-party models.",
            "category": "privacy",
            "order": 13,
            "show_on_homepage": True,
        },
        {
            "question": "Can I delete my chat history and uploaded files?",
            "answer": "Yes. You can delete individual chats, clear your full history, or purge uploaded documents anytime directly from the chat interface and dashboard.",
            "category": "privacy",
            "order": 14,
            "show_on_homepage": False,
        },
        {
            "question": "How can I contact customer support if I face an issue?",
            "answer": "You can reach our support team via email at support@axomai.co.in or samarjitkashyp@axomai.co.in. Paid plan users also enjoy priority WhatsApp support and dedicated account management.",
            "category": "general",
            "order": 15,
            "show_on_homepage": False,
        },
        {
            "question": "What should I do if I forget my password or cannot log in?",
            "answer": "Click 'Sign in' and select 'Forgot Password' on the login page. Enter your registered email address to receive an instant password reset link. If you signed up via Google, simply click 'Continue with Google'.",
            "category": "general",
            "order": 16,
            "show_on_homepage": False,
        },
    ]
    for item in default_items:
        # Check if question already exists
        if not LandingFAQ.objects.filter(question__iexact=item["question"]).exists():
            LandingFAQ.objects.create(
                question=item["question"],
                answer=item["answer"],
                category=item["category"],
                order=item["order"],
                show_on_homepage=item.get("show_on_homepage", False),
                is_active=True,
            )


@content_admin_required
def faq_manager_page(request):
    _ensure_default_faqs()
    config = FAQPageConfig.objects.first()
    if not config:
        config = FAQPageConfig.objects.create()
    faqs = LandingFAQ.objects.all().order_by('order', 'id')
    return render(request, 'contentcms/faq_manager.html', {
        'active': 'pages_faq',
        'config': config,
        'faqs': faqs,
    })


@content_admin_required
@require_POST
def save_faq_page_config_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = FAQPageConfig.objects.first()
        if not config:
            config = FAQPageConfig()
        config.badge = data.get('badge', 'Help Center & FAQs').strip()
        config.title_prefix = data.get('title_prefix', 'Frequently Asked').strip()
        config.title_highlight = data.get('title_highlight', 'Questions').strip()
        config.subheading = data.get('subheading', '').strip()
        config.search_placeholder = data.get('search_placeholder', '').strip()
        config.meta_title = data.get('meta_title', 'FAQs & Help Center — Axom AI').strip()
        if 'meta_description' in data:
            config.meta_description = data.get('meta_description', '').strip()
        if 'og_image_url' in data:
            config.og_image_url = data.get('og_image_url', '').strip()
        config.support_box_title = data.get('support_box_title', 'Still have questions?').strip()
        config.support_box_desc = data.get('support_box_desc', '').strip()
        config.support_button_text = data.get('support_button_text', 'Contact Support').strip()
        config.support_button_url = data.get('support_button_url', 'https://user.axomai.co.in/support/').strip()
        config.chat_button_text = data.get('chat_button_text', 'Ask Axom AI').strip()
        config.chat_button_url = data.get('chat_button_url', 'https://chat.axomai.co.in').strip()
        config.save()
        return JsonResponse({'success': True, 'message': 'FAQ Page configuration saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_faq_item_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        faq_id = data.get('id')
        faq = get_object_or_404(LandingFAQ, id=faq_id) if faq_id else LandingFAQ()
        question = data.get('question', '').strip()
        answer = data.get('answer', '').strip()
        if not question or not answer:
            return JsonResponse({'success': False, 'error': 'Question and answer are required.'}, status=400)
        faq.question = question
        faq.answer = answer
        faq.category = data.get('category', 'general')
        faq.order = int(data.get('order', 0))
        if 'show_on_homepage' in data:
            faq.show_on_homepage = bool(data.get('show_on_homepage'))
        if 'is_active' in data:
            faq.is_active = bool(data.get('is_active'))
        faq.save()
        return JsonResponse({'success': True, 'message': 'FAQ question saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


# Aliases for backwards compatibility
save_faq_api = save_faq_item_api


@content_admin_required
@require_POST
def delete_faq_item_api(request, faq_id):
    try:
        faq = get_object_or_404(LandingFAQ, id=faq_id)
        faq.delete()
        return JsonResponse({'success': True, 'message': 'FAQ question deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


delete_faq_api = delete_faq_item_api


@content_admin_required
@require_POST
def toggle_faq_homepage_api(request, faq_id):
    try:
        faq = get_object_or_404(LandingFAQ, id=faq_id)
        faq.show_on_homepage = not faq.show_on_homepage
        faq.save()
        status_text = "Shown on Homepage" if faq.show_on_homepage else "Hidden from Homepage"
        return JsonResponse({'success': True, 'show_on_homepage': faq.show_on_homepage, 'message': f"Question is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_faq_status_api(request, faq_id):
    try:
        faq = get_object_or_404(LandingFAQ, id=faq_id)
        faq.is_active = not faq.is_active
        faq.save()
        status_text = "Active (Visible)" if faq.is_active else "Inactive (Hidden)"
        return JsonResponse({'success': True, 'is_active': faq.is_active, 'message': f"Question is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
def about_editor(request):
    """Dynamic About Us Page Editor for Content CMS."""
    config = AboutPageConfig.objects.first()
    if not config:
        config = AboutPageConfig.objects.create()
    return render(request, 'contentcms/about_editor.html', {
        'active': 'pages_about',
        'config': config,
    })


@content_admin_required
@require_POST
def save_about_page_api(request):
    """AJAX API to save all dynamic fields for About Us Page."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = AboutPageConfig.objects.first()
        if not config:
            config = AboutPageConfig.objects.create()

        # Hero Section
        if 'badge_text' in data:
            config.badge_text = data.get('badge_text', '').strip()
        if 'main_heading_prefix' in data:
            config.main_heading_prefix = data.get('main_heading_prefix', '').strip()
        if 'main_heading_highlight' in data:
            config.main_heading_highlight = data.get('main_heading_highlight', '').strip()
        if 'main_heading_suffix' in data:
            config.main_heading_suffix = data.get('main_heading_suffix', '').strip()
        if 'subheading_english' in data:
            config.subheading_english = data.get('subheading_english', '').strip()
        if 'subheading_assamese' in data:
            config.subheading_assamese = data.get('subheading_assamese', '').strip()

        # Key Metrics / Stats
        if 'stat_1_val' in data:
            config.stat_1_val = data.get('stat_1_val', '').strip()
        if 'stat_1_label' in data:
            config.stat_1_label = data.get('stat_1_label', '').strip()
        if 'stat_2_val' in data:
            config.stat_2_val = data.get('stat_2_val', '').strip()
        if 'stat_2_label' in data:
            config.stat_2_label = data.get('stat_2_label', '').strip()
        if 'stat_3_val' in data:
            config.stat_3_val = data.get('stat_3_val', '').strip()
        if 'stat_3_label' in data:
            config.stat_3_label = data.get('stat_3_label', '').strip()
        if 'stat_4_val' in data:
            config.stat_4_val = data.get('stat_4_val', '').strip()
        if 'stat_4_label' in data:
            config.stat_4_label = data.get('stat_4_label', '').strip()

        # CTA
        if 'cta_primary_text' in data:
            config.cta_primary_text = data.get('cta_primary_text', '').strip()
        if 'cta_primary_url' in data:
            config.cta_primary_url = data.get('cta_primary_url', '').strip()

        # GEO Entity Factsheet
        if 'entity_badge' in data:
            config.entity_badge = data.get('entity_badge', '').strip()
        if 'entity_title' in data:
            config.entity_title = data.get('entity_title', '').strip()
        if 'entity_definition' in data:
            config.entity_definition = data.get('entity_definition', '').strip()
        if 'fact_entity_name' in data:
            config.fact_entity_name = data.get('fact_entity_name', '').strip()
        if 'fact_official_url' in data:
            config.fact_official_url = data.get('fact_official_url', '').strip()
        if 'fact_headquarters' in data:
            config.fact_headquarters = data.get('fact_headquarters', '').strip()
        if 'fact_founder' in data:
            config.fact_founder = data.get('fact_founder', '').strip()
        if 'fact_languages' in data:
            config.fact_languages = data.get('fact_languages', '').strip()
        if 'fact_architecture' in data:
            config.fact_architecture = data.get('fact_architecture', '').strip()
        if 'fact_coverage' in data:
            config.fact_coverage = data.get('fact_coverage', '').strip()

        # Why Assam Needs AI
        if 'why_badge' in data:
            config.why_badge = data.get('why_badge', '').strip()
        if 'why_title' in data:
            config.why_title = data.get('why_title', '').strip()
        if 'why_subheading' in data:
            config.why_subheading = data.get('why_subheading', '').strip()
        if 'why_card_1_title' in data:
            config.why_card_1_title = data.get('why_card_1_title', '').strip()
        if 'why_card_1_desc' in data:
            config.why_card_1_desc = data.get('why_card_1_desc', '').strip()
        if 'why_card_2_title' in data:
            config.why_card_2_title = data.get('why_card_2_title', '').strip()
        if 'why_card_2_desc' in data:
            config.why_card_2_desc = data.get('why_card_2_desc', '').strip()
        if 'why_card_3_title' in data:
            config.why_card_3_title = data.get('why_card_3_title', '').strip()
        if 'why_card_3_desc' in data:
            config.why_card_3_desc = data.get('why_card_3_desc', '').strip()

        # Four Technological Pillars
        if 'pillars_badge' in data:
            config.pillars_badge = data.get('pillars_badge', '').strip()
        if 'pillars_title' in data:
            config.pillars_title = data.get('pillars_title', '').strip()
        if 'pillar_1_title' in data:
            config.pillar_1_title = data.get('pillar_1_title', '').strip()
        if 'pillar_1_desc' in data:
            config.pillar_1_desc = data.get('pillar_1_desc', '').strip()
        if 'pillar_2_title' in data:
            config.pillar_2_title = data.get('pillar_2_title', '').strip()
        if 'pillar_2_desc' in data:
            config.pillar_2_desc = data.get('pillar_2_desc', '').strip()
        if 'pillar_3_title' in data:
            config.pillar_3_title = data.get('pillar_3_title', '').strip()
        if 'pillar_3_desc' in data:
            config.pillar_3_desc = data.get('pillar_3_desc', '').strip()
        if 'pillar_4_title' in data:
            config.pillar_4_title = data.get('pillar_4_title', '').strip()
        if 'pillar_4_desc' in data:
            config.pillar_4_desc = data.get('pillar_4_desc', '').strip()

        # Founder Section
        if 'founder_badge' in data:
            config.founder_badge = data.get('founder_badge', '').strip()
        if 'founder_name' in data:
            config.founder_name = data.get('founder_name', '').strip()
        if 'founder_title' in data:
            config.founder_title = data.get('founder_title', '').strip()
        if 'founder_quote_title' in data:
            config.founder_quote_title = data.get('founder_quote_title', '').strip()
        if 'founder_quote' in data:
            config.founder_quote = data.get('founder_quote', '').strip()
        if 'founder_email' in data:
            config.founder_email = data.get('founder_email', '').strip()

        # Bottom CTA Section
        if 'cta_badge' in data:
            config.cta_badge = data.get('cta_badge', '').strip()
        if 'cta_title' in data:
            config.cta_title = data.get('cta_title', '').strip()
        if 'cta_desc' in data:
            config.cta_desc = data.get('cta_desc', '').strip()
        if 'cta_btn_text' in data:
            config.cta_btn_text = data.get('cta_btn_text', '').strip()
        if 'cta_btn_url' in data:
            config.cta_btn_url = data.get('cta_btn_url', '').strip()

        # SEO & Meta
        if 'meta_title' in data:
            config.meta_title = data.get('meta_title', '').strip()
        if 'meta_description' in data:
            config.meta_description = data.get('meta_description', '').strip()
        if 'meta_keywords' in data:
            config.meta_keywords = data.get('meta_keywords', '').strip()
        if 'og_image_url' in data:
            config.og_image_url = data.get('og_image_url', '').strip()

        config.save()
        return JsonResponse({'success': True, 'message': 'About Us Page settings updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


def _ensure_word_to_pdf_defaults(config):
    """Seed the 9 standard Word to PDF FAQs if none exist."""
    if WordToPdfFAQ.objects.filter(tool_config=config).count() == 0 and WordToPdfFAQ.objects.count() == 0:
        default_faqs = [
            (
                'How do I convert Word to PDF online for free?',
                'Simply drag and drop or upload your Microsoft Word file (.docx or .doc) into the Axom AI converter box above. You can preview the document immediately. Click "Convert to PDF Now", and within seconds, your high-resolution, fully formatted PDF will be ready to download. No registration, login, or payment is required.',
                1
            ),
            (
                'How many files can I convert for free per day?',
                'Free users can convert up to 20 Word documents per day with zero watermarks and full quality preservation. If you need to convert more than 20 files daily or convert multiple files at once, you can upgrade to an Axom AI Premium subscription for unlimited access and Pro Batch Mode.',
                2
            ),
            (
                'Can I convert multiple Word documents at once (Batch Conversion)?',
                'Yes! Axom AI Premium subscribers have access to Pro Batch Mode, which allows you to upload and convert up to 20 Word documents simultaneously with a single click. All converted PDFs are automatically packaged into a high-speed ZIP download.',
                3
            ),
            (
                'Will converting Word to PDF alter my original formatting, fonts, or tables?',
                'No. Axom AI utilizes advanced layout preservation algorithms that retain your exact font families, text margins, bullet hierarchies, tables, image placements, headers, and footers. The converted PDF looks identical to your original Word document.',
                4
            ),
            (
                'Is it safe to convert sensitive or confidential Word documents on Axom AI?',
                'Yes, completely. Security and privacy are foundational to Axom AI. All files are transferred using 256-bit SSL encryption. Documents are processed in isolated, transient memory buffers and are automatically and permanently deleted from our servers right after conversion. We never store, read, or share your document data.',
                5
            ),
            (
                'What Word and document formats are supported?',
                'Axom AI supports modern Microsoft Word (.docx), legacy Word (.doc), Rich Text Format (.rtf), OpenDocument Text (.odt), Markdown (.md), and plain text (.txt) files up to 25 MB in size.',
                6
            ),
            (
                'Does Axom AI add any watermark to the converted PDF?',
                'No. Unlike other converters that place promotional stamps or watermarks on your files unless you buy a subscription, Axom AI produces 100% clean, watermark-free PDFs suitable for legal, academic, professional, and corporate use.',
                7
            ),
            (
                'Can I convert Word to PDF on my mobile phone (Android or iPhone)?',
                'Yes. Axom AI Word to PDF Converter is fully responsive and optimized for mobile browsers including Chrome, Safari, Firefox, and Edge on iOS and Android devices. No app installation is required.',
                8
            ),
            (
                'How does Axom AI compare to Adobe Acrobat or Smallpdf?',
                'Axom AI offers generous free daily allowances (20 files/day), lossless typography fidelity, and instant batch conversion for Pro members without annoying ads or complex installation.',
                9
            ),
        ]
        for q, a, order in default_faqs:
            WordToPdfFAQ.objects.create(
                tool_config=config,
                question=q,
                answer=a,
                order=order,
                is_active=True
            )


@content_admin_required
@ensure_csrf_cookie
def converter_tool_editor(request, tool_slug):
    """Admin page to manage all dynamic settings and FAQs for any Converter tool."""
    if tool_slug not in CONVERTER_TOOLS_METADATA:
        tool_slug = 'word-to-pdf'

    config = ensure_converter_tool_defaults(tool_slug)
    faqs = ConverterToolFAQ.objects.filter(tool_config=config).order_by('order', 'id')
    tool_meta = CONVERTER_TOOLS_METADATA.get(tool_slug, {
        'name': config.tool_name,
        'icon': 'fa-solid fa-file-pdf text-red-400',
        'badge': 'Hero, How-To, Specs & FAQs',
        'target_url': f'https://axomai.co.in/tools/{tool_slug}',
    })

    return render(request, 'contentcms/converter_tool_editor.html', {
        'active': f'tools_{tool_slug.replace("-", "_")}',
        'tool_slug': tool_slug,
        'tool_meta': tool_meta,
        'config': config,
        'faqs': faqs,
    })


@content_admin_required
@require_POST
def save_converter_tool_api(request, tool_slug):
    """AJAX API to save all dynamic fields for a Converter Tool."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_converter_tool_defaults(tool_slug)

        # Hero & Converter
        if 'hero_badge_text' in data:
            config.hero_badge_text = data.get('hero_badge_text', '').strip()
        if 'hero_heading_prefix' in data:
            config.hero_heading_prefix = data.get('hero_heading_prefix', '').strip()
        if 'hero_heading_highlight' in data:
            config.hero_heading_highlight = data.get('hero_heading_highlight', '').strip()
        if 'hero_heading_suffix' in data:
            config.hero_heading_suffix = data.get('hero_heading_suffix', '').strip()
        if 'hero_description' in data:
            config.hero_description = data.get('hero_description', '').strip()
        if 'free_daily_limit' in data:
            try:
                config.free_daily_limit = int(data.get('free_daily_limit', 20))
            except (ValueError, TypeError):
                pass
        if 'pro_batch_limit' in data:
            try:
                config.pro_batch_limit = int(data.get('pro_batch_limit', 20))
            except (ValueError, TypeError):
                pass
        if 'max_file_size_mb' in data:
            try:
                config.max_file_size_mb = int(data.get('max_file_size_mb', 25))
            except (ValueError, TypeError):
                pass

        # How it works (3 Steps)
        if 'how_it_works_title' in data:
            config.how_it_works_title = data.get('how_it_works_title', '').strip()
        if 'how_it_works_subheading' in data:
            config.how_it_works_subheading = data.get('how_it_works_subheading', '').strip()
        if 'step_1_title' in data:
            config.step_1_title = data.get('step_1_title', '').strip()
        if 'step_1_desc' in data:
            config.step_1_desc = data.get('step_1_desc', '').strip()
        if 'step_2_title' in data:
            config.step_2_title = data.get('step_2_title', '').strip()
        if 'step_2_desc' in data:
            config.step_2_desc = data.get('step_2_desc', '').strip()
        if 'step_3_title' in data:
            config.step_3_title = data.get('step_3_title', '').strip()
        if 'step_3_desc' in data:
            config.step_3_desc = data.get('step_3_desc', '').strip()

        # Benefits (6 Cards)
        if 'why_title' in data:
            config.why_title = data.get('why_title', '').strip()
        if 'why_subheading' in data:
            config.why_subheading = data.get('why_subheading', '').strip()
        for i in range(1, 7):
            t_key = f'benefit_{i}_title'
            d_key = f'benefit_{i}_desc'
            if t_key in data:
                setattr(config, t_key, data.get(t_key, '').strip())
            if d_key in data:
                setattr(config, d_key, data.get(d_key, '').strip())

        # Comparison Matrix
        if 'comparison_badge' in data:
            config.comparison_badge = data.get('comparison_badge', '').strip()
        if 'comparison_title' in data:
            config.comparison_title = data.get('comparison_title', '').strip()
        if 'comparison_subheading' in data:
            config.comparison_subheading = data.get('comparison_subheading', '').strip()
        if 'comparison_matrix_json' in data:
            config.comparison_matrix_json = data.get('comparison_matrix_json', '').strip()

        # Technical Specifications
        if 'tech_spec_title' in data:
            config.tech_spec_title = data.get('tech_spec_title', '').strip()
        if 'tech_spec_inputs' in data:
            config.tech_spec_inputs = data.get('tech_spec_inputs', '').strip()
        if 'tech_spec_output' in data:
            config.tech_spec_output = data.get('tech_spec_output', '').strip()
        if 'tech_spec_max_size' in data:
            config.tech_spec_max_size = data.get('tech_spec_max_size', '').strip()
        if 'tech_spec_security' in data:
            config.tech_spec_security = data.get('tech_spec_security', '').strip()

        # FAQ Section Header
        if 'faq_section_title' in data:
            config.faq_section_title = data.get('faq_section_title', '').strip()
        if 'faq_section_subheading' in data:
            config.faq_section_subheading = data.get('faq_section_subheading', '').strip()

        # Bottom CTA Banner
        if 'cta_title' in data:
            config.cta_title = data.get('cta_title', '').strip()
        if 'cta_desc' in data:
            config.cta_desc = data.get('cta_desc', '').strip()
        if 'cta_btn_primary_text' in data:
            config.cta_btn_primary_text = data.get('cta_btn_primary_text', '').strip()
        if 'cta_btn_primary_url' in data:
            config.cta_btn_primary_url = data.get('cta_btn_primary_url', '').strip()
        if 'cta_btn_secondary_text' in data:
            config.cta_btn_secondary_text = data.get('cta_btn_secondary_text', '').strip()
        if 'cta_btn_secondary_url' in data:
            config.cta_btn_secondary_url = data.get('cta_btn_secondary_url', '').strip()

        # SEO & Meta
        if 'meta_title' in data:
            config.meta_title = data.get('meta_title', '').strip()
        if 'meta_description' in data:
            config.meta_description = data.get('meta_description', '').strip()
        if 'meta_keywords' in data:
            config.meta_keywords = data.get('meta_keywords', '').strip()
        if 'canonical_url' in data:
            config.canonical_url = data.get('canonical_url', '').strip()
        if 'og_image_url' in data:
            config.og_image_url = data.get('og_image_url', '').strip()

        config.save()
        return JsonResponse({'success': True, 'message': f'{config.tool_name} settings saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_converter_tool_faq_api(request, tool_slug):
    """AJAX API to create or edit a Converter Tool FAQ."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        faq_id = data.get('id')
        question = data.get('question', '').strip()
        answer = data.get('answer', '').strip()
        order = int(data.get('order', 0))
        is_active = bool(data.get('is_active', True))

        if not question or not answer:
            return JsonResponse({'success': False, 'error': 'Question and answer are required.'}, status=400)

        config = ensure_converter_tool_defaults(tool_slug)

        if faq_id:
            faq = get_object_or_404(ConverterToolFAQ, id=faq_id, tool_config=config)
            faq.question = question
            faq.answer = answer
            faq.order = order
            faq.is_active = is_active
            faq.save()
        else:
            faq = ConverterToolFAQ.objects.create(
                tool_config=config,
                question=question,
                answer=answer,
                order=order,
                is_active=is_active
            )

        return JsonResponse({
            'success': True,
            'faq': {
                'id': faq.id,
                'question': faq.question,
                'answer': faq.answer,
                'order': faq.order,
                'is_active': faq.is_active,
            }
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_converter_tool_faq_api(request, tool_slug, faq_id):
    """AJAX API to delete a Converter Tool FAQ."""
    try:
        config = ensure_converter_tool_defaults(tool_slug)
        faq = get_object_or_404(ConverterToolFAQ, id=faq_id, tool_config=config)
        faq.delete()
        return JsonResponse({'success': True, 'message': 'FAQ deleted successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def upload_converter_tool_og_image_api(request, tool_slug=None):
    """
    Universal image upload for Page SEO & Social Share Cards.
    Automatically resizes & converts any uploaded image to EXACT 1200 x 630 pixels
    (the universal OpenGraph / Twitter Card standard).
    """
    try:
        uploaded_file = (
            request.FILES.get('image') or 
            request.FILES.get('file') or 
            request.FILES.get('og_image')
        )
        if not uploaded_file:
            return JsonResponse({'success': False, 'error': 'No image file provided for upload.'}, status=400)

        # Validate file extension
        ext = os.path.splitext(uploaded_file.name)[1].lower()
        allowed_exts = {'.jpg', '.jpeg', '.png', '.webp', '.avif', '.jfif', '.bmp', '.tiff', '.gif'}
        if ext not in allowed_exts:
            return JsonResponse({
                'success': False,
                'error': f'Unsupported format "{ext}". Supported: JPG, PNG, WEBP, AVIF, GIF, BMP, TIFF.'
            }, status=400)

        # Max file size: 25MB
        if uploaded_file.size > 25 * 1024 * 1024:
            return JsonResponse({'success': False, 'error': 'File exceeds maximum upload limit of 25MB.'}, status=400)

        fit_mode = (request.POST.get('fit_mode') or 'cover').strip().lower()

        # Open image and normalize EXIF orientation
        img = Image.open(uploaded_file)
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass

        target_w, target_h = 1200, 630

        # Handle alpha channels (RGBA, LA, or palette with transparency)
        if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
            img = img.convert('RGBA')
            bg = Image.new('RGBA', img.size, (15, 23, 42, 255))  # Axom AI Dark Slate (#0f172a)
            bg.paste(img, mask=img.split()[3])
            rgb_img = bg.convert('RGB')
        else:
            rgb_img = img.convert('RGB')

        # Convert to exact 1200 x 630 dimensions
        if fit_mode == 'contain':
            # Smart Contain: Scale original cleanly to fit inside 1200x630,
            # with the background filled by a darkened, blurred version of the image
            canvas = Image.new('RGB', (target_w, target_h), (15, 23, 42))

            # Background: blurred version of the image
            bg_cover = ImageOps.fit(rgb_img, (target_w, target_h), method=Image.Resampling.BILINEAR)
            bg_blurred = bg_cover.filter(ImageFilter.GaussianBlur(radius=25))
            bg_blurred = ImageEnhance.Brightness(bg_blurred).enhance(0.5)
            canvas.paste(bg_blurred, (0, 0))

            # Foreground: fit cleanly within margins
            margin = 30
            max_inner_w = target_w - (margin * 2)
            max_inner_h = target_h - (margin * 2)
            orig_aspect = rgb_img.width / rgb_img.height

            if orig_aspect > (max_inner_w / max_inner_h):
                fg_w = max_inner_w
                fg_h = int(fg_w / orig_aspect)
            else:
                fg_h = max_inner_h
                fg_w = int(fg_h * orig_aspect)

            fg_resized = rgb_img.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
            pos_x = (target_w - fg_w) // 2
            pos_y = (target_h - fg_h) // 2
            canvas.paste(fg_resized, (pos_x, pos_y))
            final_img = canvas
        else:
            # Default 'cover': Sharp Lanczos center crop filling exact 1200x630
            final_img = ImageOps.fit(
                rgb_img,
                (target_w, target_h),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5)
            )

        # Compress & Optimize for SEO / Social Media
        out_buf = BytesIO()
        final_img.save(
            out_buf,
            format='JPEG',
            quality=90,
            optimize=True,
            progressive=True
        )
        file_bytes = out_buf.getvalue()

        # Save to storage
        resolved_slug = tool_slug or request.POST.get('tool_slug') or 'tool'
        slug_clean = slugify(resolved_slug) or 'seo'
        file_id = uuid.uuid4().hex[:8]
        filename = f"cms/og_images/{slug_clean}_og_{file_id}.jpg"
        saved_rel_path = default_storage.save(filename, ContentFile(file_bytes))

        # Absolute URL
        full_url = f"https://axomai.co.in/media/{saved_rel_path}"

        # Update specific models directly if known slug
        if resolved_slug == 'about':
            cfg = AboutPageConfig.objects.first() or AboutPageConfig.objects.create()
            cfg.og_image_url = full_url
            cfg.save(update_fields=['og_image_url', 'updated_at'])
        elif resolved_slug in ('use-cases', 'usecases'):
            cfg = ensure_usecases_defaults()
            cfg.og_image_url = full_url
            cfg.save(update_fields=['og_image_url', 'updated_at'])
        elif resolved_slug == 'faq':
            cfg = FAQPageConfig.objects.first() or FAQPageConfig.objects.create()
            cfg.og_image_url = full_url
            cfg.save(update_fields=['og_image_url', 'updated_at'])
        elif resolved_slug == 'contact':
            cfg = ensure_contact_defaults()
            cfg.og_image_url = full_url
            cfg.save(update_fields=['og_image_url', 'updated_at'])
        elif resolved_slug in ('privacy', 'privacy-policy'):
            cfg = ensure_privacy_defaults()
            cfg.og_image_url = full_url
            cfg.save(update_fields=['og_image_url', 'updated_at'])
        elif resolved_slug in ('terms', 'terms-of-service', 'terms-and-conditions'):
            cfg = ensure_terms_defaults()
            cfg.og_image_url = full_url
            cfg.save(update_fields=['og_image_url', 'updated_at'])
        elif resolved_slug in ('general-seo', 'seo') or request.POST.get('is_general_seo') == 'true':
            seo_setting, _ = SiteSEOSetting.objects.get_or_create(id=1)
            seo_setting.og_image_url = full_url
            seo_setting.save(update_fields=['og_image_url'])
        elif resolved_slug in CONVERTER_TOOLS_METADATA:
            tool_config = ensure_converter_tool_defaults(resolved_slug)
            tool_config.og_image_url = full_url
            tool_config.save(update_fields=['og_image_url', 'updated_at'])

        return JsonResponse({
            'success': True,
            'url': full_url,
            'relative_url': f"/media/{saved_rel_path}",
            'width': target_w,
            'height': target_h,
            'size_kb': round(len(file_bytes) / 1024, 1),
            'filename': os.path.basename(saved_rel_path),
            'message': f'Image converted to exact 1200×630 pixels ({round(len(file_bytes) / 1024, 1)} KB) and saved for SEO!'
        })

    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Image upload failed: {str(e)}'}, status=400)


@content_admin_required
@require_POST
def upload_about_og_image_api(request):
    return upload_converter_tool_og_image_api(request, 'about')


@content_admin_required
@require_POST
def upload_usecases_og_image_api(request):
    return upload_converter_tool_og_image_api(request, 'use-cases')


@content_admin_required
@require_POST
def upload_faq_og_image_api(request):
    return upload_converter_tool_og_image_api(request, 'faq')


@content_admin_required
@require_POST
def upload_privacy_og_image_api(request):
    return upload_converter_tool_og_image_api(request, 'privacy')


@content_admin_required
@require_POST
def upload_terms_og_image_api(request):
    return upload_converter_tool_og_image_api(request, 'terms')


@content_admin_required
@require_POST
def upload_seo_og_image_api(request):
    return upload_converter_tool_og_image_api(request, 'general-seo')



# Backward-compatible aliases for Word to PDF
@content_admin_required
@ensure_csrf_cookie
def word_to_pdf_editor(request):
    return converter_tool_editor(request, 'word-to-pdf')


@content_admin_required
@require_POST
def save_word_to_pdf_api(request):
    return save_converter_tool_api(request, 'word-to-pdf')


@content_admin_required
@require_POST
def save_word_to_pdf_faq_api(request):
    return save_converter_tool_faq_api(request, 'word-to-pdf')


@content_admin_required
@require_POST
def delete_word_to_pdf_faq_api(request, faq_id):
    return delete_converter_tool_faq_api(request, 'word-to-pdf', faq_id)


@content_admin_required
@require_POST
def upload_word_to_pdf_og_image_api(request):
    return upload_converter_tool_og_image_api(request, 'word-to-pdf')



def get_landing_content_payload():
    """Helper to return all CMS data in a clean dictionary for views.home_view."""
    _ensure_default_faqs()
    hero = SiteHeroConfig.objects.filter(is_active=True).first()
    banner = AnnouncementBanner.objects.filter(is_active=True).first()
    logos = list(PartnerLogo.objects.filter(is_active=True).values(
        'id', 'name', 'logo_image_url', 'website_url', 'order'
    ))
    raw_articles = InsightArticle.objects.filter(is_published=True).order_by('order', '-published_at')
    articles = []
    for art in raw_articles:
        link = art.external_link.strip() if art.external_link and art.external_link.strip().startswith('http') else f"/blog/{art.slug}/"
        articles.append({
            'id': art.id,
            'title': art.title,
            'slug': art.slug,
            'category': art.get_category_display() or art.category,
            'excerpt': art.excerpt,
            'content': art.content,
            'read_time': art.read_time,
            'cover_image_url': art.cover_image_url or '',
            'gradient_from': art.gradient_from,
            'gradient_to': art.gradient_to,
            'author_name': art.author_name,
            'external_link': link,
            'link': link,
            'published_at': art.published_at.strftime('%b %d, %Y') if art.published_at else '',
        })
    features = list(LandingFeature.objects.filter(is_active=True).values(
        'id', 'title', 'tagline', 'description', 'badge', 'icon_class', 'gradient_color', 'action_url'
    ))
    raw_usecases = LandingUseCase.objects.filter(is_active=True).order_by('order', 'id')
    usecases = []
    for u in raw_usecases:
        usecases.append({
            'id': u.id,
            'tab_title': u.tab_title,
            'audience_key': u.audience_key or u.tab_title.lower(),
            'icon_class': u.icon_class or 'fa-solid fa-graduation-cap',
            'order': u.order,
            'cards': [
                {
                    'title': u.card_1_title,
                    'desc': u.card_1_desc,
                    'icon': u.card_1_icon,
                    'color': u.card_1_color or 'text-fuchsia-400',
                },
                {
                    'title': u.card_2_title,
                    'desc': u.card_2_desc,
                    'icon': u.card_2_icon,
                    'color': u.card_2_color or 'text-purple-400',
                },
                {
                    'title': u.card_3_title,
                    'desc': u.card_3_desc,
                    'icon': u.card_3_icon,
                    'color': u.card_3_color or 'text-pink-400',
                },
            ]
        })

    testimonials = list(Testimonial.objects.filter(is_active=True).values(
        'id', 'name', 'role_designation', 'avatar_initials', 'quote_assamese', 'quote_english', 'rating'
    ))
    
    # Homepage FAQs (filtered by show_on_homepage and is_active)
    home_faqs = list(LandingFAQ.objects.filter(is_active=True, show_on_homepage=True).order_by('order', 'id').values(
        'id', 'question', 'answer', 'category'
    ))
    if not home_faqs:
        home_faqs = list(LandingFAQ.objects.filter(is_active=True).order_by('order', 'id').values(
            'id', 'question', 'answer', 'category'
        ))
    raw_plans = LandingPricingPlan.objects.filter(is_active=True).order_by('order', 'id')
    pricing_plans = []
    for p in raw_plans:
        pricing_plans.append({
            'id': p.id,
            'name': p.name,
            'plan_slug': p.plan_slug,
            'badge': p.badge,
            'icon_class': p.icon_class or 'fa-solid fa-sparkles',
            'color_class': p.color_class or 'text-gray-400',
            'desc': p.description,
            'monthlyPrice': p.monthly_price,
            'yearlyPrice': p.yearly_price,
            'monthlyWords': p.monthly_words,
            'cta': p.cta_text,
            'href': p.cta_url,
            'featured': p.is_featured,
            'features': p.get_features(),
            'order': p.order,
        })

    seo = SiteSEOSetting.objects.first()

    comparison_cats_qs = PricingComparisonCategory.objects.filter(is_active=True).prefetch_related('rows').order_by('order', 'id')
    comparison_categories = []
    for cat in comparison_cats_qs:
        rows = []
        for r in cat.rows.filter(is_active=True).order_by('order', 'id'):
            def _parse_val(v):
                if v.lower() == 'true':
                    return True
                elif v.lower() == 'false':
                    return False
                return v

            rows.append({
                'id': r.id,
                'feature': r.feature_name,
                'free': _parse_val(r.free_val),
                'starter': _parse_val(r.starter_val),
                'pro': _parse_val(r.pro_val),
                'business': _parse_val(r.business_val),
                'order': r.order,
            })
        comparison_categories.append({
            'id': cat.id,
            'category': cat.name,
            'order': cat.order,
            'items': rows
        })

    pricing_comparison = {
        'badge': hero.pricing_comparison_badge if hero else 'Full Plan Comparison',
        'title': hero.pricing_comparison_title if hero else 'Compare Every Feature Side-by-Side',
        'subheading': hero.pricing_comparison_subheading if hero else 'Detailed breakdown of models, tools, limits, and enterprise capabilities across all Axom AI tiers.',
        'active': hero.pricing_comparison_active if hero else True,
        'categories': comparison_categories,
    }

    return {
        'hero': hero,
        'banner': banner,
        'logos': logos,
        'logo_strip_headline': hero.logo_strip_headline if hero else 'Built with the best',
        'logo_strip_active': hero.logo_strip_active if hero else True,
        'explore': {
            'badge': hero.explore_badge if hero else 'Explore',
            'title_prefix': hero.explore_title_prefix if hero else 'A Complete AI Toolkit',
            'title_highlight': hero.explore_title_highlight if hero else 'for Modern Needs',
            'subheading': hero.explore_subheading if hero else 'Everything you need to be more productive, creative and informed — in one powerful platform.',
            'active': hero.explore_section_active if hero else True,
        },
        'usecases_header': {
            'badge': hero.usecases_badge if hero else 'Use Cases',
            'title_prefix': hero.usecases_title_prefix if hero else 'Built for',
            'title_highlight': hero.usecases_title_highlight if hero else 'Real People, Real Impact',
            'subheading': hero.usecases_subheading if hero else "Whoever you are, wherever you're from — Axom AI adapts to your work.",
            'active': hero.usecases_section_active if hero else True,
        },
        'testimonials_header': {
            'badge': hero.testimonials_badge if hero else 'Testimonials',
            'title_prefix': hero.testimonials_title_prefix if hero else 'Loved by Users',
            'title_highlight': hero.testimonials_title_highlight if hero else 'Across Assam',
            'subheading': hero.testimonials_subheading if hero else 'Real feedback and stories from everyday users, students and businesses.',
            'active': hero.testimonials_section_active if hero else True,
        },
        'pricing_header': {
            'badge': hero.pricing_badge if hero else 'Pricing',
            'title_prefix': hero.pricing_title_prefix if hero else 'Simple,',
            'title_highlight': hero.pricing_title_highlight if hero else 'Transparent Pricing',
            'subheading': hero.pricing_subheading if hero else 'Choose a plan that fits your needs. Upgrade or cancel anytime.',
            'yearly_discount_badge': hero.pricing_yearly_discount_badge if hero else 'Save 20%',
            'footer_note': hero.pricing_footer_note if hero else 'All prices in INR (includes GST). Secure Razorpay checkout — UPI · Cards · Netbanking · Wallets.',
            'glance_title': hero.pricing_glance_title if hero else 'Axom AI Pricing at a Glance',
            'glance_badge': hero.pricing_glance_badge if hero else 'Zero Foreign Markups',
            'glance_text': hero.pricing_glance_text if hero else '',
            'glance_active': hero.pricing_glance_active if hero else True,
            'active': hero.pricing_section_active if hero else True,
        },
        'pricing_comparison': pricing_comparison,
        'pricing_trust_cards': {
            'active': hero.pricing_trust_cards_active if hero else True,
            'card1': {
                'title': hero.pricing_trust_card1_title if hero else '100% Indian Payment Methods',
                'desc': hero.pricing_trust_card1_desc if hero else 'Pay seamlessly with Google Pay, PhonePe, Paytm, BHIM UPI, RuPay, Visa, MasterCard, and Netbanking from 50+ Indian banks.',
                'tags': [t.strip() for t in (hero.pricing_trust_card1_tags if hero else 'UPI Autopay, RuPay, Razorpay Secured').split(',') if t.strip()],
                'tags_raw': hero.pricing_trust_card1_tags if hero else 'UPI Autopay, RuPay, Razorpay Secured',
                'icon': hero.pricing_trust_card1_icon if hero else 'fa-solid fa-credit-card',
            },
            'card2': {
                'title': hero.pricing_trust_card2_title if hero else 'GST Compliant Invoicing',
                'desc': hero.pricing_trust_card2_desc if hero else 'Add your company GSTIN during checkout to receive automated tax invoices for full Input Tax Credit (ITC) claiming.',
                'tags': [t.strip() for t in (hero.pricing_trust_card2_tags if hero else 'Instant PDF Invoices, B2B Friendly').split(',') if t.strip()],
                'tags_raw': hero.pricing_trust_card2_tags if hero else 'Instant PDF Invoices, B2B Friendly',
                'icon': hero.pricing_trust_card2_icon if hero else 'fa-solid fa-file-invoice-dollar',
            },
            'card3': {
                'title': hero.pricing_trust_card3_title if hero else 'Cancel Anytime with 1 Click',
                'desc': hero.pricing_trust_card3_desc if hero else 'No hidden phone calls or dark patterns. Upgrade, downgrade, or cancel your subscription instantly from your settings dashboard.',
                'tags': [t.strip() for t in (hero.pricing_trust_card3_tags if hero else 'Zero Lock-in, Immediate Downgrade').split(',') if t.strip()],
                'tags_raw': hero.pricing_trust_card3_tags if hero else 'Zero Lock-in, Immediate Downgrade',
                'icon': hero.pricing_trust_card3_icon if hero else 'fa-solid fa-rotate-left',
            },
        },
        'pricing_callouts': {
            'active': hero.pricing_callouts_active if hero else True,
            'student': {
                'badge': hero.pricing_student_badge if hero else 'Education & Research',
                'title': hero.pricing_student_title if hero else 'Student & Academic Rebates',
                'desc': hero.pricing_student_desc if hero else 'Are you a student preparing for APSC, UPSC, Assam Police, or studying at Gauhati University, Cotton University, Tezpur University, or IIT Guwahati? We provide special educational subsidies and group lab licensing across Assam.',
                'btn_text': hero.pricing_student_btn_text if hero else 'Request Student Discount',
                'btn_url': hero.pricing_student_btn_url if hero else 'mailto:support@axomai.co.in?subject=Student%20Discount%20Inquiry%20-%20Axom%20AI',
            },
            'enterprise': {
                'badge': hero.pricing_enterprise_badge if hero else 'Enterprises & Government',
                'title': hero.pricing_enterprise_title if hero else 'Custom LLM & Sovereign AI',
                'desc': hero.pricing_enterprise_desc if hero else 'Need on-premise private deployment, customized RAG knowledge bases for regional government departments, news agencies, or bank compliant Assamese document pipelines? Our Guwahati engineering team builds turnkey solutions.',
                'btn_text': hero.pricing_enterprise_btn_text if hero else 'Talk to Enterprise Sales',
                'btn_url': hero.pricing_enterprise_btn_url if hero else 'mailto:support@axomai.co.in?subject=Enterprise%20and%20Government%20Inquiry%20-%20Axom%20AI',
            },
        },
        'pricing_bottom_cta': {
            'active': hero.pricing_bottom_cta_active if hero else True,
            'heading': hero.pricing_bottom_cta_heading if hero else 'Experience the Future of Assamese AI',
            'subheading': hero.pricing_bottom_cta_subheading if hero else 'Join thousands of students, researchers, creators and businesses across Assam accelerating their workflow with Axom AI.',
            'primary_btn_text': hero.pricing_bottom_cta_primary_text if hero else 'Start Chatting Free',
            'primary_btn_url': hero.pricing_bottom_cta_primary_url if hero else 'https://chat.axomai.co.in/',
            'secondary_btn_text': hero.pricing_bottom_cta_secondary_text if hero else 'Explore 20+ Tools',
            'secondary_btn_url': hero.pricing_bottom_cta_secondary_url if hero else 'https://axomai.co.in/tools',
        },
        'pricing_faqs': {
            'badge': hero.pricing_faq_badge if hero else 'Pricing FAQ',
            'title': hero.pricing_faq_title if hero else 'Frequently Asked Questions',
            'subheading': hero.pricing_faq_subheading if hero else 'Clear answers regarding our billing cycles, word quotas, payment methods, and cancellation policy.',
            'active': hero.pricing_faq_active if hero else True,
            'items': [
                {'id': f.id, 'q': f.question, 'a': f.answer, 'order': f.order}
                for f in PricingFAQ.objects.filter(is_active=True).order_by('order', 'id')
            ]
        },
        'insights_header': {
            'badge': hero.insights_badge if hero else 'Insights',
            'title_prefix': hero.insights_title_prefix if hero else 'Learn, Explore &',
            'title_highlight': hero.insights_title_highlight if hero else 'Stay Updated',
            'subheading': hero.insights_subheading if hero else 'Guides, tips and stories from the Axom AI team and community.',
            'view_all_text': hero.insights_view_all_text if hero else 'View all articles',
            'view_all_url': hero.insights_view_all_url if (hero and hero.insights_view_all_url and hero.insights_view_all_url != '#') else '/blog/',
            'active': hero.insights_section_active if hero else True,
        },
        'articles': articles,
        'features': features,
        'usecases': usecases,
        'testimonials': testimonials,
        'pricing_plans': pricing_plans,
        'faqs': home_faqs,
        'seo': seo,
    }


# ==============================================================================
# USE CASES PAGE MANAGEMENT (contentcms)
# ==============================================================================

@content_admin_required
def usecases_editor(request):
    """Dynamic Use Cases Page Editor for Content CMS."""
    config = ensure_usecases_defaults()
    sectors = UseCaseSector.objects.filter(page_config=config).order_by('order', 'id')
    faqs = UseCaseFAQ.objects.filter(page_config=config).order_by('order', 'id')

    return render(request, 'contentcms/usecases_editor.html', {
        'active': 'pages_usecases',
        'config': config,
        'sectors': sectors,
        'faqs': faqs,
    })


@content_admin_required
@require_POST
def save_usecases_page_api(request):
    """AJAX API to save all dynamic fields for the Use Cases Page."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_usecases_defaults()

        # 1. Hero Section
        if 'hero_badge_text' in data:
            config.hero_badge_text = data.get('hero_badge_text', '').strip()
        if 'hero_heading_prefix' in data:
            config.hero_heading_prefix = data.get('hero_heading_prefix', '').strip()
        if 'hero_heading_highlight' in data:
            config.hero_heading_highlight = data.get('hero_heading_highlight', '').strip()
        if 'hero_heading_suffix' in data:
            config.hero_heading_suffix = data.get('hero_heading_suffix', '').strip()
        if 'hero_subtitle' in data:
            config.hero_subtitle = data.get('hero_subtitle', '').strip()

        # 2. AEO Direct Answer Box
        if 'aeo_badge' in data:
            config.aeo_badge = data.get('aeo_badge', '').strip()
        if 'aeo_title' in data:
            config.aeo_title = data.get('aeo_title', '').strip()
        if 'aeo_description' in data:
            config.aeo_description = data.get('aeo_description', '').strip()
        if 'aeo_point1' in data:
            config.aeo_point1 = data.get('aeo_point1', '').strip()
        if 'aeo_point2' in data:
            config.aeo_point2 = data.get('aeo_point2', '').strip()
        if 'aeo_point3' in data:
            config.aeo_point3 = data.get('aeo_point3', '').strip()

        # 3. Impact Metrics (4 Stats)
        if 'stat_1_val' in data:
            config.stat_1_val = data.get('stat_1_val', '').strip()
        if 'stat_1_label' in data:
            config.stat_1_label = data.get('stat_1_label', '').strip()
        if 'stat_2_val' in data:
            config.stat_2_val = data.get('stat_2_val', '').strip()
        if 'stat_2_label' in data:
            config.stat_2_label = data.get('stat_2_label', '').strip()
        if 'stat_3_val' in data:
            config.stat_3_val = data.get('stat_3_val', '').strip()
        if 'stat_3_label' in data:
            config.stat_3_label = data.get('stat_3_label', '').strip()
        if 'stat_4_val' in data:
            config.stat_4_val = data.get('stat_4_val', '').strip()
        if 'stat_4_label' in data:
            config.stat_4_label = data.get('stat_4_label', '').strip()

        # 4. Section Headings
        if 'sectors_badge' in data:
            config.sectors_badge = data.get('sectors_badge', '').strip()
        if 'sectors_title' in data:
            config.sectors_title = data.get('sectors_title', '').strip()
        if 'sectors_subtitle' in data:
            config.sectors_subtitle = data.get('sectors_subtitle', '').strip()

        if 'comparison_badge' in data:
            config.comparison_badge = data.get('comparison_badge', '').strip()
        if 'comparison_title' in data:
            config.comparison_title = data.get('comparison_title', '').strip()
        if 'comparison_subtitle' in data:
            config.comparison_subtitle = data.get('comparison_subtitle', '').strip()

        if 'authority_badge' in data:
            config.authority_badge = data.get('authority_badge', '').strip()
        if 'authority_title' in data:
            config.authority_title = data.get('authority_title', '').strip()
        if 'authority_description' in data:
            config.authority_description = data.get('authority_description', '').strip()

        if 'faq_badge' in data:
            config.faq_badge = data.get('faq_badge', '').strip()
        if 'faq_title' in data:
            config.faq_title = data.get('faq_title', '').strip()
        if 'faq_subtitle' in data:
            config.faq_subtitle = data.get('faq_subtitle', '').strip()

        # 5. Bottom CTA Banner
        if 'cta_badge' in data:
            config.cta_badge = data.get('cta_badge', '').strip()
        if 'cta_heading' in data:
            config.cta_heading = data.get('cta_heading', '').strip()
        if 'cta_subheading' in data:
            config.cta_subheading = data.get('cta_subheading', '').strip()
        if 'cta_primary_btn_text' in data:
            config.cta_primary_btn_text = data.get('cta_primary_btn_text', '').strip()
        if 'cta_primary_btn_url' in data:
            config.cta_primary_btn_url = data.get('cta_primary_btn_url', '').strip()
        if 'cta_secondary_btn_text' in data:
            config.cta_secondary_btn_text = data.get('cta_secondary_btn_text', '').strip()
        if 'cta_secondary_btn_url' in data:
            config.cta_secondary_btn_url = data.get('cta_secondary_btn_url', '').strip()

        # 6. SEO & Meta
        if 'meta_title' in data:
            config.meta_title = data.get('meta_title', '').strip()
        if 'meta_description' in data:
            config.meta_description = data.get('meta_description', '').strip()
        if 'meta_keywords' in data:
            config.meta_keywords = data.get('meta_keywords', '').strip()
        if 'og_image_url' in data:
            config.og_image_url = data.get('og_image_url', '').strip()

        config.save()
        return JsonResponse({'success': True, 'message': 'Use Cases page configuration saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_usecase_sector_api(request):
    """AJAX API to create or update an Industry Sector card."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_usecases_defaults()
        sector_id_val = data.get('id')

        if sector_id_val:
            sector = get_object_or_404(UseCaseSector, id=sector_id_val)
        else:
            sector = UseCaseSector(page_config=config)

        if 'sector_id' in data:
            sector.sector_id = data.get('sector_id', '').strip().lower().replace(' ', '-')
        if 'badge' in data:
            sector.badge = data.get('badge', '').strip()
        if 'icon_name' in data:
            sector.icon_name = data.get('icon_name', '').strip()
        if 'color_gradient' in data:
            sector.color_gradient = data.get('color_gradient', '').strip()
        if 'text_color' in data:
            sector.text_color = data.get('text_color', '').strip()
        if 'border_color' in data:
            sector.border_color = data.get('border_color', '').strip()
        if 'title' in data:
            sector.title = data.get('title', '').strip()
        if 'short_title' in data:
            sector.short_title = data.get('short_title', '').strip()
        if 'tagline' in data:
            sector.tagline = data.get('tagline', '').strip()
        if 'description' in data:
            sector.description = data.get('description', '').strip()
        if 'capabilities_raw' in data:
            sector.capabilities_raw = data.get('capabilities_raw', '').strip()
        if 'impact_metric' in data:
            sector.impact_metric = data.get('impact_metric', '').strip()
        if 'cta_text' in data:
            sector.cta_text = data.get('cta_text', '').strip()
        if 'cta_url' in data:
            sector.cta_url = data.get('cta_url', '').strip()
        if 'order' in data:
            try:
                sector.order = int(data.get('order', 0))
            except (ValueError, TypeError):
                pass
        if 'is_active' in data:
            sector.is_active = bool(data.get('is_active', True))

        sector.page_config = config
        sector.save()
        return JsonResponse({'success': True, 'id': sector.id, 'message': 'Sector saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_usecase_sector_api(request, sector_id):
    """AJAX API to delete an Industry Sector card."""
    try:
        sector = get_object_or_404(UseCaseSector, id=sector_id)
        sector.delete()
        return JsonResponse({'success': True, 'message': 'Sector removed successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_usecase_sector_api(request, sector_id):
    """AJAX API to toggle visibility of a sector."""
    try:
        sector = get_object_or_404(UseCaseSector, id=sector_id)
        sector.is_active = not sector.is_active
        sector.save()
        status_text = "Active (Visible)" if sector.is_active else "Inactive (Hidden)"
        return JsonResponse({'success': True, 'is_active': sector.is_active, 'message': f"Sector is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_usecase_faq_api(request):
    """AJAX API to create or update a Use Case FAQ item."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_usecases_defaults()
        faq_id = data.get('id')

        if faq_id:
            faq = get_object_or_404(UseCaseFAQ, id=faq_id)
        else:
            faq = UseCaseFAQ(page_config=config)

        faq.question = data.get('question', '').strip()
        faq.answer = data.get('answer', '').strip()
        try:
            faq.order = int(data.get('order', 0))
        except (ValueError, TypeError):
            pass
        if 'is_active' in data:
            faq.is_active = bool(data.get('is_active', True))

        faq.page_config = config
        faq.save()
        return JsonResponse({'success': True, 'id': faq.id, 'message': 'FAQ saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_usecase_faq_api(request, faq_id):
    """AJAX API to delete a Use Case FAQ item."""
    try:
        faq = get_object_or_404(UseCaseFAQ, id=faq_id)
        faq.delete()
        return JsonResponse({'success': True, 'message': 'FAQ removed successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_usecase_faq_api(request, faq_id):
    """AJAX API to toggle visibility of a Use Case FAQ."""
    try:
        faq = get_object_or_404(UseCaseFAQ, id=faq_id)
        faq.is_active = not faq.is_active
        faq.save()
        status_text = "Active (Visible)" if faq.is_active else "Inactive (Hidden)"
        return JsonResponse({'success': True, 'is_active': faq.is_active, 'message': f"Question is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


# ==============================================================================
# CONTACT US PAGE MANAGEMENT (contentcms)
# ==============================================================================

@content_admin_required
def contact_editor(request):
    """Dynamic Contact Us Page Editor for Content CMS."""
    config = ensure_contact_defaults()
    channels = ContactChannelItem.objects.filter(page_config=config).order_by('order', 'id')
    faqs = ContactFAQItem.objects.filter(page_config=config).order_by('order', 'id')

    return render(request, 'contentcms/contact_editor.html', {
        'active': 'pages_contact',
        'config': config,
        'channels': channels,
        'faqs': faqs,
    })


@content_admin_required
@require_POST
def save_contact_page_api(request):
    """AJAX API to save all dynamic configuration fields for the Contact Us Page."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_contact_defaults()

        # 1. Hero Section
        if 'hero_badge_text' in data:
            config.hero_badge_text = data.get('hero_badge_text', '').strip()
        if 'hero_title_prefix' in data:
            config.hero_title_prefix = data.get('hero_title_prefix', '').strip()
        if 'hero_title_highlight' in data:
            config.hero_title_highlight = data.get('hero_title_highlight', '').strip()
        if 'hero_subtitle' in data:
            config.hero_subtitle = data.get('hero_subtitle', '').strip()

        # 2. AEO Direct Answer Summary Box
        if 'aeo_badge' in data:
            config.aeo_badge = data.get('aeo_badge', '').strip()
        if 'aeo_how_to_contact_title' in data:
            config.aeo_how_to_contact_title = data.get('aeo_how_to_contact_title', '').strip()
        if 'aeo_description' in data:
            config.aeo_description = data.get('aeo_description', '').strip()
        if 'primary_support_email' in data:
            config.primary_support_email = data.get('primary_support_email', '').strip()
        if 'founder_email' in data:
            config.founder_email = data.get('founder_email', '').strip()

        # 3. Channels Section Heading
        if 'channels_badge' in data:
            config.channels_badge = data.get('channels_badge', '').strip()
        if 'channels_title' in data:
            config.channels_title = data.get('channels_title', '').strip()

        # 4. Form Section Headings
        if 'form_title' in data:
            config.form_title = data.get('form_title', '').strip()
        if 'form_subtitle' in data:
            config.form_subtitle = data.get('form_subtitle', '').strip()

        # 5. Guwahati Headquarters & Office Factsheet
        if 'office_title' in data:
            config.office_title = data.get('office_title', '').strip()
        if 'office_subtitle' in data:
            config.office_subtitle = data.get('office_subtitle', '').strip()
        if 'office_location' in data:
            config.office_location = data.get('office_location', '').strip()
        if 'office_hours' in data:
            config.office_hours = data.get('office_hours', '').strip()
        if 'office_hours_note' in data:
            config.office_hours_note = data.get('office_hours_note', '').strip()
        if 'office_languages' in data:
            config.office_languages = data.get('office_languages', '').strip()
        if 'office_sla_text' in data:
            config.office_sla_text = data.get('office_sla_text', '').strip()
        if 'security_compliance_title' in data:
            config.security_compliance_title = data.get('security_compliance_title', '').strip()
        if 'security_compliance_desc' in data:
            config.security_compliance_desc = data.get('security_compliance_desc', '').strip()

        # 6. Audience Breakdown: Who We Help (4 Pillars)
        if 'audience_badge' in data:
            config.audience_badge = data.get('audience_badge', '').strip()
        if 'audience_title' in data:
            config.audience_title = data.get('audience_title', '').strip()
        if 'audience_subtitle' in data:
            config.audience_subtitle = data.get('audience_subtitle', '').strip()

        if 'audience_1_icon' in data:
            config.audience_1_icon = data.get('audience_1_icon', '').strip()
        if 'audience_1_title' in data:
            config.audience_1_title = data.get('audience_1_title', '').strip()
        if 'audience_1_desc' in data:
            config.audience_1_desc = data.get('audience_1_desc', '').strip()

        if 'audience_2_icon' in data:
            config.audience_2_icon = data.get('audience_2_icon', '').strip()
        if 'audience_2_title' in data:
            config.audience_2_title = data.get('audience_2_title', '').strip()
        if 'audience_2_desc' in data:
            config.audience_2_desc = data.get('audience_2_desc', '').strip()

        if 'audience_3_icon' in data:
            config.audience_3_icon = data.get('audience_3_icon', '').strip()
        if 'audience_3_title' in data:
            config.audience_3_title = data.get('audience_3_title', '').strip()
        if 'audience_3_desc' in data:
            config.audience_3_desc = data.get('audience_3_desc', '').strip()

        if 'audience_4_icon' in data:
            config.audience_4_icon = data.get('audience_4_icon', '').strip()
        if 'audience_4_title' in data:
            config.audience_4_title = data.get('audience_4_title', '').strip()
        if 'audience_4_desc' in data:
            config.audience_4_desc = data.get('audience_4_desc', '').strip()

        # 7. FAQ Section Headings
        if 'faq_badge' in data:
            config.faq_badge = data.get('faq_badge', '').strip()
        if 'faq_title' in data:
            config.faq_title = data.get('faq_title', '').strip()
        if 'faq_subtitle' in data:
            config.faq_subtitle = data.get('faq_subtitle', '').strip()

        # 8. Bottom Fast Assistance Card
        if 'bottom_cta_badge' in data:
            config.bottom_cta_badge = data.get('bottom_cta_badge', '').strip()
        if 'bottom_cta_heading' in data:
            config.bottom_cta_heading = data.get('bottom_cta_heading', '').strip()
        if 'bottom_cta_subheading' in data:
            config.bottom_cta_subheading = data.get('bottom_cta_subheading', '').strip()
        if 'bottom_cta_primary_btn_text' in data:
            config.bottom_cta_primary_btn_text = data.get('bottom_cta_primary_btn_text', '').strip()
        if 'bottom_cta_primary_btn_url' in data:
            config.bottom_cta_primary_btn_url = data.get('bottom_cta_primary_btn_url', '').strip()
        if 'bottom_cta_secondary_btn_text' in data:
            config.bottom_cta_secondary_btn_text = data.get('bottom_cta_secondary_btn_text', '').strip()
        if 'bottom_cta_secondary_btn_url' in data:
            config.bottom_cta_secondary_btn_url = data.get('bottom_cta_secondary_btn_url', '').strip()

        # 9. SEO & Meta
        if 'meta_title' in data:
            config.meta_title = data.get('meta_title', '').strip()
        if 'meta_description' in data:
            config.meta_description = data.get('meta_description', '').strip()
        if 'meta_keywords' in data:
            config.meta_keywords = data.get('meta_keywords', '').strip()
        if 'og_image_url' in data:
            config.og_image_url = data.get('og_image_url', '').strip()

        config.save()
        return JsonResponse({'success': True, 'message': 'Contact Us page configuration saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_contact_channel_api(request):
    """AJAX API to create or update a Contact Department Channel card."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_contact_defaults()
        channel_id_val = data.get('id')

        if channel_id_val:
            channel = get_object_or_404(ContactChannelItem, id=channel_id_val)
        else:
            channel = ContactChannelItem(page_config=config)

        if 'channel_id' in data:
            channel.channel_id = data.get('channel_id', '').strip().lower().replace(' ', '-')
        if 'title' in data:
            channel.title = data.get('title', '').strip()
        if 'badge' in data:
            channel.badge = data.get('badge', '').strip()
        if 'email' in data:
            channel.email = data.get('email', '').strip()
        if 'desc' in data:
            channel.desc = data.get('desc', '').strip()
        if 'turnaround' in data:
            channel.turnaround = data.get('turnaround', '').strip()
        if 'icon_name' in data:
            channel.icon_name = data.get('icon_name', '').strip()
        if 'order' in data:
            try:
                channel.order = int(data.get('order', 0))
            except (ValueError, TypeError):
                pass
        if 'is_active' in data:
            channel.is_active = bool(data.get('is_active', True))

        channel.page_config = config
        channel.save()
        return JsonResponse({'success': True, 'id': channel.id, 'message': 'Contact Channel saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_contact_channel_api(request, channel_id):
    """AJAX API to delete a Contact Department Channel card."""
    try:
        channel = get_object_or_404(ContactChannelItem, id=channel_id)
        channel.delete()
        return JsonResponse({'success': True, 'message': 'Channel removed successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_contact_channel_api(request, channel_id):
    """AJAX API to toggle visibility of a contact channel."""
    try:
        channel = get_object_or_404(ContactChannelItem, id=channel_id)
        channel.is_active = not channel.is_active
        channel.save()
        status_text = "Active (Visible)" if channel.is_active else "Inactive (Hidden)"
        return JsonResponse({'success': True, 'is_active': channel.is_active, 'message': f"Channel is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_contact_faq_api(request):
    """AJAX API to create or update a Contact FAQ item."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_contact_defaults()
        faq_id = data.get('id')

        if faq_id:
            faq = get_object_or_404(ContactFAQItem, id=faq_id)
        else:
            faq = ContactFAQItem(page_config=config)

        faq.question = data.get('question', '').strip()
        faq.answer = data.get('answer', '').strip()
        faq.category = data.get('category', 'General & Support').strip()
        try:
            faq.order = int(data.get('order', 0))
        except (ValueError, TypeError):
            pass
        if 'is_active' in data:
            faq.is_active = bool(data.get('is_active', True))

        faq.page_config = config
        faq.save()
        return JsonResponse({'success': True, 'id': faq.id, 'message': 'FAQ saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_contact_faq_api(request, faq_id):
    """AJAX API to delete a Contact FAQ item."""
    try:
        faq = get_object_or_404(ContactFAQItem, id=faq_id)
        faq.delete()
        return JsonResponse({'success': True, 'message': 'FAQ removed successfully.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_contact_faq_api(request, faq_id):
    """AJAX API to toggle visibility of a Contact FAQ."""
    try:
        faq = get_object_or_404(ContactFAQItem, id=faq_id)
        faq.is_active = not faq.is_active
        faq.save()
        status_text = "Active (Visible)" if faq.is_active else "Inactive (Hidden)"
        return JsonResponse({'success': True, 'is_active': faq.is_active, 'message': f"Question is now {status_text}."})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def upload_contact_og_image_api(request):
    """
    Direct image upload for Contact Us Page OpenGraph & Twitter Social Share Card.
    Automatically resizes, crops, and optimizes the uploaded image to 1200 x 630 pixels.
    """
    try:
        uploaded_file = (
            request.FILES.get('image') or 
            request.FILES.get('file') or 
            request.FILES.get('og_image')
        )
        if not uploaded_file:
            return JsonResponse({'success': False, 'error': 'No image file provided for upload.'}, status=400)

        # Validate file extension
        ext = os.path.splitext(uploaded_file.name)[1].lower()
        allowed_exts = {'.jpg', '.jpeg', '.png', '.webp', '.avif', '.jfif', '.bmp', '.tiff', '.gif'}
        if ext not in allowed_exts:
            return JsonResponse({
                'success': False,
                'error': f'Unsupported format "{ext}". Supported: JPG, PNG, WEBP, AVIF, GIF, BMP, TIFF.'
            }, status=400)

        # Max file size: 25MB
        if uploaded_file.size > 25 * 1024 * 1024:
            return JsonResponse({'success': False, 'error': 'File exceeds maximum upload limit of 25MB.'}, status=400)

        fit_mode = (request.POST.get('fit_mode') or 'cover').strip().lower()

        # Open image and normalize EXIF orientation
        img = Image.open(uploaded_file)
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass

        target_w, target_h = 1200, 630

        # Handle alpha channels
        if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
            img = img.convert('RGBA')
            bg = Image.new('RGBA', img.size, (15, 23, 42, 255))
            bg.paste(img, mask=img.split()[3])
            rgb_img = bg.convert('RGB')
        else:
            rgb_img = img.convert('RGB')

        if fit_mode == 'contain':
            canvas = Image.new('RGB', (target_w, target_h), (15, 23, 42))
            bg_cover = ImageOps.fit(rgb_img, (target_w, target_h), method=Image.Resampling.BILINEAR)
            bg_blurred = bg_cover.filter(ImageFilter.GaussianBlur(radius=25))
            bg_blurred = ImageEnhance.Brightness(bg_blurred).enhance(0.5)
            canvas.paste(bg_blurred, (0, 0))

            margin = 30
            max_inner_w = target_w - (margin * 2)
            max_inner_h = target_h - (margin * 2)
            orig_aspect = rgb_img.width / rgb_img.height

            if orig_aspect > (max_inner_w / max_inner_h):
                fg_w = max_inner_w
                fg_h = int(fg_w / orig_aspect)
            else:
                fg_h = max_inner_h
                fg_w = int(fg_h * orig_aspect)

            fg_resized = rgb_img.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
            pos_x = (target_w - fg_w) // 2
            pos_y = (target_h - fg_h) // 2
            canvas.paste(fg_resized, (pos_x, pos_y))
            final_img = canvas
        else:
            final_img = ImageOps.fit(
                rgb_img,
                (target_w, target_h),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5)
            )

        out_buf = BytesIO()
        final_img.save(
            out_buf,
            format='JPEG',
            quality=90,
            optimize=True,
            progressive=True
        )
        file_bytes = out_buf.getvalue()

        file_id = uuid.uuid4().hex[:8]
        filename = f"cms/og_images/contact_og_{file_id}.jpg"
        saved_rel_path = default_storage.save(filename, ContentFile(file_bytes))
        full_url = f"https://axomai.co.in/media/{saved_rel_path}"

        # Update ContactPageConfig immediately
        config = ensure_contact_defaults()
        config.og_image_url = full_url
        config.save(update_fields=['og_image_url', 'updated_at'])

        return JsonResponse({
            'success': True,
            'url': full_url,
            'relative_url': f"/media/{saved_rel_path}",
            'width': target_w,
            'height': target_h,
            'size_kb': round(len(file_bytes) / 1024, 1),
            'filename': os.path.basename(saved_rel_path),
            'message': f'Image converted to 1200×630 pixels ({round(len(file_bytes) / 1024, 1)} KB) and saved for Contact page SEO!'
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': f'Image upload failed: {str(e)}'}, status=400)


# ==============================================================================
# PRIVACY POLICY PAGE MANAGEMENT (contentcms)
# ==============================================================================

@content_admin_required
def privacy_editor(request):
    """Dynamic Privacy Policy Page Editor for Content CMS."""
    config = ensure_privacy_defaults()
    sections = PrivacySectionModel.objects.filter(page_config=config).order_by('order', 'id')
    faqs = PrivacyFAQItem.objects.filter(page_config=config).order_by('order', 'id')

    return render(request, 'contentcms/privacy_editor.html', {
        'active': 'pages_privacy',
        'config': config,
        'sections': sections,
        'faqs': faqs,
    })


@content_admin_required
@require_POST
def save_privacy_page_api(request):
    """AJAX API to save all dynamic fields for the Privacy Policy Page."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_privacy_defaults()

        # 1. Hero Section
        if 'hero_badge_text' in data:
            config.hero_badge_text = data.get('hero_badge_text', '').strip()
        if 'hero_heading_prefix' in data:
            config.hero_heading_prefix = data.get('hero_heading_prefix', '').strip()
        if 'hero_heading_highlight' in data:
            config.hero_heading_highlight = data.get('hero_heading_highlight', '').strip()
        if 'hero_heading_suffix' in data:
            config.hero_heading_suffix = data.get('hero_heading_suffix', '').strip()
        if 'hero_subtitle' in data:
            config.hero_subtitle = data.get('hero_subtitle', '').strip()

        # 2. Metadata / Badges Pill Card
        if 'last_updated' in data:
            config.last_updated = data.get('last_updated', '').strip()
        if 'effective_date' in data:
            config.effective_date = data.get('effective_date', '').strip()
        if 'policy_version' in data:
            config.policy_version = data.get('policy_version', '').strip()
        if 'data_fiduciary_text' in data:
            config.data_fiduciary_text = data.get('data_fiduciary_text', '').strip()
        if 'headquarters_text' in data:
            config.headquarters_text = data.get('headquarters_text', '').strip()
        if 'dpo_email' in data:
            config.dpo_email = data.get('dpo_email', '').strip()
        if 'grievance_officer' in data:
            config.grievance_officer = data.get('grievance_officer', '').strip()

        # 3. 4 Security & Privacy Highlight Cards
        if 'card_1_title' in data:
            config.card_1_title = data.get('card_1_title', '').strip()
        if 'card_1_desc' in data:
            config.card_1_desc = data.get('card_1_desc', '').strip()
        if 'card_1_icon' in data:
            config.card_1_icon = data.get('card_1_icon', '').strip()

        if 'card_2_title' in data:
            config.card_2_title = data.get('card_2_title', '').strip()
        if 'card_2_desc' in data:
            config.card_2_desc = data.get('card_2_desc', '').strip()
        if 'card_2_icon' in data:
            config.card_2_icon = data.get('card_2_icon', '').strip()

        if 'card_3_title' in data:
            config.card_3_title = data.get('card_3_title', '').strip()
        if 'card_3_desc' in data:
            config.card_3_desc = data.get('card_3_desc', '').strip()
        if 'card_3_icon' in data:
            config.card_3_icon = data.get('card_3_icon', '').strip()

        if 'card_4_title' in data:
            config.card_4_title = data.get('card_4_title', '').strip()
        if 'card_4_desc' in data:
            config.card_4_desc = data.get('card_4_desc', '').strip()
        if 'card_4_icon' in data:
            config.card_4_icon = data.get('card_4_icon', '').strip()

        # 4. AEO Direct Answer Box
        if 'aeo_badge' in data:
            config.aeo_badge = data.get('aeo_badge', '').strip()
        if 'aeo_title' in data:
            config.aeo_title = data.get('aeo_title', '').strip()
        if 'aeo_description' in data:
            config.aeo_description = data.get('aeo_description', '').strip()
        if 'aeo_point1' in data:
            config.aeo_point1 = data.get('aeo_point1', '').strip()
        if 'aeo_point2' in data:
            config.aeo_point2 = data.get('aeo_point2', '').strip()
        if 'aeo_point3' in data:
            config.aeo_point3 = data.get('aeo_point3', '').strip()

        # 5. Data Erasure Desk Section
        if 'erasure_section_title' in data:
            config.erasure_section_title = data.get('erasure_section_title', '').strip()
        if 'erasure_section_subtitle' in data:
            config.erasure_section_subtitle = data.get('erasure_section_subtitle', '').strip()
        if 'erasure_sla_text' in data:
            config.erasure_sla_text = data.get('erasure_sla_text', '').strip()
        if 'erasure_active' in data:
            config.erasure_active = bool(data.get('erasure_active'))

        # 6. FAQ Section Headings
        if 'faq_badge' in data:
            config.faq_badge = data.get('faq_badge', '').strip()
        if 'faq_title' in data:
            config.faq_title = data.get('faq_title', '').strip()
        if 'faq_subtitle' in data:
            config.faq_subtitle = data.get('faq_subtitle', '').strip()

        # 7. Bottom CTA Banner
        if 'cta_badge' in data:
            config.cta_badge = data.get('cta_badge', '').strip()
        if 'cta_heading' in data:
            config.cta_heading = data.get('cta_heading', '').strip()
        if 'cta_subheading' in data:
            config.cta_subheading = data.get('cta_subheading', '').strip()
        if 'cta_primary_btn_text' in data:
            config.cta_primary_btn_text = data.get('cta_primary_btn_text', '').strip()
        if 'cta_primary_btn_url' in data:
            config.cta_primary_btn_url = data.get('cta_primary_btn_url', '').strip()
        if 'cta_secondary_btn_text' in data:
            config.cta_secondary_btn_text = data.get('cta_secondary_btn_text', '').strip()
        if 'cta_secondary_btn_url' in data:
            config.cta_secondary_btn_url = data.get('cta_secondary_btn_url', '').strip()

        # 8. SEO & Meta
        if 'meta_title' in data:
            config.meta_title = data.get('meta_title', '').strip()
        if 'meta_description' in data:
            config.meta_description = data.get('meta_description', '').strip()
        if 'meta_keywords' in data:
            config.meta_keywords = data.get('meta_keywords', '').strip()
        if 'canonical_url' in data:
            config.canonical_url = data.get('canonical_url', '').strip()
        if 'og_image_url' in data:
            config.og_image_url = data.get('og_image_url', '').strip()

        config.save()
        return JsonResponse({'success': True, 'message': 'Privacy Policy page updated successfully!'})

    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_privacy_section_api(request):
    """Save or update an individual Privacy Policy section."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_privacy_defaults()
        section_id = data.get('id')

        if section_id:
            sec = get_object_or_404(PrivacySectionModel, id=section_id, page_config=config)
        else:
            sec = PrivacySectionModel(page_config=config)

        sec.section_id = slugify(data.get('section_id', sec.section_id or 'section'))
        sec.title = data.get('title', '').strip() or 'Privacy Policy Section'
        sec.short_title = data.get('short_title', '').strip() or sec.title
        sec.content_raw = data.get('content_raw', '').strip()
        sec.subsections_json = data.get('subsections_json', '[]')
        sec.order = int(data.get('order', 0))
        sec.is_active = bool(data.get('is_active', True))
        sec.save()

        return JsonResponse({'success': True, 'id': sec.id, 'message': 'Section saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_privacy_section_api(request, section_id):
    """Delete a Privacy Policy section."""
    try:
        config = ensure_privacy_defaults()
        sec = get_object_or_404(PrivacySectionModel, id=section_id, page_config=config)
        sec.delete()
        return JsonResponse({'success': True, 'message': 'Section deleted successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_privacy_section_api(request, section_id):
    """Toggle visibility status of a Privacy Policy section."""
    try:
        config = ensure_privacy_defaults()
        sec = get_object_or_404(PrivacySectionModel, id=section_id, page_config=config)
        sec.is_active = not sec.is_active
        sec.save(update_fields=['is_active', 'updated_at'])
        return JsonResponse({'success': True, 'is_active': sec.is_active})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_privacy_faq_api(request):
    """Save or update a Privacy Policy FAQ item."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_privacy_defaults()
        faq_id = data.get('id')

        if faq_id:
            faq = get_object_or_404(PrivacyFAQItem, id=faq_id, page_config=config)
        else:
            faq = PrivacyFAQItem(page_config=config)

        faq.question = data.get('question', '').strip()
        faq.answer = data.get('answer', '').strip()
        faq.order = int(data.get('order', 0))
        faq.is_active = bool(data.get('is_active', True))
        faq.save()

        return JsonResponse({'success': True, 'id': faq.id, 'message': 'Privacy FAQ saved!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_privacy_faq_api(request, faq_id):
    """Delete a Privacy FAQ."""
    try:
        config = ensure_privacy_defaults()
        faq = get_object_or_404(PrivacyFAQItem, id=faq_id, page_config=config)
        faq.delete()
        return JsonResponse({'success': True, 'message': 'Privacy FAQ deleted!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_privacy_faq_api(request, faq_id):
    """Toggle visibility of a Privacy FAQ."""
    try:
        config = ensure_privacy_defaults()
        faq = get_object_or_404(PrivacyFAQItem, id=faq_id, page_config=config)
        faq.is_active = not faq.is_active
        faq.save(update_fields=['is_active', 'updated_at'])
        return JsonResponse({'success': True, 'is_active': faq.is_active})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


# ==============================================================================
# TERMS OF SERVICE PAGE MANAGEMENT (contentcms)
# ==============================================================================

@content_admin_required
def terms_editor(request):
    """Dynamic Terms of Service Page Editor for Content CMS."""
    config = ensure_terms_defaults()
    sections = TermsSectionModel.objects.filter(page_config=config).order_by('order', 'id')
    faqs = TermsFAQItem.objects.filter(page_config=config).order_by('order', 'id')

    return render(request, 'contentcms/terms_editor.html', {
        'active': 'pages_terms',
        'config': config,
        'sections': sections,
        'faqs': faqs,
    })


@content_admin_required
@require_POST
def save_terms_page_api(request):
    """AJAX API to save all dynamic fields for the Terms of Service Page."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_terms_defaults()

        # 1. Hero Section
        if 'hero_badge_text' in data:
            config.hero_badge_text = data.get('hero_badge_text', '').strip()
        if 'hero_heading_prefix' in data:
            config.hero_heading_prefix = data.get('hero_heading_prefix', '').strip()
        if 'hero_heading_highlight' in data:
            config.hero_heading_highlight = data.get('hero_heading_highlight', '').strip()
        if 'hero_heading_suffix' in data:
            config.hero_heading_suffix = data.get('hero_heading_suffix', '').strip()
        if 'hero_subtitle' in data:
            config.hero_subtitle = data.get('hero_subtitle', '').strip()

        # 2. Metadata / Badges Pill Card
        if 'last_updated' in data:
            config.last_updated = data.get('last_updated', '').strip()
        if 'effective_date' in data:
            config.effective_date = data.get('effective_date', '').strip()
        if 'terms_version' in data:
            config.terms_version = data.get('terms_version', '').strip()
        if 'organization_text' in data:
            config.organization_text = data.get('organization_text', '').strip()
        if 'entity_type_text' in data:
            config.entity_type_text = data.get('entity_type_text', '').strip()
        if 'headquarters_text' in data:
            config.headquarters_text = data.get('headquarters_text', '').strip()
        if 'legal_email' in data:
            config.legal_email = data.get('legal_email', '').strip()
        if 'grievance_officer' in data:
            config.grievance_officer = data.get('grievance_officer', '').strip()

        # 3. 4 Commercial & Legal Highlight Cards
        if 'card_1_title' in data:
            config.card_1_title = data.get('card_1_title', '').strip()
        if 'card_1_desc' in data:
            config.card_1_desc = data.get('card_1_desc', '').strip()
        if 'card_1_icon' in data:
            config.card_1_icon = data.get('card_1_icon', '').strip()

        if 'card_2_title' in data:
            config.card_2_title = data.get('card_2_title', '').strip()
        if 'card_2_desc' in data:
            config.card_2_desc = data.get('card_2_desc', '').strip()
        if 'card_2_icon' in data:
            config.card_2_icon = data.get('card_2_icon', '').strip()

        if 'card_3_title' in data:
            config.card_3_title = data.get('card_3_title', '').strip()
        if 'card_3_desc' in data:
            config.card_3_desc = data.get('card_3_desc', '').strip()
        if 'card_3_icon' in data:
            config.card_3_icon = data.get('card_3_icon', '').strip()

        if 'card_4_title' in data:
            config.card_4_title = data.get('card_4_title', '').strip()
        if 'card_4_desc' in data:
            config.card_4_desc = data.get('card_4_desc', '').strip()
        if 'card_4_icon' in data:
            config.card_4_icon = data.get('card_4_icon', '').strip()

        # 4. AEO Direct Answer Box
        if 'aeo_badge' in data:
            config.aeo_badge = data.get('aeo_badge', '').strip()
        if 'aeo_title' in data:
            config.aeo_title = data.get('aeo_title', '').strip()
        if 'aeo_description' in data:
            config.aeo_description = data.get('aeo_description', '').strip()
        if 'aeo_point1' in data:
            config.aeo_point1 = data.get('aeo_point1', '').strip()
        if 'aeo_point2' in data:
            config.aeo_point2 = data.get('aeo_point2', '').strip()
        if 'aeo_point3' in data:
            config.aeo_point3 = data.get('aeo_point3', '').strip()

        # 5. FAQ Section Headings
        if 'faq_badge' in data:
            config.faq_badge = data.get('faq_badge', '').strip()
        if 'faq_title' in data:
            config.faq_title = data.get('faq_title', '').strip()
        if 'faq_subtitle' in data:
            config.faq_subtitle = data.get('faq_subtitle', '').strip()

        # 6. Bottom CTA Banner
        if 'cta_badge' in data:
            config.cta_badge = data.get('cta_badge', '').strip()
        if 'cta_heading' in data:
            config.cta_heading = data.get('cta_heading', '').strip()
        if 'cta_subheading' in data:
            config.cta_subheading = data.get('cta_subheading', '').strip()
        if 'cta_primary_btn_text' in data:
            config.cta_primary_btn_text = data.get('cta_primary_btn_text', '').strip()
        if 'cta_primary_btn_url' in data:
            config.cta_primary_btn_url = data.get('cta_primary_btn_url', '').strip()
        if 'cta_secondary_btn_text' in data:
            config.cta_secondary_btn_text = data.get('cta_secondary_btn_text', '').strip()
        if 'cta_secondary_btn_url' in data:
            config.cta_secondary_btn_url = data.get('cta_secondary_btn_url', '').strip()

        # 7. SEO & Meta
        if 'meta_title' in data:
            config.meta_title = data.get('meta_title', '').strip()
        if 'meta_description' in data:
            config.meta_description = data.get('meta_description', '').strip()
        if 'meta_keywords' in data:
            config.meta_keywords = data.get('meta_keywords', '').strip()
        if 'canonical_url' in data:
            config.canonical_url = data.get('canonical_url', '').strip()
        if 'og_image_url' in data:
            config.og_image_url = data.get('og_image_url', '').strip()

        config.save()
        return JsonResponse({'success': True, 'message': 'Terms of Service page updated successfully!'})

    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_terms_section_api(request):
    """Save or update an individual Terms of Service section."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_terms_defaults()
        section_id = data.get('id')

        if section_id:
            sec = get_object_or_404(TermsSectionModel, id=section_id, page_config=config)
        else:
            sec = TermsSectionModel(page_config=config)

        sec.section_id = slugify(data.get('section_id', sec.section_id or 'section'))
        sec.title = data.get('title', '').strip() or 'Terms of Service Section'
        sec.short_title = data.get('short_title', '').strip() or sec.title
        sec.content_raw = data.get('content_raw', '').strip()
        sec.subsections_json = data.get('subsections_json', '[]')
        sec.order = int(data.get('order', 0))
        sec.is_active = bool(data.get('is_active', True))
        sec.save()

        return JsonResponse({'success': True, 'id': sec.id, 'message': 'Section saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_terms_section_api(request, section_id):
    """Delete a Terms of Service section."""
    try:
        config = ensure_terms_defaults()
        sec = get_object_or_404(TermsSectionModel, id=section_id, page_config=config)
        sec.delete()
        return JsonResponse({'success': True, 'message': 'Section deleted successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_terms_section_api(request, section_id):
    """Toggle visibility status of a Terms of Service section."""
    try:
        config = ensure_terms_defaults()
        sec = get_object_or_404(TermsSectionModel, id=section_id, page_config=config)
        sec.is_active = not sec.is_active
        sec.save(update_fields=['is_active', 'updated_at'])
        return JsonResponse({'success': True, 'is_active': sec.is_active})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_terms_faq_api(request):
    """Save or update a Terms FAQ item."""
    try:
        data = json.loads(request.body.decode('utf-8'))
        config = ensure_terms_defaults()
        faq_id = data.get('id')

        if faq_id:
            faq = get_object_or_404(TermsFAQItem, id=faq_id, page_config=config)
        else:
            faq = TermsFAQItem(page_config=config)

        faq.question = data.get('question', '').strip()
        faq.answer = data.get('answer', '').strip()
        faq.order = int(data.get('order', 0))
        faq.is_active = bool(data.get('is_active', True))
        faq.save()

        return JsonResponse({'success': True, 'id': faq.id, 'message': 'Terms FAQ saved!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_terms_faq_api(request, faq_id):
    """Delete a Terms FAQ."""
    try:
        config = ensure_terms_defaults()
        faq = get_object_or_404(TermsFAQItem, id=faq_id, page_config=config)
        faq.delete()
        return JsonResponse({'success': True, 'message': 'Terms FAQ deleted!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_terms_faq_api(request, faq_id):
    """Toggle visibility of a Terms FAQ."""
    try:
        config = ensure_terms_defaults()
        faq = get_object_or_404(TermsFAQItem, id=faq_id, page_config=config)
        faq.is_active = not faq.is_active
        faq.save(update_fields=['is_active', 'updated_at'])
        return JsonResponse({'success': True, 'is_active': faq.is_active})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)





@content_admin_required
def research_models_page(request):
    hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
    try:
        items = json.loads(hero.research_models_json) if hero.research_models_json else DEFAULT_RESEARCH_MODELS
        if not isinstance(items, list):
            items = DEFAULT_RESEARCH_MODELS
    except Exception:
        items = DEFAULT_RESEARCH_MODELS
    return render(request, 'contentcms/research_models.html', {
        'active': 'research_models',
        'hero': hero,
        'research_models_json': json.dumps(items, ensure_ascii=False),
    })


@content_admin_required
@require_POST
def save_research_models_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        if 'research_section_active' in data:
            hero.research_section_active = bool(data.get('research_section_active'))
        for f in ['research_badge', 'research_title_prefix', 'research_title_highlight', 'research_subtitle', 'research_cta_text', 'research_cta_url']:
            if f in data:
                setattr(hero, f, str(data.get(f, '')).strip())
        if 'items' in data and isinstance(data['items'], list):
            cleaned = []
            for item in data['items']:
                if not isinstance(item, dict):
                    continue
                title = str(item.get('title', '')).strip()
                if not title:
                    continue
                cleaned.append({
                    'badge': str(item.get('badge', '')).strip(),
                    'title': title,
                    'subtitle': str(item.get('subtitle', '')).strip(),
                    'description': str(item.get('description', '')).strip(),
                    'link_text': str(item.get('link_text', 'Read Model Research')).strip() or 'Read Model Research',
                    'link_url': str(item.get('link_url', 'https://axomai.co.in/research/')).strip() or 'https://axomai.co.in/research/',
                    'icon': str(item.get('icon', 'cpu')).strip() or 'cpu',
                })
            hero.research_models_json = json.dumps(cleaned, ensure_ascii=False)
        hero.save()
        return JsonResponse({'success': True, 'message': 'Research models updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
def strategic_advantage_page(request):
    hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
    try:
        cards = json.loads(hero.advantage_cards_json) if hero.advantage_cards_json else DEFAULT_ADVANTAGE_CARDS
        if not isinstance(cards, list):
            cards = DEFAULT_ADVANTAGE_CARDS
    except Exception:
        cards = DEFAULT_ADVANTAGE_CARDS
    return render(request, 'contentcms/strategic_advantage.html', {
        'active': 'strategic_advantage',
        'hero': hero,
        'advantage_cards_json': json.dumps(cards, ensure_ascii=False),
    })


@content_admin_required
@require_POST
def save_strategic_advantage_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        if 'advantage_section_active' in data:
            hero.advantage_section_active = bool(data.get('advantage_section_active'))
        for f in ['advantage_badge', 'advantage_title_prefix', 'advantage_title_highlight', 'advantage_subtitle']:
            if f in data:
                setattr(hero, f, str(data.get(f, '')).strip())
        if 'items' in data and isinstance(data['items'], list):
            cleaned = []
            for idx, item in enumerate(data['items'], start=1):
                if not isinstance(item, dict):
                    continue
                title = str(item.get('title', '')).strip()
                if not title:
                    continue
                cleaned.append({
                    'number': str(item.get('number', f'{idx:02d}')).strip() or f'{idx:02d}',
                    'badge': str(item.get('badge', '')).strip(),
                    'title': title,
                    'metrics': str(item.get('metrics', '')).strip(),
                    'description': str(item.get('description', '')).strip(),
                    'footer_label': str(item.get('footer_label', 'Learn More:')).strip() or 'Learn More:',
                    'link_text': str(item.get('link_text', 'Explore')).strip() or 'Explore',
                    'link_url': str(item.get('link_url', '/')).strip() or '/',
                    'theme': str(item.get('theme', 'emerald')).strip() or 'emerald',
                })
            hero.advantage_cards_json = json.dumps(cleaned, ensure_ascii=False)
        hero.save()
        return JsonResponse({'success': True, 'message': 'Strategic Advantage section updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
def breakthroughs_page(request):
    hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
    try:
        cards = json.loads(hero.breakthroughs_cards_json) if hero.breakthroughs_cards_json else DEFAULT_BREAKTHROUGH_CARDS
        if not isinstance(cards, list):
            cards = DEFAULT_BREAKTHROUGH_CARDS
    except Exception:
        cards = DEFAULT_BREAKTHROUGH_CARDS
    return render(request, 'contentcms/breakthroughs.html', {
        'active': 'breakthroughs',
        'hero': hero,
        'breakthroughs_cards_json': json.dumps(cards, ensure_ascii=False),
    })


@content_admin_required
@require_POST
def save_breakthroughs_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        if 'breakthroughs_section_active' in data:
            hero.breakthroughs_section_active = bool(data.get('breakthroughs_section_active'))
        for f in ['breakthroughs_badge', 'breakthroughs_title_prefix', 'breakthroughs_title_highlight', 'breakthroughs_subtitle', 'breakthroughs_cta_text', 'breakthroughs_cta_url']:
            if f in data:
                setattr(hero, f, str(data.get(f, '')).strip())
        if 'items' in data and isinstance(data['items'], list):
            cleaned = []
            for idx, item in enumerate(data['items'], start=1):
                if not isinstance(item, dict):
                    continue
                title = str(item.get('title', '')).strip()
                if not title:
                    continue
                cleaned.append({
                    'number': str(item.get('number', f'{idx:02d}')).strip() or f'{idx:02d}',
                    'badge': str(item.get('badge', '')).strip(),
                    'title': title,
                    'metrics': str(item.get('metrics', '')).strip(),
                    'description': str(item.get('description', '')).strip(),
                    'footer_label': str(item.get('footer_label', 'Research Paper:')).strip() or 'Research Paper:',
                    'link_text': str(item.get('link_text', 'Read Paper')).strip() or 'Read Paper',
                    'link_url': str(item.get('link_url', 'https://axomai.co.in/research/')).strip() or 'https://axomai.co.in/research/',
                    'theme': str(item.get('theme', 'fuchsia')).strip() or 'fuchsia',
                })
            hero.breakthroughs_cards_json = json.dumps(cleaned, ensure_ascii=False)
        hero.save()
        return JsonResponse({'success': True, 'message': 'Research Breakthroughs section updated successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)



@content_admin_required
def homepage_faqs_page(request):
    hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
    faqs = HomeFAQ.objects.all().order_by('order', 'id')
    return render(request, 'contentcms/homepage_faqs.html', {
        'active': 'homepage_faqs',
        'hero': hero,
        'faqs': faqs,
    })


@content_admin_required
@require_POST
def save_homepage_faqs_header_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        hero, _ = SiteHeroConfig.objects.get_or_create(id=1)
        hero.home_faq_active = bool(data.get('home_faq_active', True))
        hero.home_faq_badge = data.get('home_faq_badge', hero.home_faq_badge).strip()
        hero.home_faq_title = data.get('home_faq_title', hero.home_faq_title).strip()
        hero.home_faq_title_highlight = data.get('home_faq_title_highlight', hero.home_faq_title_highlight).strip()
        hero.home_faq_description = data.get('home_faq_description', hero.home_faq_description).strip()
        hero.home_faq_show_support = bool(data.get('home_faq_show_support', True))
        hero.home_faq_support_badge_top = data.get('home_faq_support_badge_top', hero.home_faq_support_badge_top).strip()
        hero.home_faq_support_location = data.get('home_faq_support_location', hero.home_faq_support_location).strip()
        hero.home_faq_support_category = data.get('home_faq_support_category', hero.home_faq_support_category).strip()
        hero.home_faq_support_title = data.get('home_faq_support_title', hero.home_faq_support_title).strip()
        hero.home_faq_support_desc = data.get('home_faq_support_desc', hero.home_faq_support_desc).strip()
        hero.home_faq_chat_btn_text = data.get('home_faq_chat_btn_text', hero.home_faq_chat_btn_text).strip()
        hero.home_faq_chat_btn_url = data.get('home_faq_chat_btn_url', hero.home_faq_chat_btn_url).strip()
        hero.home_faq_email_btn_text = data.get('home_faq_email_btn_text', hero.home_faq_email_btn_text).strip()
        hero.home_faq_email_btn_url = data.get('home_faq_email_btn_url', hero.home_faq_email_btn_url).strip()
        hero.save()
        return JsonResponse({'success': True, 'message': 'Homepage FAQ settings saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def save_homepage_faq_api(request):
    try:
        data = json.loads(request.body.decode('utf-8'))
        fid = data.get('id')
        faq = get_object_or_404(HomeFAQ, id=fid) if fid else HomeFAQ()
        q = data.get('question', '').strip()
        a = data.get('answer', '').strip()
        if not q or not a:
            return JsonResponse({'success': False, 'error': 'Question and Answer are required'}, status=400)
        faq.question = q
        faq.answer = a
        faq.category = data.get('category', 'general').strip() or 'general'
        faq.order = int(data.get('order', 0))
        if 'is_active' in data:
            faq.is_active = bool(data.get('is_active'))
        faq.save()
        return JsonResponse({'success': True, 'message': 'Homepage FAQ saved successfully!'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def toggle_homepage_faq_api(request, faq_id):
    try:
        faq = get_object_or_404(HomeFAQ, id=faq_id)
        faq.is_active = not faq.is_active
        faq.save()
        return JsonResponse({'success': True, 'is_active': faq.is_active, 'message': 'Status updated.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@content_admin_required
@require_POST
def delete_homepage_faq_api(request, faq_id):
    try:
        faq = get_object_or_404(HomeFAQ, id=faq_id)
        faq.delete()
        return JsonResponse({'success': True, 'message': 'Homepage FAQ deleted.'})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=400)
