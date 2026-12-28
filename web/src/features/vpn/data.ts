export type Lang = 'en' | 'fr';
export const formats = [
  { id: 'hat', slug: 'ha-tunnel-plus', name: 'HA Tunnel Plus', ext: '.hat', short: 'HA', transport: 'SSH · TLS' },
  { id: 'netmod', slug: 'netmod-syna', name: 'NetMod Syna', ext: '.nm', short: 'NM', transport: 'SSH · HTTP' },
  { id: 'darktunnel', slug: 'darktunnel', name: 'DarkTunnel', ext: '.dark', short: 'DT', transport: 'SSH · TLS' },
  { id: 'socksip', slug: 'socksip', name: 'SocksIP', ext: '.sip', short: 'SI', transport: 'SOCKS · HTTP' },
  { id: 'zivpn', slug: 'zivpn', name: 'ZIVPN', ext: '.ziv', short: 'ZI', transport: 'UDP tunnel' },
  { id: 'orange', slug: 'orange', name: 'Orange classique', ext: '.dark', short: 'OR', transport: 'VLESS' },
  { id: 'orange2', slug: 'orange-2', name: 'Orange 2', ext: '.nm', short: 'O2', transport: 'SSH pool' },
  { id: 'npvt', slug: 'npv-tunnel', name: 'NPV Tunnel', ext: '.npvt', short: 'NP', transport: 'SSH · AES' },
  { id: 'ehi', slug: 'http-injector', name: 'HTTP Injector', ext: '.ehi', short: 'EH', transport: 'HTTP Injector' },
];
export function copy(lang: Lang, en: string, fr: string) { return lang === 'fr' ? fr : en; }
export function localizedPath(lang: Lang, path = '') { return `${lang === 'fr' ? '/fr' : ''}${lang === 'fr' && path === '/about' ? '/a-propos' : path}` || '/'; }
export const siteUrl = (import.meta.env['VITE_SITE_URL'] as string | undefined)?.replace(/\/$/, '');
export function seo(lang: Lang, path: string, title: string, description: string, privatePage = false) {
  const current = localizedPath(lang, path);
  const meta = [{ title: `${title} | VPN Files Generator` }, { name: 'description', content: description }, { name: 'keywords', content: lang === 'fr' ? 'orange illimité 4 jours, générateur vpn, ha tunnel, netmod, darktunnel, npv tunnel, http injector, fichiers vpn à la demande, parrainage vpn' : 'orange unlimited 4 days, vpn config generator, ha tunnel, netmod, darktunnel, npv tunnel, http injector, on-demand vpn files, vpn referral' }, { property: 'og:title', content: `${title} | VPN Files Generator` }, { property: 'og:description', content: description }, { property: 'og:type', content: 'website' }, { property: 'og:locale', content: lang === 'fr' ? 'fr_FR' : 'en_US' }, { name: 'twitter:card', content: 'summary_large_image' }, ...(privatePage ? [{ name: 'robots', content: 'noindex,follow' }] : [])];
  const structured = privatePage ? [] : [{ type: 'application/ld+json', children: JSON.stringify(path.startsWith('/configs/') ? { '@context': 'https://schema.org', '@type': 'TechArticle', headline: title, description, inLanguage: lang, ...(siteUrl ? { url: siteUrl + current } : {}) } : { '@context': 'https://schema.org', '@type': 'WebApplication', name: 'VPN Files Generator', applicationCategory: 'UtilitiesApplication', operatingSystem: 'Web', description, inLanguage: lang, featureList: ['Orange unlimited up to 4 days (Orange 2)', 'HA Tunnel Plus', 'NetMod Syna', 'DarkTunnel', 'NPV Tunnel', 'HTTP Injector', 'SocksIP', 'ZIVPN', 'Stars and weekly wheel', 'Diamonds for custom durations', 'Referral rewards'], offers: { '@type': 'Offer', price: '0', priceCurrency: 'USD' }, ...(siteUrl ? { url: siteUrl + current } : {}) }).replace(/</g, '\\u003c') }];
  const origin = siteUrl || '';
  return { meta: [...meta, { property: 'og:url', content: origin + current }], scripts: structured, links: [{ rel: 'canonical', href: origin + current }, { rel: 'alternate', hrefLang: 'en', href: origin + localizedPath('en', path) }, { rel: 'alternate', hrefLang: 'fr', href: origin + localizedPath('fr', path) }, { rel: 'alternate', hrefLang: 'x-default', href: origin + localizedPath('en', path) }] };
}
