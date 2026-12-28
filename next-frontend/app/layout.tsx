import type { Metadata, Viewport } from 'next';
import './globals.css';
import CookieConsent from '../components/CookieConsent';

// AXOMAI-LIGHT: the site follows the OS theme (light is the Axomai Browser look). The tools and the chat keep their dark look.
const THEME_JS = `(function(){try{var h=document.documentElement,q=window.matchMedia('(prefers-color-scheme: dark)');function app(){return /^\\/(tools|chat)(\\/|$)/.test(location.pathname)}h.classList.toggle('dark',app()||q.matches);q.addEventListener('change',function(e){if(!app())h.classList.toggle('dark',e.matches)})}catch(e){}})();`;

export const viewport: Viewport = {
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#f0fdf4' },
    { media: '(prefers-color-scheme: dark)', color: '#0b1220' },
  ],
  width: 'device-width',
  initialScale: 1,
};

export const metadata: Metadata = {
  metadataBase: new URL('https://axomai.co.in/'),
  title: {
    default: "Axom AI — Assam's AI Company & Assamese LLM Platform",
    template: '%s | Axom AI',
  },
  description: "Axom AI is Guwahati's Assam AI company leading AI in Assam with Assamese LLM & in-house model development—chat, FuelCheck, Notes & 20+ sovereign AI tools.",
  keywords: [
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
  ],
  alternates: {
    canonical: 'https://axomai.co.in/',
    languages: {
      'en-IN': 'https://axomai.co.in/',
      'as-IN': 'https://axomai.co.in/',
      'x-default': 'https://axomai.co.in/',
    },
  },
  authors: [{ name: 'Axom AI', url: 'https://axomai.co.in/' }],
  creator: 'Axom AI',
  publisher: 'Axom AI',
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
  openGraph: {
    type: 'website',
    locale: 'en_IN',
    url: 'https://axomai.co.in/',
    siteName: 'Axom AI',
    title: "Axom AI — Assam's AI Company & Assamese LLM Platform",
    description: "Axom AI is Guwahati's Assam AI company leading AI in Assam with Assamese LLM & in-house model development—chat, FuelCheck, Notes & 20+ sovereign AI tools.",
    images: [
      {
        url: 'https://axomai.co.in/static/dist/hero/assam.avif',
        width: 1200,
        height: 630,
        alt: 'Axom AI Platform',
      },
    ],
  },
  icons: {
    icon: [
      { url: '/favicon.ico' },
      { url: '/favicon.png', type: 'image/png' },
      { url: '/favicon-32x32.png', sizes: '32x32', type: 'image/png' },
      { url: '/favicon-16x16.png', sizes: '16x16', type: 'image/png' },
    ],
    apple: [
      { url: '/apple-touch-icon.png', sizes: '180x180', type: 'image/png' },
    ],
  },
  twitter: {
    card: 'summary_large_image',
    title: "Axom AI — Assam's AI Company & Assamese LLM Platform",
    description: "Axom AI is Guwahati's Assam AI company leading AI in Assam with Assamese LLM & in-house model development—chat, FuelCheck, Notes & 20+ sovereign AI tools.",
    images: ['https://axomai.co.in/static/dist/hero/assam.avif'],
  },
  other: {
    'msvalidate.01': 'CB3FFAB9260C37F10E027874F5FA9326',
    'yandex-verification': 'ec3d751d293b8dd8',
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en-IN" className="scroll-smooth" suppressHydrationWarning>
      <head>
        <meta name="msvalidate.01" content="CB3FFAB9260C37F10E027874F5FA9326" />
        <meta name="yandex-verification" content="ec3d751d293b8dd8" />
        <script dangerouslySetInnerHTML={{ __html: THEME_JS }} />
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,400;0,500;0,600;0,700;0,800;1,400;1,600&family=Noto+Sans+Bengali:wght@400;600;700&display=swap"
          rel="stylesheet"
        />
        <link
          rel="stylesheet"
          href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css"
        />

        {/* Google Tag Manager (Google Analytics) is NOT loaded here: components/CookieConsent.tsx loads it only after the visitor accepts analytics cookies */}
        {/* Google Identity Services (OAuth 2.0 / Sign In) */}
        <script src="https://accounts.google.com/gsi/client" async defer></script>
      </head>
      <body className="antialiased min-h-screen flex flex-col justify-between">
        {children}
        <CookieConsent />
      </body>
    </html>
  );
}
