import { writeFileSync } from 'node:fs';
const origin = process.env.VITE_SITE_URL?.replace(/\/$/, '');
if (!origin || !/^https:\/\/[^/]+$/.test(origin)) throw new Error('Set VITE_SITE_URL to your public HTTPS origin without a path.');
const slugs = ['ha-tunnel-plus','netmod-syna','darktunnel','socksip','zivpn','orange','orange-2','npv-tunnel','http-injector'];
const paths = ['', '/about', '/premium', '/privacy', ...slugs.map(s => `/configs/${s}`)];
const escape = s => s.replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;');
let xml = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">';
for (const path of paths) for (const lang of ['en','fr']) {
  const en = origin + (path || '/');
  const fr = origin + '/fr' + (path === '/about' ? '/a-propos' : path);
  xml += `<url><loc>${escape(lang === 'fr' ? fr : en)}</loc><xhtml:link rel="alternate" hreflang="en" href="${escape(en)}"/><xhtml:link rel="alternate" hreflang="fr" href="${escape(fr)}"/><xhtml:link rel="alternate" hreflang="x-default" href="${escape(en)}"/></url>`;
}
writeFileSync('public/sitemap.xml', xml + '</urlset>');
writeFileSync('public/robots.txt', `User-agent: *\nAllow: /\nDisallow: /account\nDisallow: /history\nDisallow: /admin\nDisallow: /fr/account\nDisallow: /fr/history\nDisallow: /fr/admin\n\nUser-agent: GPTBot\nAllow: /\n\nUser-agent: Google-Extended\nAllow: /\n\nUser-agent: Googlebot\nAllow: /\n\nUser-agent: PerplexityBot\nAllow: /\n\nUser-agent: ClaudeBot\nAllow: /\n\nUser-agent: Bingbot\nAllow: /\n\nSitemap: ${origin}/sitemap.xml\n`);
console.log(`${paths.length * 2} public bilingual URLs written to sitemap.xml.`);
