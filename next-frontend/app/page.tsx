import React from 'react';
import type { Metadata } from 'next';
import Link from 'next/link';
import {
  Sparkles,
  ArrowRight,
  ShieldCheck,
  Zap,
  Bot,
  PenTool,
  Image as ImageIcon,
  FileText,
  Code,
  Globe,
  FileCode,
  BarChart3,
  Languages,
  Star,
  Layers,
  Clock,
  MapPin,
  GraduationCap,
  Briefcase,
  CheckCircle2,
  Cpu,
  BookOpen,
  Fuel,
  Car,
  FileDown,
  Award,
  Check,
  X
} from 'lucide-react';
import Navbar from '@/components/Navbar';
import Footer from '@/components/Footer';
import UseCasesSection from '@/components/UseCasesSection';
import PricingSection from '@/components/PricingSection';
import FAQSection from '@/components/FAQSection';
import { HOME_FAQS } from '@/components/homeFaqsData';
import { getLandingCMS } from '@/lib/api';

const CHAT_URL = 'https://chat.axomai.co.in/';

const TOOL_ICONS: Record<string, React.ElementType> = {
  'fa-solid fa-brain': Bot,
  'fa-solid fa-pen-nib': PenTool,
  'fa-solid fa-wand-magic-sparkles': ImageIcon,
  'fa-solid fa-file-pdf': FileText,
  'fa-solid fa-code': Code,
  'fa-solid fa-globe': Globe,
  'fa-solid fa-file-contract': FileCode,
  'fa-solid fa-chart-pie': BarChart3,
  'fa-solid fa-language': Languages,
  'fa-solid fa-gas-pump': Fuel,
  'fa-solid fa-book-open': BookOpen,
};

const TARGET_KEYWORDS = [
  'axom ai',
  'ai axom',
  'assam ai',
  'ai in assam',
  'artificial intelligence company in assam',
  'assam ai startups',
  'assamese llm',
  'large language models',
  'indigenous model development',
  'guwahati ai',
  'in-house ai model development',
  'northeast india ai',
  'axom fuelcheck',
  'axom ai notes generator',
];


const PRODUCTION_CAPABILITIES = [
  {
    id: 1,
    title: 'Axom FuelCheck™ Engine',
    badge: 'Automotive AI',
    tagline: 'MoRTH & SIAM E20 Compatibility',
    description:
      'India’s verified automotive compliance engine. Evaluate 60+ Bikes, Scooters, and Cars across 15+ OEMs for E5, E10, E20, and E100 petrol with official manual citations and real-time AI doubt clearing.',
    icon: Fuel,
    action_url: '/tools/fuel-checker',
    action_text: 'Launch Fuel Checker',
    accent: 'from-blue-500/20 to-cyan-500/10 text-blue-600 dark:text-blue-400 border-blue-500/30',
  },
  {
    id: 2,
    title: 'Pedagogical AI Notes Generator',
    badge: 'Study & Exams',
    tagline: 'APSC, AHSEC & Word .docx Export',
    description:
      'Converts textbook chapters, syllabus PDFs, and lecture topics into structured study notes with executive summaries, formulas, high-yield exam tips, mind maps, and instant Microsoft Word (.docx) export.',
    icon: BookOpen,
    action_url: '/tools/ai-notes-generator',
    action_text: 'Generate AI Notes',
    accent: 'from-amber-500/20 to-orange-500/10 text-amber-600 dark:text-amber-400 border-amber-500/30',
  },
  {
    id: 3,
    title: 'Sovereign Assamese Language LLM',
    badge: 'Indigenous Model',
    tagline: 'Progya 8B & 68K Vernacular Tokenizer',
    description:
      'Assam’s foundational intelligence eliminating Bengali script confusion with 99.4% orthographic precision. Grounded in Assam history, literature, administrative terminology, and regional culture.',
    icon: Bot,
    action_url: 'https://chat.axomai.co.in/',
    action_text: 'Start Assamese Chat',
    accent: 'from-emerald-500/20 to-teal-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/30',
  },
  {
    id: 4,
    title: 'Scanned Assamese Document & Jamabandi OCR',
    badge: 'Document Vision',
    tagline: 'Historical Land Records & Gazettes',
    description:
      'Extracts and transcribes handwritten or degraded Assamese typography from Jamabandi land records, Chitha registers, court summons, and government gazettes with bilingual query answers.',
    icon: FileText,
    action_url: '/tools/chat-with-pdf',
    action_text: 'Chat with Scanned Docs',
    accent: 'from-teal-500/20 to-emerald-500/10 text-teal-600 dark:text-teal-400 border-teal-500/30',
  },
  {
    id: 5,
    title: 'Vernacular Speech & Studio Voice AI',
    badge: 'Audio AI',
    tagline: 'Xuna Conformer ASR & Puhor TTS',
    description:
      'Studio-grade 24kHz Flow-Matching Diffusion voice synthesis and vernacular ASR operating at 0.261x RTF on CPU, capturing authentic Brahmaputra valley dialects, accents, and cadence.',
    icon: Languages,
    action_url: '/tools/voice-notes-generator',
    action_text: 'Try Voice Intelligence',
    accent: 'from-purple-500/20 to-indigo-500/10 text-purple-600 dark:text-purple-400 border-purple-500/30',
  },
  {
    id: 6,
    title: 'Creative Visual Studio & FLUX Art',
    badge: 'Generative Studio',
    tagline: 'FLUX & Diffusion Art Synthesis',
    description:
      'High-definition visual generation powered by FLUX diffusion models. Translates Assamese cultural prompts and modern design briefs into 4K wallpapers, marketing creatives, and custom illustrations.',
    icon: ImageIcon,
    action_url: '/tools/ai-image-generator',
    action_text: 'Open Image Studio',
    accent: 'from-fuchsia-500/20 to-pink-500/10 text-fuchsia-600 dark:text-fuchsia-400 border-fuchsia-500/30',
  },
];

export async function generateMetadata(): Promise<Metadata> {
  const cms = await getLandingCMS().catch(() => null);
  const seo = cms?.seo;

  const title = "Axom AI — Assam's AI Company & Assamese LLM Platform";
  const description =
    "Axom AI is Guwahati's Assam AI company leading AI in Assam with Assamese LLM & in-house model development—chat, FuelCheck, Notes & 20+ sovereign AI tools.";

  const canonicalUrl = 'https://axomai.co.in/';
  const ogImage = seo?.og_image_url || 'https://axomai.co.in/static/dist/hero/assam.avif';

  return {
    title,
    description,
    keywords: TARGET_KEYWORDS,
    alternates: {
      canonical: canonicalUrl,
      languages: {
        'en-IN': 'https://axomai.co.in/',
        'as-IN': 'https://axomai.co.in/',
        'x-default': 'https://axomai.co.in/',
      },
    },
    openGraph: {
      title,
      description,
      url: canonicalUrl,
      siteName: "Axom AI – Indigenous Artificial Intelligence Company",
      type: 'website',
      locale: 'en_IN',
      images: [
        {
          url: ogImage,
          width: 1200,
          height: 630,
          alt: "Axom AI – An Indigenous Artificial Intelligence Company from Assam, India",
        },
      ],
    },
    twitter: {
      card: 'summary_large_image',
      title,
      description,
      images: [ogImage],
    },
    robots: {
      index: true,
      follow: true,
      googleBot: {
        index: true,
        follow: true,
        'max-video-preview': -1,
        'max-image-preview': 'large',
        'max-snippet': -1,
      },
    },
    other: {
      'geo.region': 'IN-AS',
      'geo.placename': 'Guwahati, Assam, India',
      'geo.position': '26.1445;91.7362',
      'ICBM': '26.1445, 91.7362',
      'dc.coverage': 'Assam, Northeast India, India',
      'dc.creator': 'Samarjit Kashyap',
      'dc.publisher': 'Axom AI Technologies',
      'dc.language': 'as, en, hi',
      'citation_title': 'Axom AI – Indigenous Artificial Intelligence Company & Regional Model Developer from Assam, India',
      'citation_publisher': 'Axom AI',
      'citation_author': 'Samarjit Kashyap',
      'rating': 'general',
      'revisit-after': '1 days',
    },
  };
}
export const dynamic = 'force-dynamic';
export const revalidate = 0;

export default async function HomePage() {
  const cms = await getLandingCMS().catch(() => null);

  const hero = cms?.hero;
  const logos = cms?.logos || [];
  const entity = cms?.entity_profile;
  const explore = cms?.explore;
  const testimonialsHeader = cms?.testimonials_header;
  const testimonials = testimonialsHeader?.items || [];
  const insightsHeader = cms?.insights_header;
  const articles = insightsHeader?.articles || [];

  // ==========================================
  // UNIFIED JSON-LD MULTI-SCHEMA GRAPH
  // Optimized for Google, Bing, SearchGPT, Perplexity AI, Claude & Gemini
  // ==========================================
  const unifiedSchemaGraph = {
    '@context': 'https://schema.org',
    '@graph': [
      // 1. Organization, ResearchOrganization & LocalBusiness Schema (Guwahati Entity Authority)
      {
        '@type': ['Organization', 'ResearchOrganization', 'LocalBusiness'],
        '@id': 'https://axomai.co.in/#organization',
        name: 'Axom AI',
        legalName: 'Axom AI Technologies',
        alternateName: [
          'AI Axom',
          'Assam AI',
          'অসম এআই',
          'AxomAI',
          'Axom AI Guwahati',
          'Assam AI Company',
          'Axom AI 2.0',
          'Axom AI Research Lab'
        ],
        slogan: "An Indigenous Artificial Intelligence Company from Assam, India",
        description:
          "Axom AI is Assam's premier indigenous Artificial Intelligence company and foundation research laboratory, headquartered in Guwahati, Assam, India. Founded by AI researcher Samarjit Kashyap, Axom AI builds sovereign Large Language Models (Progya 8B), full-duplex multimodal agents (XUWOR), vernacular ASR (Xuna), 24kHz flow-matching voice synthesis (Puhor), neural translation bridges (Xetu), pedagogical study engines (AI Notes Generator), and certified automotive compliance checkers (Axom FuelCheck).",
        url: 'https://axomai.co.in/',
        logo: 'https://axomai.co.in/static/dist/hero/assam.avif',
        image: 'https://axomai.co.in/static/dist/hero/assam.avif',
        foundingDate: '2024',
        foundingLocation: {
          '@type': 'Place',
          name: 'Guwahati, Assam, India',
          address: {
            '@type': 'PostalAddress',
            streetAddress: 'G.S. Road, Guwahati',
            addressLocality: 'Guwahati',
            addressRegion: 'Assam',
            postalCode: '781001',
            addressCountry: 'IN',
          },
          geo: {
            '@type': 'GeoCoordinates',
            latitude: 26.1445,
            longitude: 91.7362,
          },
        },
        address: {
          '@type': 'PostalAddress',
          streetAddress: 'Guwahati AI Research Center, G.S. Road',
          addressLocality: 'Guwahati',
          addressRegion: 'Assam',
          postalCode: '781001',
          addressCountry: 'IN',
        },
        founder: {
          '@type': 'Person',
          name: 'Samarjit Kashyap',
          jobTitle: 'Lead Developer',
          url: 'https://axomai.co.in/about',
        },
        areaServed: [
          { '@type': 'AdministrativeArea', name: 'Assam' },
          { '@type': 'City', name: 'Guwahati' },
          { '@type': 'AdministrativeArea', name: 'Northeast India' },
          { '@type': 'Country', name: 'India' },
        ],
        knowsLanguage: ['as', 'en', 'hi'],
        knowsAbout: [
          'Artificial Intelligence in Assam',
          'Assam AI',
          'AI in Assam',
          'AI Companies in Assam',
          'AI Companies in Guwahati',
          'Best AI Companies in Assam',
          'Indigenous AI Company Assam',
          'Assamese Large Language Model (LLM)',
          'Assam AI Model Development',
          'Axom AI Brain Progya 8B Dense LLM',
          'Axom AI Master XUWOR Multimodal Conversational AI',
          'Axom AI Speech Xuna Conformer ASR',
          'Axom AI Voice Puhor Flow-Matching TTS',
          'Axom AI Bridge Xetu Neural Translation',
          'Axom Fuel Compatibility Checker (Axom FuelCheck E5 to E100)',
          'AI Notes Generator with Word docx Export',
          'Scanned Assamese Document OCR Jamabandi',
          'Vernacular 68096 Token Vocabulary',
          'Regional AI Solutions for Northeast India',
        ],
        hasOfferCatalog: {
          '@type': 'OfferCatalog',
          name: 'Axom AI Sovereign Production Suite',
          itemListElement: [
            {
              '@type': 'Offer',
              itemOffered: {
                '@type': 'SoftwareApplication',
                name: 'Axom FuelCheck™ Automotive Compatibility Engine',
                description: 'India’s premier verified automotive ethanol fuel compatibility checker for 60+ vehicle models covering E5 to E100 blends cited against MoRTH and SIAM.',
                url: 'https://axomai.co.in/tools/fuel-checker',
              },
            },
            {
              '@type': 'Offer',
              itemOffered: {
                '@type': 'SoftwareApplication',
                name: 'Axom AI Notes Generator',
                description: 'Pedagogical study notes generator for APSC and university students with Word .docx export, formulas, exam tips, and Mermaid mind maps.',
                url: 'https://axomai.co.in/tools/ai-notes-generator',
              },
            },
            {
              '@type': 'Offer',
              itemOffered: {
                '@type': 'SoftwareApplication',
                name: 'Axom AI Conversational Chat',
                description: 'Sovereign conversational AI with 99.4% Assamese script accuracy eliminating Bengali character confusion.',
                url: 'https://chat.axomai.co.in/',
              },
            },
            {
              '@type': 'Offer',
              itemOffered: {
                '@type': 'SoftwareApplication',
                name: 'Scanned Assamese OCR & Jamabandi Document Reader',
                description: 'Specialized optical character recognition for scanned Assamese paperwork, government gazettes, and Jamabandi land records.',
                url: 'https://axomai.co.in/tools/chat-with-pdf',
              },
            },
            {
              '@type': 'Offer',
              itemOffered: {
                '@type': 'SoftwareApplication',
                name: 'Axom Vernacular Voice Notes Transcriber',
                description: 'Speech-to-text intelligence powered by Xuna Conformer ASR delivering 0.261x real-time factor on CPU.',
                url: 'https://axomai.co.in/tools/voice-notes-generator',
              },
            },
            {
              '@type': 'Offer',
              itemOffered: {
                '@type': 'SoftwareApplication',
                name: 'Axom Creative Visual Studio & FLUX Art',
                description: 'High-definition image generation from Assamese and English natural language descriptions using FLUX diffusion models.',
                url: 'https://axomai.co.in/tools/ai-image-generator',
              },
            },
          ],
        },
        sameAs: [
          'https://x.com/AXOM__AI',
          'https://www.linkedin.com/company/ai-axom/',
          'https://huggingface.co/axom-ai',
          'https://github.com/axom-ai',
        ],
      },

      // 2. WebSite Schema
      {
        '@type': 'WebSite',
        '@id': 'https://axomai.co.in/#website',
        url: 'https://axomai.co.in/',
        name: 'Axom AI',
        alternateName: ['AI Axom', 'Assam AI', 'অসম এআই', 'AxomAI', 'AI in Assam', 'Axom AI Guwahati', 'Assam Indigenous AI'],
        description:
          "Assam's premier indigenous Artificial Intelligence company, research lab, and sovereign AI platform.",
        inLanguage: ['as', 'en', 'hi'],
        publisher: { '@id': 'https://axomai.co.in/#organization' },
        potentialAction: {
          '@type': 'SearchAction',
          target: {
            '@type': 'EntryPoint',
            urlTemplate: 'https://axomai.co.in/tools?q={search_term_string}',
          },
          'query-input': 'required name=search_term_string',
        },
      },

      // 3. Core Software Applications
      {
        '@type': 'SoftwareApplication',
        '@id': 'https://axomai.co.in/#software-platform',
        name: 'Axom AI Sovereign Platform',
        operatingSystem: 'Web, Android, iOS, Windows, macOS, Linux',
        applicationCategory: 'BusinessApplication, Productivity, ArtificialIntelligence, EducationalApplication',
        description:
          "Assam's premier sovereign AI platform offering native Assamese conversational chat, Axom FuelCheck ethanol tool, AI Notes Generator with Docx export, OCR, and 20+ creative tools.",
        url: 'https://axomai.co.in',
        author: { '@id': 'https://axomai.co.in/#organization' },
        offers: {
          '@type': 'Offer',
          price: '0',
          priceCurrency: 'INR',
        },
      },
      {
        '@type': 'SoftwareApplication',
        '@id': 'https://axomai.co.in/tools/fuel-checker#software',
        name: 'Axom FuelCheck™',
        operatingSystem: 'Web Browser',
        applicationCategory: 'AutomotiveApplication, Utility',
        description: 'Verified Indian vehicle ethanol fuel compatibility checker (E5 to E100) covering 60+ vehicle models and 15+ OEMs with official manual citations.',
        url: 'https://axomai.co.in/tools/fuel-checker',
        author: { '@id': 'https://axomai.co.in/#organization' },
      },
      {
        '@type': 'SoftwareApplication',
        '@id': 'https://axomai.co.in/tools/ai-notes-generator#software',
        name: 'Axom AI Notes Generator',
        operatingSystem: 'Web Browser',
        applicationCategory: 'EducationalApplication, StudyAid',
        description: 'Pedagogical study notes generator for APSC CCE, board exams, and universities with structured chapters, formulas, star tips, and Word .docx export.',
        url: 'https://axomai.co.in/tools/ai-notes-generator',
        author: { '@id': 'https://axomai.co.in/#organization' },
      },

      // 4. Research Foundation Models (Scholarly & Model Developer Authority)
      {
        '@type': 'ResearchProject',
        '@id': 'https://axomai.co.in/research/axomai-brain-progya/#model',
        name: 'Axom AI Brain — Progya (প্ৰজ্ঞা)',
        alternateName: 'Progya 8B Dense Assamese LLM',
        description: 'Proprietary 8B Dense Assamese Foundation Large Language Model trained on a custom 68,096-token vocabulary across 6.19 million culturally curated records.',
        url: 'https://axomai.co.in/research/axomai-brain-progya/',
        funder: { '@id': 'https://axomai.co.in/#organization' },
      },
      {
        '@type': 'ResearchProject',
        '@id': 'https://axomai.co.in/research/axomai-multimodal-xuwor/#model',
        name: 'Axom AI Master — XUWOR (সুঁৱৰ)',
        alternateName: 'XUWOR Multimodal Conversational AI',
        description: 'Full-duplex multimodal conversational agent with cross-modal attention operating under 3.8GB RAM for edge device deployment.',
        url: 'https://axomai.co.in/research/axomai-multimodal-xuwor/',
        funder: { '@id': 'https://axomai.co.in/#organization' },
      },
      {
        '@type': 'ResearchProject',
        '@id': 'https://axomai.co.in/research/axomai-speech-xuna/#model',
        name: 'Axom AI Speech — Xuna',
        alternateName: 'Xuna 600M Conformer ASR',
        description: '600M Conformer-based automatic speech recognition model for high-noise vernacular Assamese dialects, achieving 0.261x real-time factor on CPU.',
        url: 'https://axomai.co.in/research/axomai-speech-xuna/',
        funder: { '@id': 'https://axomai.co.in/#organization' },
      },
      {
        '@type': 'ResearchProject',
        '@id': 'https://axomai.co.in/research/axomai-voice-puhor/#model',
        name: 'Axom AI Voice — Puhor (পোহৰ)',
        alternateName: 'Puhor 24kHz Flow-Matching Diffusion Voice Model',
        description: 'Studio-grade 24kHz Flow-Matching Diffusion Transformer voice synthesis model capturing natural Assamese speech prosody, intonation, and regional dialects.',
        url: 'https://axomai.co.in/research/axomai-voice-puhor/',
        funder: { '@id': 'https://axomai.co.in/#organization' },
      },
      {
        '@type': 'ResearchProject',
        '@id': 'https://axomai.co.in/research/axomai-trans-xetu/#model',
        name: 'Axom AI Bridge — Xetu (সেতু)',
        alternateName: 'Xetu 200M Translation Bridge',
        description: '200M Seq2Seq neural machine translation bridge scoring 38.6 BLEU for high-precision Assamese-English cross-lingual alignment.',
        url: 'https://axomai.co.in/research/axomai-trans-xetu/',
        funder: { '@id': 'https://axomai.co.in/#organization' },
      },

      // 5. FAQPage Schema for SearchGPT, Perplexity & Google Rich Snippets
      {
        '@type': 'FAQPage',
        '@id': 'https://axomai.co.in/#faq',
        mainEntity: ((cms?.home_faqs_section?.items && cms.home_faqs_section.items.length > 0) ? cms.home_faqs_section.items : HOME_FAQS).map((faq: any) => ({
          '@type': 'Question',
          name: faq.question,
          acceptedAnswer: {
            '@type': 'Answer',
            text: faq.answer,
          },
        })),
      },

      // 6. BreadcrumbList Schema
      {
        '@type': 'BreadcrumbList',
        '@id': 'https://axomai.co.in/#breadcrumb',
        itemListElement: [
          {
            '@type': 'ListItem',
            position: 1,
            name: 'Home',
            item: 'https://axomai.co.in/',
          },
        ],
      },
    ],
  };

  return (
    <>
      {/* Multi-Schema JSON-LD Graph Injection */}
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(unifiedSchemaGraph) }}
      />

      <Navbar header={cms?.header} />

      <main className="flex-1 pt-20">
        
        {/* ==================== HERO SECTION ==================== */}
        {/* Dark container keeps the scenic Assam tea & river hero backdrop crisp in both modes */}
        <div className="dark">
        <section className="relative min-h-[520px] flex items-center justify-center overflow-hidden pt-6 pb-8 sm:pt-8 sm:pb-10">
          <div
            className="hero-bg absolute inset-0 bg-cover bg-center"
            style={{ backgroundImage: `url('${hero?.hero_bg_image_url || 'https://axomai.co.in/static/dist/hero/assam.avif'}')` }}
          />
          <div className="hero-overlay absolute inset-0" />

          <div className="relative max-w-5xl mx-auto px-5 text-center z-10">
            {/* Authority Badge: Explicit Positioning as Assam's Indigenous AI Company */}
            <div className="inline-flex items-center px-3.5 py-1.5 rounded-full bg-white/90 dark:bg-black/70 border border-fuchsia-500/50 text-fuchsia-800 dark:text-fuchsia-300 text-xs sm:text-sm font-black uppercase tracking-wider mb-4 shadow-2xl backdrop-blur-md">
              {hero?.badge_text || "An Indigenous AI Company from Assam • অসমৰ থলুৱা এআই কোম্পানী"}
            </div>

            {/* Keyword-Rich H1 Headline targeting "Artificial Intelligence Company in Assam", "Assamese LLM" */}
            <h1 className="text-3xl sm:text-5xl lg:text-[3.25rem] font-black text-emerald-950 dark:text-white tracking-tight leading-[1.08] mb-4">
              {hero?.main_heading_prefix || 'Axom AI —'} <br className="hidden sm:inline" />
              <span className="gradient-text">
                {hero?.main_heading_highlight || "Artificial Intelligence Company in Assam"}
              </span>
            </h1>

            {/* Subheadings with Local Script and Regional Identity */}
            <p className="font-assamese text-sm sm:text-lg text-fuchsia-900 dark:text-fuchsia-200 font-semibold mb-2 max-w-3xl mx-auto leading-relaxed">
              {hero?.subheading_assamese || 'অসমৰ থলুৱা কৃত্ৰিম বুদ্ধিমত্তা কোম্পানী — গুৱাহাটীৰ পৰা অসমীয়া ভাষাৰ AI মডেল আৰু আধুনিক জেনেৰেটিভ প্ৰযুক্তিৰ বিকাশ।'}
            </p>
            <p className="text-xs sm:text-sm text-slate-800 dark:text-gray-300 max-w-3xl mx-auto leading-relaxed mb-6 font-medium">
              {hero?.subheading_english || 'Headquartered in Guwahati, Axom AI pioneers in-house AI model development and Assamese Large Language Models (LLMs), alongside generative image technology and 20+ verified tools for Assam, India and beyond.'}
            </p>

            {/* CTAs */}
            <div className="flex flex-wrap items-center justify-center gap-3.5 mb-6">
              <a
                href={hero?.cta_primary_url || CHAT_URL}
                className="btn-primary text-sm sm:text-base px-7 py-3 rounded-full inline-flex items-center gap-2 shadow-2xl transition transform hover:-translate-y-0.5"
              >
                <span>{hero?.cta_primary_text || 'Start Chatting Free'}</span>
                <ArrowRight className="w-4 h-4" />
              </a>
              <a
                href={hero?.cta_secondary_url || '/tools'}
                className="btn-ghost text-sm sm:text-base px-7 py-3 rounded-full inline-flex items-center gap-2 transition"
              >
                <span>{hero?.cta_secondary_text || 'Explore AI Tools'}</span>
              </a>
            </div>

            {/* Trust Badges */}
            <div className="flex flex-wrap items-center justify-center gap-6 text-xs text-slate-700 dark:text-gray-400 font-semibold">
              <div className="flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                <span>{hero?.trust_badge_1 || '100% Free Tier • No Card Required'}</span>
              </div>
              <div className="flex items-center gap-2">
                <Zap className="w-4 h-4 text-amber-600 dark:text-amber-400" />
                <span>{hero?.trust_badge_2 || 'Sub-second Indian Edge compute'}</span>
              </div>
              <div className="flex items-center gap-2">
                <span>Guwahati, Assam, India</span>
              </div>
            </div>
          </div>
        </section>
        </div>

        {/* ==================== AEO DIRECT ANSWER & ENTITY PROFILE BOX ==================== */}
        {entity?.active !== false && (
          <section className="py-14 relative bg-[#f0fdf4] dark:bg-[#04060d] border-b border-emerald-900/10 dark:border-white/5">
            <div className="max-w-5xl mx-auto px-5">
              <div className="p-6 sm:p-9 rounded-3xl border border-fuchsia-500/30 bg-gradient-to-br from-fuchsia-100/40 dark:from-fuchsia-950/40 via-white/90 dark:via-slate-900/90 to-emerald-50 dark:to-black shadow-2xl backdrop-blur-md">
                <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                  <div className="inline-flex items-center px-3.5 py-1.5 rounded-full bg-fuchsia-500/15 border border-fuchsia-500/30 text-fuchsia-700 dark:text-fuchsia-300 text-[11px] font-black uppercase tracking-wider">
                    {entity?.badge_text || "Assam's Sovereign AI Entity Profile"}
                  </div>
                  <span className="text-xs text-emerald-700 dark:text-emerald-400 font-bold">
                    {entity?.verified_text || "Official Verified Platform"}
                  </span>
                </div>

                <h2 className="text-2xl sm:text-3xl font-black text-emerald-950 dark:text-white tracking-tight mb-3">
                  {entity?.heading || "What is Axom AI? (Assam AI Definition & Architecture)"}
                </h2>

                {entity?.description ? (
                  <div
                    className="text-xs sm:text-sm text-slate-800 dark:text-slate-200 leading-relaxed mb-6 space-y-3 [&_a]:text-fuchsia-700 dark:[&_a]:text-fuchsia-300 [&_a]:underline [&_a]:font-semibold"
                    dangerouslySetInnerHTML={{ __html: entity.description }}
                  />
                ) : (
                  <div className="text-xs sm:text-sm text-slate-800 dark:text-slate-200 leading-relaxed mb-6 space-y-3">
                    <p>
                      <strong>Axom AI</strong> (<em>AI Axom</em>, <em>Assam AI</em>, or <em>অসম এআই</em>) is an <strong>indigenous Artificial Intelligence company and technology platform headquartered in Guwahati, Assam, India</strong>. Developed by AI researcher <strong>Samarjit Kashyap</strong>, Axom AI conducts specialized in-house R&amp;D focused on <strong>Assamese Large Language Models (LLMs)</strong>, generative image technology, and regional voice AI.
                    </p>
                    <p>
                      The platform bridges the regional linguistic divide with <strong>99.4% script purity</strong> via the <code>axomai-trans-xetu</code> engine (eliminating Bengali alphabet confusion), while delivering an integrated ecosystem of <strong>20+ verified production tools</strong>.
                    </p>
                  </div>
                )}

                {/* Core AI Innovations & Research Models Links (Dynamic from CMS) */}
                {(entity?.links?.length ?? 1) > 0 && (
                  <div className="p-4 sm:p-5 rounded-2xl bg-white/60 dark:bg-black/30 border border-fuchsia-500/25">
                    <div className="text-[11px] font-black uppercase tracking-wider text-fuchsia-800 dark:text-fuchsia-300 mb-3 text-center">
                      {entity?.links_heading || 'Core AI Innovations & Research Model Publications'}
                    </div>
                    <div className="flex flex-wrap justify-center gap-2 text-xs">
                      {(entity?.links || [
                        { title: 'Axom AI Speech — Xuna', url: 'https://axomai.co.in/research/axomai-speech-xuna/' },
                        { title: 'Axom AI Master — XUWOR (সুঁৱৰ)', url: 'https://axomai.co.in/research/axomai-multimodal-xuwor/' },
                        { title: 'Axom AI Brain — Progya (প্ৰজ্ঞা)', url: 'https://axomai.co.in/research/axomai-brain-progya/' },
                        { title: 'Axom AI Voice — Puhor (পোহৰ)', url: 'https://axomai.co.in/research/axomai-voice-puhor/' },
                        { title: 'Axom AI Bridge — Xetu (সেতু)', url: 'https://axomai.co.in/research/axomai-trans-xetu/' },
                      ]).map((lnk: { title: string; url: string }, idx: number) => (
                        <a
                          key={idx}
                          href={lnk.url || '#'}
                          className="inline-flex items-center px-3.5 py-1.5 rounded-xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:border-fuchsia-500 hover:text-fuchsia-700 dark:hover:text-fuchsia-300 font-semibold transition shadow-sm"
                        >
                          <span>{lnk.title}</span>
                        </a>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </section>
        )}

        {/* ==================== AXOM AI PROPRIETARY RESEARCH MODELS SHOWCASE ==================== */}
        {cms?.research_models?.active !== false && (
        <section className="py-20 md:py-28 relative bg-[#f0fdf4] dark:bg-[#070b14] border-b border-emerald-900/10 dark:border-white/5">
          <div className="max-w-7xl mx-auto px-5">
            <div className="text-center max-w-3xl mx-auto mb-16">
              <div className="inline-flex items-center px-3.5 py-1.5 rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-800 dark:text-emerald-300 text-[11px] font-black uppercase tracking-wider mb-4">
                <span>{cms?.research_models?.badge || 'Core Foundation Models • Axom AI Research Lab'}</span>
              </div>
              <h2 className="text-3xl sm:text-4xl md:text-5xl font-black text-emerald-950 dark:text-white tracking-tight leading-tight mb-4">
                {cms?.research_models?.title_prefix || 'Proprietary AI Models Engineered in'}{' '}
                <span className="gradient-text">{cms?.research_models?.title_highlight || 'Assam'}</span>
              </h2>
              <p className="text-slate-700 dark:text-gray-400 text-sm sm:text-base leading-relaxed">
                {cms?.research_models?.subtitle || 'Explore the foundation language models, full-duplex conversational agents, and vernacular speech engines developed in Guwahati for Northeast India.'}
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mb-12">
              {(cms?.research_models?.items || [{"badge": "8B Foundation LLM", "title": "Axom AI Brain — Progya (প্ৰজ্ঞা)", "subtitle": "8 Billion Parameter Dense Assamese Large Language Model", "description": "Assam’s sovereign 8 Billion parameter dense foundation model. Engineered with 68,096 native Assamese tokens, grounded in 6.19M cultural records, and running on 8 GB CPU inference with strict zero-hallucination guardrails.", "link_text": "Read Model Research", "link_url": "https://axomai.co.in/research/axomai-brain-progya/", "icon": "cpu"}, {"badge": "Full-Duplex Multimodal", "title": "Axom AI Master — XUWOR (সুঁৱৰ)", "subtitle": "Sovereign Conversational Multimodal Intelligence", "description": "The first full-duplex conversational AI ecosystem for Assam, orchestrating low-latency ASR, the 8B cognitive Progya brain, Flow-Matching voice synthesis, and translation under 3.8 GB RAM footprint.", "link_text": "Read Model Research", "link_url": "https://axomai.co.in/research/axomai-multimodal-xuwor/", "icon": "layers"}, {"badge": "Speech & Translation", "title": "Axom AI Xuna (শুনা) & Xetu (সেতু)", "subtitle": "600M Conformer ASR & 200M Translation Engine", "description": "600M parameter hybrid Conformer-CTC speech recognition engine running at 0.261x RTF (3.8x faster than live speech) paired with the 200M Xetu neural bridge achieving 38.6 BLEU with morphological case preservation.", "link_text": "Read Model Research", "link_url": "https://axomai.co.in/research/axomai-speech-xuna/", "icon": "languages"}]).map((m: any, idx: number) => {
                const palette = idx % 3 === 0
                  ? { border: 'hover:border-fuchsia-500/50', iconBox: 'bg-fuchsia-500/15 text-fuchsia-700 dark:text-fuchsia-400', badge: 'bg-fuchsia-500/15 border-fuchsia-500/30 text-fuchsia-800 dark:text-fuchsia-300', titleHover: 'group-hover:text-fuchsia-600 dark:group-hover:text-fuchsia-400', sub: 'text-fuchsia-800 dark:text-fuchsia-400', link: 'text-fuchsia-700 dark:text-fuchsia-400' }
                  : idx % 3 === 1
                  ? { border: 'hover:border-purple-500/50', iconBox: 'bg-purple-500/15 text-purple-700 dark:text-purple-400', badge: 'bg-purple-500/15 border-purple-500/30 text-purple-800 dark:text-purple-300', titleHover: 'group-hover:text-purple-600 dark:group-hover:text-purple-400', sub: 'text-purple-800 dark:text-purple-400', link: 'text-purple-700 dark:text-purple-400' }
                  : { border: 'hover:border-emerald-500/50', iconBox: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-400', badge: 'bg-emerald-500/15 border-emerald-500/30 text-emerald-800 dark:text-emerald-300', titleHover: 'group-hover:text-emerald-600 dark:group-hover:text-emerald-400', sub: 'text-emerald-800 dark:text-emerald-400', link: 'text-emerald-700 dark:text-emerald-400' };
                const IconComp = m.icon === 'layers' ? Layers : m.icon === 'languages' ? Languages : Cpu;
                return (
                  <div key={idx} className={`glass-card rounded-2xl p-7 flex flex-col justify-between ${palette.border} transition-all duration-300 shadow-xl group hover:-translate-y-1`}>
                    <div>
                      <div className="flex items-center justify-between mb-5">
                        <div className={`w-12 h-12 rounded-xl ${palette.iconBox} flex items-center justify-center`}>
                          <IconComp size={24} />
                        </div>
                        <span className={`px-2.5 py-1 rounded-full border ${palette.badge} text-[10px] uppercase font-black tracking-wider`}>
                          {m.badge}
                        </span>
                      </div>
                      <h3 className={`text-xl font-bold text-emerald-950 dark:text-white mb-1 ${palette.titleHover} transition-colors`}>
                        {m.title}
                      </h3>
                      <div className={`text-xs ${palette.sub} font-semibold mb-3`}>
                        {m.subtitle}
                      </div>
                      <p className="text-xs sm:text-sm text-slate-700 dark:text-gray-400 leading-relaxed mb-6">
                        {m.description}
                      </p>
                    </div>
                    <a
                      href={m.link_url || 'https://axomai.co.in/research/'}
                      className={`inline-flex items-center gap-1.5 text-xs font-bold ${palette.link} group-hover:gap-2.5 transition-all pt-4 border-t border-emerald-900/10 dark:border-white/5`}
                    >
                      <span>{m.link_text || 'Read Model Research'}</span>
                      <ArrowRight size={14} />
                    </a>
                  </div>
                );
              })}
            </div>

            <div className="text-center">
              <a
                href={cms?.research_models?.cta_url || 'https://axomai.co.in/research/'}
                className="btn-primary inline-flex items-center gap-2 px-8 py-4 rounded-full text-sm sm:text-base shadow-xl transition transform hover:-translate-y-0.5"
              >
                <span>{cms?.research_models?.cta_text || 'Explore All Research & Model Papers'}</span>
                <ArrowRight size={16} />
              </a>
            </div>
          </div>
        </section>
        )}

        {/* ==================== STRATEGIC ADVANTAGE: INDIGENOUS AI RESEARCH & DIFFERENTIATION ==================== */}
        {cms?.strategic_advantage?.active !== false && (
        <section className="py-20 md:py-28 relative bg-[#f0fdf4] dark:bg-[#0b1220] border-b border-emerald-900/10 dark:border-white/5">
          <div className="max-w-6xl mx-auto px-5">
            <div className="text-center max-w-3xl mx-auto mb-14">
              <div className="inline-flex items-center px-3.5 py-1.5 rounded-full bg-fuchsia-500/15 border border-fuchsia-500/30 text-fuchsia-800 dark:text-fuchsia-300 text-[11px] font-black uppercase tracking-wider mb-4">
                <span>{cms?.strategic_advantage?.badge || 'Indigenous AI Research & Strategic Advantage'}</span>
              </div>
              <h2 className="text-3xl sm:text-4xl md:text-5xl font-black text-emerald-950 dark:text-white tracking-tight leading-tight mb-4">
                {cms?.strategic_advantage?.title_prefix || 'Building AI from Assam.'}{' '}
                <span className="gradient-text">{cms?.strategic_advantage?.title_highlight || 'For India and Beyond.'}</span>
              </h2>
              <p className="text-slate-700 dark:text-gray-400 text-sm sm:text-base leading-relaxed">
                {cms?.strategic_advantage?.subtitle || 'Discover how Axom AI pioneers indigenous language intelligence, regional multimodal infrastructure, and verified public utilities — engineered natively from Guwahati, Assam.'}
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {(cms?.strategic_advantage?.items || [{"number": "01", "badge": "Linguistic Precision", "title": "Native Assamese Linguistic Sovereignty", "metrics": "99.4% Script Precision • 68,096 Vocabulary Tokens", "description": "Eliminates Bengali script overlap (correcting Bengali ‘র’ contamination into authentic Assamese ‘ৰ’ and ‘ৱ’). Preserves authentic grammatical cases (vibhakti) and classical literary syntax across 6.19 million cultural training tokens.", "footer_label": "Research Model:", "link_text": "Xetu Translation & Progya Tokenizer", "link_url": "https://axomai.co.in/research/axomai-trans-xetu/", "theme": "emerald"}, {"number": "02", "badge": "Vernacular Multimodal", "title": "Proprietary Vernacular Speech & Voice AI", "metrics": "Puhor 24kHz Voice • Xuna Conformer ASR", "description": "First-of-its-kind Flow-Matching Diffusion Transformer voice synthesis delivering studio-grade 24,000 Hz audio with zero hallucination and authentic Assamese emotional cadence, paired with 0.26x Real-Time Factor vernacular speech recognition.", "footer_label": "Research Model:", "link_text": "Puhor Voice & Xuna ASR Models", "link_url": "https://axomai.co.in/research/axomai-voice-puhor/", "theme": "purple"}, {"number": "03", "badge": "Actionable Intelligence", "title": "Verified Public Utility Engines", "metrics": "Zero Hallucination • Deterministic Public Utilities", "description": "Moving beyond open-ended chat prompts to verified public utilities: India's authoritative Axom FuelCheck™ (E5–E100 compatibility across 15+ OEMs with official manual citations) and pedagogical AI Notes Generator with native Microsoft Word (.docx) export for APSC, AHSEC, and SEBA.", "footer_label": "Production Tools:", "link_text": "Explore 20+ Production AI Tools", "link_url": "/tools", "theme": "teal"}, {"number": "04", "badge": "Data Sovereignty & Access", "title": "Sovereign Data Residency & Indian Pricing", "metrics": "DPDP Act 2023 Compliant • ₹0 Free Tier • UPI from ₹199", "description": "Full data residency under Indian jurisdiction with low-latency edge compute. Zero foreign USD credit-card friction — democratizing advanced AI across Assam and Northeast India with genuine ₹0 free tiers and domestic UPI via Razorpay.", "footer_label": "Accessibility:", "link_text": "View Transparent Indian Pricing", "link_url": "/pricing", "theme": "amber"}]).map((c: any, idx: number) => {
                const t = c.theme || (idx === 0 ? 'emerald' : idx === 1 ? 'purple' : idx === 2 ? 'teal' : 'amber');
                const pal = t === 'purple'
                  ? { card: 'hover:border-purple-500/40', badge: 'bg-purple-500/15 text-purple-800 dark:text-purple-300 border-purple-500/25', metrics: 'text-purple-700 dark:text-purple-400', link: 'text-purple-700 dark:text-purple-400' }
                  : t === 'teal'
                  ? { card: 'hover:border-emerald-500/40', badge: 'bg-teal-500/15 text-teal-800 dark:text-teal-300 border-teal-500/25', metrics: 'text-emerald-700 dark:text-emerald-400', link: 'text-emerald-700 dark:text-emerald-400' }
                  : t === 'amber'
                  ? { card: 'hover:border-amber-500/40', badge: 'bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-500/25', metrics: 'text-amber-700 dark:text-amber-400', link: 'text-amber-700 dark:text-amber-400' }
                  : { card: 'hover:border-fuchsia-500/40', badge: 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-300 border-emerald-500/25', metrics: 'text-fuchsia-700 dark:text-fuchsia-400', link: 'text-fuchsia-700 dark:text-fuchsia-400' };
                return (
                  <div key={idx} className={`rounded-3xl p-7 sm:p-9 bg-white/80 dark:bg-slate-900/80 border border-emerald-900/15 dark:border-white/10 shadow-xl backdrop-blur-md flex flex-col justify-between ${pal.card} transition`}>
                    <div>
                      <div className="flex items-center justify-between mb-4">
                        <span className={`text-[11px] font-black uppercase tracking-wider px-3 py-1 rounded-full border ${pal.badge}`}>
                          {c.badge}
                        </span>
                        <span className="text-xs font-bold text-slate-500 dark:text-gray-400">{c.number || String(idx + 1).padStart(2, '0')}</span>
                      </div>
                      <h3 className="text-xl sm:text-2xl font-black text-emerald-950 dark:text-white mb-2">
                        {c.title}
                      </h3>
                      <div className={`text-xs font-semibold ${pal.metrics} mb-4`}>
                        {c.metrics}
                      </div>
                      <p className="text-xs sm:text-sm text-slate-700 dark:text-slate-300 leading-relaxed mb-6">
                        {c.description}
                      </p>
                    </div>
                    <div className="pt-4 border-t border-slate-200/80 dark:border-white/10 flex items-center justify-between">
                      <span className="text-xs text-slate-600 dark:text-gray-400 font-medium">{c.footer_label || 'Learn More:'}</span>
                      <a href={c.link_url || '/'} className={`text-xs font-bold ${pal.link} hover:underline`}>
                        {c.link_text || 'Explore'}
                      </a>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </section>
        )}

        {/* ==================== WHAT AXOM AI HAS BUILT (RESEARCH ACCOMPLISHMENTS) ==================== */}
        {cms?.breakthroughs?.active !== false && (
        <section className="py-20 md:py-28 relative bg-[#f0fdf4] dark:bg-[#070b14] border-b border-emerald-900/10 dark:border-white/5">
          <div className="max-w-6xl mx-auto px-5">
            <div className="text-center max-w-3xl mx-auto mb-14">
              <div className="inline-flex items-center px-3.5 py-1.5 rounded-full bg-indigo-500/15 border border-indigo-500/30 text-indigo-800 dark:text-indigo-300 text-[11px] font-black uppercase tracking-wider mb-4">
                <span>{cms?.breakthroughs?.badge || 'Research Breakthroughs & Engineering Milestones'}</span>
              </div>
              <h2 className="text-3xl sm:text-4xl md:text-5xl font-black text-emerald-950 dark:text-white tracking-tight leading-tight mb-4">
                {cms?.breakthroughs?.title_prefix || 'What Axom AI Has Built for'}{' '}
                <span className="gradient-text">{cms?.breakthroughs?.title_highlight || 'Assam & Northeast India'}</span>
              </h2>
              <p className="text-slate-700 dark:text-gray-400 text-sm sm:text-base leading-relaxed">
                {cms?.breakthroughs?.subtitle || 'Concrete scientific models, full-duplex conversational agents, and vernacular speech engines developed to solve regional linguistic and computing challenges.'}
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-12">
              {(cms?.breakthroughs?.items || [{"number": "01", "badge": "Linguistic Foundation", "title": "Native Assamese Tokenizer", "metrics": "68,096 Vocabulary Tokens • 6.19M Cultural Records", "description": "Engineered 68,096 native Assamese tokens across 6.19M cultural records, eliminating token fragmentation and Bengali character substitution seen in generic global models.", "footer_label": "Research Paper:", "link_text": "Progya Tokenizer Architecture", "link_url": "https://axomai.co.in/research/axomai-brain-progya/", "theme": "fuchsia"}, {"number": "02", "badge": "Generative Voice AI", "title": "24kHz Flow-Matching Voice Synthesis", "metrics": "Studio-Grade 24,000 Hz Audio • Zero Audio Hallucination", "description": "Axom AI Puhor (পোহৰ) delivers studio-grade 24,000 Hz Flow-Matching Diffusion Transformer (DiT) voice synthesis with zero audio hallucination and native Assamese emotional cadence.", "footer_label": "Research Paper:", "link_text": "Puhor Flow-Matching Paper", "link_url": "https://axomai.co.in/research/axomai-voice-puhor/", "theme": "purple"}, {"number": "03", "badge": "Vernacular Speech Recognition", "title": "High-Noise Vernacular Speech Recognition", "metrics": "0.261x Real-Time Factor • Low-Cost CPU Compute", "description": "Axom AI Xuna achieves 0.261x Real-Time Factor (3.8x faster than live speech) on low-cost CPU instances, providing robust transcription across diverse regional accents and high-noise environments.", "footer_label": "Research Paper:", "link_text": "Xuna Conformer Benchmarks", "link_url": "https://axomai.co.in/research/axomai-speech-xuna/", "theme": "sky"}, {"number": "04", "badge": "Neural Translation Bridge", "title": "38.6 BLEU Neural Translation Engine", "metrics": "Grammatical Vibhakti • Classical Orthography Preservation", "description": "Axom AI Xetu achieves 38.6 BLEU on English-Assamese translation benchmarks while strictly preserving grammatical vibhakti, case markers, and classical orthography.", "footer_label": "Research Paper:", "link_text": "Xetu Translation Evaluation", "link_url": "https://axomai.co.in/research/axomai-trans-xetu/", "theme": "emerald"}]).map((c: any, idx: number) => {
                const t = c.theme || (idx === 0 ? 'fuchsia' : idx === 1 ? 'purple' : idx === 2 ? 'sky' : 'emerald');
                const pal = t === 'purple'
                  ? { card: 'hover:border-purple-500/40', badge: 'bg-purple-500/15 text-purple-800 dark:text-purple-300 border-purple-500/25', metrics: 'text-purple-700 dark:text-purple-400', link: 'text-purple-700 dark:text-purple-400' }
                  : t === 'sky'
                  ? { card: 'hover:border-sky-500/40', badge: 'bg-sky-500/15 text-sky-800 dark:text-sky-300 border-sky-500/25', metrics: 'text-sky-700 dark:text-sky-400', link: 'text-sky-700 dark:text-sky-400' }
                  : t === 'emerald'
                  ? { card: 'hover:border-emerald-500/40', badge: 'bg-emerald-500/15 text-emerald-800 dark:text-emerald-300 border-emerald-500/25', metrics: 'text-emerald-700 dark:text-emerald-400', link: 'text-emerald-700 dark:text-emerald-400' }
                  : { card: 'hover:border-fuchsia-500/40', badge: 'bg-fuchsia-500/15 text-fuchsia-800 dark:text-fuchsia-300 border-fuchsia-500/25', metrics: 'text-fuchsia-700 dark:text-fuchsia-400', link: 'text-fuchsia-700 dark:text-fuchsia-400' };
                return (
                  <div key={idx} className={`rounded-3xl p-7 sm:p-9 bg-white/80 dark:bg-slate-900/80 border border-emerald-900/15 dark:border-white/10 shadow-xl backdrop-blur-md flex flex-col justify-between ${pal.card} transition`}>
                    <div>
                      <div className="flex items-center justify-between mb-4">
                        <span className={`text-[11px] font-black uppercase tracking-wider px-3 py-1 rounded-full border ${pal.badge}`}>
                          {c.badge}
                        </span>
                        <span className="text-xs font-bold text-slate-500 dark:text-gray-400">{c.number || String(idx + 1).padStart(2, '0')}</span>
                      </div>
                      <h3 className="text-xl sm:text-2xl font-black text-emerald-950 dark:text-white mb-2">
                        {c.title}
                      </h3>
                      <div className={`text-xs font-semibold ${pal.metrics} mb-4`}>
                        {c.metrics}
                      </div>
                      <p className="text-xs sm:text-sm text-slate-700 dark:text-slate-300 leading-relaxed mb-6">
                        {c.description}
                      </p>
                    </div>
                    <div className="pt-4 border-t border-slate-200/80 dark:border-white/10 flex items-center justify-between">
                      <span className="text-xs text-slate-600 dark:text-gray-400 font-medium">{c.footer_label || 'Research Paper:'}</span>
                      <a href={c.link_url || 'https://axomai.co.in/research/'} className={`text-xs font-bold ${pal.link} hover:underline`}>
                        {c.link_text || 'Read Paper'}
                      </a>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="text-center">
              <a
                href={cms?.breakthroughs?.cta_url || 'https://axomai.co.in/research/'}
                className="btn-primary inline-flex items-center gap-2 px-8 py-4 rounded-full text-sm sm:text-base shadow-xl transition transform hover:-translate-y-0.5"
              >
                <span>{cms?.breakthroughs?.cta_text || 'Explore All Research & Model Papers'}</span>
                <ArrowRight size={16} />
              </a>
            </div>
          </div>
        </section>
        )}

        {/* ==================== EXPLORE AI PLATFORM CAPABILITIES (Dynamic from CMS 2. Explore Section) ==================== */}
        {explore?.active !== false && (
        <section id="tools" className="py-20 md:py-28 relative bg-[#f0fdf4] dark:bg-[#0b1220]">
          <div className="max-w-7xl mx-auto px-5">
            <div className="text-center max-w-3xl mx-auto mb-14">
              <div className="inline-flex items-center px-3.5 py-1.5 rounded-full bg-slate-900/5 dark:bg-white/5 border border-slate-300 dark:border-white/10 text-slate-800 dark:text-slate-200 text-xs font-bold uppercase tracking-wider mb-4 shadow-sm">
                <span>{explore?.badge || 'Platform Infrastructure & AI Capabilities'}</span>
              </div>
              <h2 className="text-3xl sm:text-4xl md:text-5xl font-black text-emerald-950 dark:text-white tracking-tight leading-tight mb-4">
                {explore?.title_prefix || 'A Complete AI Toolkit'}{' '}
                <span className="gradient-text">{explore?.title_highlight || 'for Modern Needs'}</span>
              </h2>
              <p className="text-slate-600 dark:text-gray-400 text-sm sm:text-base leading-relaxed">
                {explore?.subheading || 'State-of-the-art regional language models, verified automotive engineering utilities, pedagogical revision engines, and high-throughput document intelligence.'}
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
              {(explore?.features && explore.features.length > 0 ? explore.features : PRODUCTION_CAPABILITIES).map((f: any, i: number) => {
                const Icon = f.icon;
                const actionUrl = f.action_url || '/tools';
                const isExternal = actionUrl.startsWith('http');
                const fallbackMatch = PRODUCTION_CAPABILITIES.find((p) => p.action_url === actionUrl || p.title === f.title);
                const grad = f.gradient_color || '';
                const colorTail = grad.includes('blue') ? 'text-blue-600 dark:text-blue-400 border-blue-500/30'
                  : grad.includes('amber') ? 'text-amber-600 dark:text-amber-400 border-amber-500/30'
                  : grad.includes('emerald') ? 'text-emerald-600 dark:text-emerald-400 border-emerald-500/30'
                  : grad.includes('teal') ? 'text-teal-600 dark:text-teal-400 border-teal-500/30'
                  : grad.includes('purple') ? 'text-purple-600 dark:text-purple-400 border-purple-500/30'
                  : grad.includes('fuchsia') || grad.includes('pink') ? 'text-fuchsia-600 dark:text-fuchsia-400 border-fuchsia-500/30'
                  : 'text-indigo-600 dark:text-indigo-400 border-indigo-500/30';
                const accent = f.accent || `${grad || 'from-indigo-500/20 to-purple-500/10'} ${colorTail}`;
                const actionText = f.action_text || fallbackMatch?.action_text || 'Explore Tool';
                return (
                  <div
                    key={f.id || i}
                    className="glass-card rounded-2xl p-6 sm:p-7 flex flex-col justify-between group hover:border-slate-400 dark:hover:border-white/20 hover:shadow-xl transition-all duration-300"
                  >
                    <div>
                      <div className="flex items-center justify-between mb-5">
                        <div className={`w-12 h-12 rounded-xl bg-gradient-to-br ${accent} border grid place-items-center`}>
                          {f.icon_class ? <i className={`${f.icon_class} text-lg`} /> : Icon ? <Icon className="w-6 h-6" /> : <Sparkles className="w-6 h-6" />}
                        </div>
                        {f.badge && (
                          <span className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-white/5 border border-slate-200 dark:border-white/10 text-[10px] uppercase font-bold tracking-wider text-slate-700 dark:text-slate-300">
                            {f.badge}
                          </span>
                        )}
                      </div>
                      <h3 className="text-lg sm:text-xl font-bold text-slate-900 dark:text-white mb-2 group-hover:text-fuchsia-600 dark:group-hover:text-fuchsia-400 transition-colors">
                        {f.title}
                      </h3>
                      <div className="text-xs text-fuchsia-700 dark:text-fuchsia-400 font-semibold mb-3">{f.tagline}</div>
                      <p className="text-xs sm:text-sm text-slate-600 dark:text-gray-400 leading-relaxed mb-6">{f.description}</p>
                    </div>

                    {isExternal ? (
                      <a
                        href={actionUrl}
                        className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-900 dark:text-white group-hover:gap-2.5 transition-all pt-4 border-t border-slate-200 dark:border-white/5"
                      >
                        <span>{actionText}</span>
                        <ArrowRight className="w-3.5 h-3.5 text-fuchsia-600 dark:text-fuchsia-400" />
                      </a>
                    ) : (
                      <Link
                        href={actionUrl}
                        className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-900 dark:text-white group-hover:gap-2.5 transition-all pt-4 border-t border-slate-200 dark:border-white/5"
                      >
                        <span>{actionText}</span>
                        <ArrowRight className="w-3.5 h-3.5 text-fuchsia-600 dark:text-fuchsia-400" />
                      </Link>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Bottom Directory Button */}
            <div className="mt-12 text-center">
              <Link
                href="/tools"
                className="inline-flex items-center gap-2 px-8 py-3.5 rounded-full bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-700 hover:border-slate-500 text-slate-900 dark:text-white font-bold text-sm shadow-md transition transform hover:-translate-y-0.5"
              >
                <span>Explore All 20+ Production AI Tools</span>
                <ArrowRight className="w-4 h-4 text-fuchsia-600 dark:text-fuchsia-400" />
              </Link>
            </div>
          </div>
        </section>
        )}

        {/* ==================== USE CASES ==================== */}
        {cms?.usecases_header && <UseCasesSection header={cms.usecases_header} />}

        {/* ==================== TESTIMONIALS ==================== */}
        {testimonialsHeader?.active && testimonials.length > 0 && (
          <section className="py-20 md:py-28 relative border-t border-emerald-900/10 dark:border-white/5 bg-[#f0fdf4] dark:bg-[#05070e]">
            <div className="max-w-7xl mx-auto px-5 mb-12 text-center">
              <div className="inline-flex items-center px-3.5 py-1.5 rounded-full bg-fuchsia-500/15 border border-fuchsia-500/30 text-fuchsia-700 dark:text-fuchsia-300 text-[11px] font-bold uppercase tracking-wider mb-4">
                <span>{testimonialsHeader.badge || 'Testimonials'}</span>
              </div>
              <h2 className="text-3xl sm:text-4xl md:text-5xl font-black text-emerald-950 dark:text-white tracking-tight leading-tight mb-4">
                {testimonialsHeader.title_prefix || 'Loved by Users'}{' '}
                <span className="gradient-text">{testimonialsHeader.title_highlight || 'Across Assam'}</span>
              </h2>
              <p className="text-slate-600 dark:text-gray-400 text-sm sm:text-base leading-relaxed max-w-xl mx-auto">
                {testimonialsHeader.subheading || 'Real stories from students, creators and founders using Axom AI daily.'}
              </p>
            </div>

            <div className="testimonials-marquee">
              <div className="testimonials-inner">
                {testimonials.concat(testimonials).map((t, i) => (
                  <div
                    key={i}
                    className="w-[320px] sm:w-[380px] glass-card rounded-2xl p-6 flex flex-col justify-between shrink-0"
                  >
                    <div>
                      <div className="flex items-center gap-1 text-amber-700 dark:text-amber-400 text-xs mb-4">
                        {[...Array(t.rating || 5)].map((_, idx) => (
                          <Star key={idx} className="w-3.5 h-3.5 fill-amber-400" />
                        ))}
                      </div>
                      <p className="font-assamese text-sm text-slate-800 dark:text-gray-200 leading-relaxed mb-4 italic">
                        &ldquo;{t.quote_assamese}&rdquo;
                      </p>
                      {t.quote_english && (
                        <p className="text-xs text-slate-600 dark:text-gray-400 leading-relaxed mb-4">&ldquo;{t.quote_english}&rdquo;</p>
                      )}
                    </div>
                    <div className="flex items-center gap-3 pt-4 border-t border-emerald-900/10 dark:border-white/5">
                      <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-fuchsia-600 to-purple-600 grid place-items-center text-white font-bold text-xs shadow-md">
                        {t.avatar_initials || 'AK'}
                      </div>
                      <div>
                        <div className="text-xs font-bold text-emerald-950 dark:text-white">{t.name}</div>
                        <div className="text-[10px] text-slate-600 dark:text-gray-400">{t.role_designation}</div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </section>
        )}

        {/* ==================== PRICING PLANS ==================== */}
        {cms?.pricing_header && <PricingSection header={cms.pricing_header} />}

        {/* ==================== INSIGHTS / BLOG PREVIEW ==================== */}
        {insightsHeader?.active && articles.length > 0 && (
          <section id="insights" className="py-20 md:py-28 relative border-t border-emerald-900/10 dark:border-white/5 bg-[#f0fdf4] dark:bg-[#0b1220]">
            <div className="max-w-7xl mx-auto px-5">
              <div className="flex flex-col md:flex-row md:items-end md:justify-between mb-12 gap-4">
                <div>
                  <div className="inline-flex items-center px-3.5 py-1.5 rounded-full bg-fuchsia-500/15 border border-fuchsia-500/30 text-fuchsia-700 dark:text-fuchsia-300 text-[11px] font-bold uppercase tracking-wider mb-4">
                    <span>{insightsHeader.badge || 'Insights'}</span>
                  </div>
                  <h2 className="text-3xl sm:text-4xl md:text-5xl font-black text-emerald-950 dark:text-white tracking-tight leading-tight mb-3">
                    {insightsHeader.title_prefix || 'Learn, Explore &'}{' '}
                    <span className="gradient-text">{insightsHeader.title_highlight || 'Stay Updated'}</span>
                  </h2>
                  <p className="text-slate-600 dark:text-gray-400 text-sm sm:text-base leading-relaxed max-w-lg">
                    {insightsHeader.subheading || 'Guides, tips and stories from the Axom AI team and community.'}
                  </p>
                </div>

                <Link
                  href="/blog"
                  className="text-fuchsia-700 dark:text-fuchsia-400 font-bold text-sm inline-flex items-center gap-1.5 hover:gap-2.5 transition-all"
                >
                  <span>{insightsHeader.view_all_text || 'View all articles'}</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
                {articles.map((art, i) => {
                  const fallbackGradients = [
                    'from-fuchsia-600 via-purple-600 to-indigo-100 dark:to-indigo-800',
                    'from-pink-600 via-rose-600 to-purple-100 dark:to-purple-800',
                    'from-amber-500 via-orange-600 to-red-700',
                    'from-cyan-500 via-blue-600 to-indigo-100 dark:to-indigo-800',
                  ];
                  const grad = fallbackGradients[i % fallbackGradients.length];

                  return (
                    <Link
                      key={art.id}
                      href={art.link || `/blog/${art.slug}/`}
                      className="glass-card rounded-2xl overflow-hidden flex flex-col group hover:border-fuchsia-500/50 transition-all duration-300 hover:-translate-y-1.5 shadow-lg shadow-black/40 hover:shadow-fuchsia-500/10"
                    >
                      {/* Top Image Banner */}
                      <div className={`h-40 relative overflow-hidden shrink-0 bg-gradient-to-br ${grad}`}>
                        {art.cover_image_url ? (
                          <img
                            src={art.cover_image_url}
                            alt={art.title}
                            className="w-full h-full object-cover absolute inset-0 transition-transform duration-500 group-hover:scale-105"
                          />
                        ) : (
                          <div className="absolute inset-0 flex items-center justify-center">
                            <div className="absolute inset-0 grid-bg opacity-30" />
                            <div className="w-11 h-11 rounded-2xl bg-emerald-900/5 dark:bg-white/10 backdrop-blur-md border border-emerald-900/25 dark:border-white/20 grid place-items-center text-emerald-950 dark:text-white shadow-xl group-hover:scale-110 transition-transform duration-300">
                              <Sparkles className="w-5 h-5 text-emerald-950 dark:text-white" />
                            </div>
                          </div>
                        )}
                        {/* Category Badge on Image */}
                        <div className="absolute bottom-3 left-3 text-[10px] uppercase tracking-wider text-emerald-950 dark:text-white font-bold bg-white/80 dark:bg-black/60 backdrop-blur-md px-2.5 py-1 rounded-md border border-emerald-900/20 dark:border-white/15 z-10 shadow-md">
                          {art.category_label || art.category}
                        </div>
                      </div>

                      {/* Card Content */}
                      <div className="p-5 flex flex-col flex-1 justify-between">
                        <div>
                          <div className="text-[11px] text-slate-600 dark:text-gray-400 font-medium mb-2 flex items-center justify-between">
                            <span>{art.published_at || 'Recent'}</span>
                            <span className="flex items-center gap-1 text-fuchsia-700 dark:text-fuchsia-300">
                              <Clock className="w-3 h-3" /> {art.read_time}
                            </span>
                          </div>

                          <h3 className="text-base font-bold text-emerald-950 dark:text-white mb-2 group-hover:text-fuchsia-700 dark:group-hover:text-fuchsia-300 transition-colors leading-snug line-clamp-2">
                            {art.title}
                          </h3>

                          <p className="text-xs text-slate-600 dark:text-gray-400 leading-relaxed mb-4 line-clamp-2">
                            {art.excerpt}
                          </p>
                        </div>

                        {/* Bottom Read Button */}
                        <div className="text-xs font-semibold text-fuchsia-700 dark:text-fuchsia-400 inline-flex items-center gap-1.5 group-hover:gap-2.5 transition-all pt-3 border-t border-emerald-900/10 dark:border-white/5 mt-auto">
                          <span>Read article</span>
                          <ArrowRight className="w-3.5 h-3.5" />
                        </div>
                      </div>
                    </Link>
                  );
                })}
              </div>
            </div>
          </section>
        )}

        {/* ==================== FAQ ==================== */}
        {cms?.home_faqs_section?.active !== false && (
          <FAQSection
            faqs={cms?.home_faqs_section?.items?.length ? cms.home_faqs_section.items : HOME_FAQS}
            badge={cms?.home_faqs_section?.badge}
            title={cms?.home_faqs_section?.title}
            titleHighlight={cms?.home_faqs_section?.title_highlight}
            description={cms?.home_faqs_section?.description}
            showSupportCard={cms?.home_faqs_section?.show_support_card}
            supportBadgeTop={cms?.home_faqs_section?.support_badge_top}
            supportBadgeLocation={cms?.home_faqs_section?.support_location}
            supportCategory={cms?.home_faqs_section?.support_category}
            supportTitle={cms?.home_faqs_section?.support_title}
            supportDescription={cms?.home_faqs_section?.support_desc}
            chatButtonText={cms?.home_faqs_section?.chat_btn_text}
            chatButtonUrl={cms?.home_faqs_section?.chat_btn_url}
            emailButtonText={cms?.home_faqs_section?.email_btn_text}
            emailButtonUrl={cms?.home_faqs_section?.email_btn_url}
          />
        )}

        {/* ==================== FINAL CTA ==================== */}
        <div className="dark">
        <section className="assam-bg py-24 md:py-32 relative border-t border-emerald-900/15 dark:border-white/10">
          <div className="max-w-4xl mx-auto px-5 text-center relative z-10">
            <div className="inline-flex items-center px-4 py-1.5 rounded-full bg-black/60 border border-fuchsia-500/40 text-fuchsia-700 dark:text-fuchsia-300 text-xs font-bold uppercase tracking-wider mb-6">
              <span>Start Today</span>
            </div>
            <h2 className="text-3xl sm:text-5xl md:text-6xl font-black text-emerald-950 dark:text-white tracking-tight leading-tight mb-6">
              Ready to Experience the Future of AI in Assam?
            </h2>
            <p className="text-base sm:text-lg text-slate-700 dark:text-gray-300 max-w-2xl mx-auto leading-relaxed mb-10">
              Join thousands of students, creators, developers, and businesses unlocking new possibilities every day with Axom AI.
            </p>
            <div className="flex flex-wrap items-center justify-center gap-4">
              <a
                href={CHAT_URL}
                className="btn-primary text-sm sm:text-base px-8 py-4 rounded-full inline-flex items-center gap-2 shadow-2xl transition transform hover:-translate-y-0.5"
              >
                <span>Start Chatting Free</span>
                <ArrowRight className="w-4 h-4" />
              </a>
              <Link
                href="/pricing"
                className="btn-ghost text-sm sm:text-base px-8 py-4 rounded-full inline-flex items-center gap-2 transition"
              >
                <span>View Transparent Pricing</span>
              </Link>
            </div>
          </div>
        </section>
        </div>

      </main>

      <Footer footer={cms?.footer} seo={cms?.seo} />
    </>
  );
}
