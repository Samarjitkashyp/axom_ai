import { MetadataRoute } from 'next';

export default function robots(): MetadataRoute.Robots {
  const bots = [
    'Googlebot',
    'Bingbot',
    'OAI-SearchBot',
    'ChatGPT-User',
    'GPTBot',
    'PerplexityBot',
    'ClaudeBot',
    'Claude-SearchBot',
    'Google-Extended',
    'Applebot',
    'Applebot-Extended',
    'Meta-ExternalAgent',
    'Amazonbot',
    'DuckAssistBot',
    'cohere-ai',
    '*',
  ];

  const rules = bots.map((bot) => ({
    userAgent: bot,
    allow: ['/', '/llms.txt', '/llms-full.txt'],
    disallow: [
      '/admin-panel/',
      '/api/',
      '/accounts/',
      '/auth/',
      '/axomai-admin/',
      '/axomai-content/',
      '/axomai-user/',
    ],
  }));

  return {
    rules,
    sitemap: [
      'https://axomai.co.in/sitemap_index.xml',
      'https://axomai.co.in/sitemap.xml',
    ],
  };
}
