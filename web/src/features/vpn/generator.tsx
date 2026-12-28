import { useState, useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from '@tanstack/react-router';
import { ArrowRight, Check, Download, FileKey2, Globe2, LockKeyhole, Radio, RefreshCw, ShieldCheck } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { copy, formats, type Lang } from './data';
import { request, type Country, type Network, type Quota, type Generation, cacheFile, downloadFile } from './api';
import { useSession } from './session';
import { Shell, GuideLinks } from './shell';
import { telegramShareUrl } from './viral';
export function Home({ lang }: { lang: Lang }) {
  const t = (en: string, fr: string) => copy(lang, en, fr);
  const edges = [
    {
      title: t('Orange unlimited ~4 days', 'Orange illimité ~4 jours'),
      text: t(
        'Orange 2 server pool for NetMod, Dark Tunnel or NPV Tunnel — multi-day profiles generated on demand, not recycled channel posts.',
        'Pool Orange 2 pour NetMod, Dark Tunnel ou NPV Tunnel — profils multi-jours générés à la demande, pas des posts de canal recyclés.',
      ),
    },
    {
      title: t('All major formats', 'Tous les formats majeurs'),
      text: t(
        'HA Tunnel, NetMod, DarkTunnel, SocksIP, ZIVPN, NPV Tunnel, HTTP Injector and classic Orange — one guided flow.',
        'HA Tunnel, NetMod, DarkTunnel, SocksIP, ZIVPN, NPV Tunnel, HTTP Injector et Orange classique — un seul parcours guidé.',
      ),
    },
    {
      title: t('Stars, wheel & diamonds', 'Étoiles, roue & diamants'),
      text: t(
        'Earn stars via referral or streaks, spin the weekly wheel, unlock custom durations with diamonds.',
        'Gagnez des étoiles (parrainage, séries), tournez la roue hebdo, débloquez des durées sur mesure avec des diamants.',
      ),
    },
    {
      title: t('Generated on demand', 'Généré à la demande'),
      text: t(
        'Built when you click Generate — with honest limits, never “unlimited forever” promises.',
        'Créé au clic sur Générer — avec des limites honnêtes, jamais « illimité pour toujours ».',
      ),
    },
  ];
  return (
    <Shell lang={lang}>
      <section className="intro page-width">
        <div className="eyebrow">
          <span className="tiny-square" />
          {t('ORANGE ~4 DAYS · ON-DEMAND VPN', 'ORANGE ~4 JOURS · VPN À LA DEMANDE')}
        </div>
        <h1>
          {t('Orange unlimited ~4 days & VPN files at click time', 'Orange illimité ~4 jours & fichiers VPN au clic')}
          <span className="heading-dot">.</span>
        </h1>
        <p>
          {t(
            'Generate Orange 2 multi-day profiles plus HA Tunnel, NetMod, DarkTunnel, NPV Tunnel and HTTP Injector when you need them — not when a channel decides to post.',
            'Générez des profils Orange 2 multi-jours plus HA Tunnel, NetMod, DarkTunnel, NPV Tunnel et HTTP Injector quand vous en avez besoin — pas quand un canal décide de poster.',
          )}
        </p>
        <p className="intro-sub">
          {t(
            'Telegram groups redistribute uploads. We generate for your app, country and network — with stars, wheel, diamonds and referral rewards.',
            'Les groupes Telegram redistribuent des uploads. Nous générons pour votre app, pays et réseau — avec étoiles, roue, diamants et parrainage.',
          )}
        </p>
        <div className="intro-actions">
          <Button asChild size="lg">
            <a href="#generator">
              {t('Start generating', 'Commencer à générer')}
              <ArrowRight />
            </a>
          </Button>
          <Link className="intro-link" to={lang === 'fr' ? '/fr/a-propos' : '/about'}>
            {t('Why not a file dump?', 'Pourquoi pas un dépôt de fichiers ?')}
          </Link>
        </div>
      </section>

      <section className="page-width edge-section">
        <div className="section-heading">
          <div className="eyebrow">{t('WHY THIS GENERATOR', 'POURQUOI CE GÉNÉRATEUR')}</div>
          <h2>{t('Built against the usual scavenger hunt.', 'Conçu contre la chasse au fichier.')}</h2>
          <p>
            {t(
              'What looks like competition is often a shared archive. Here is what changes when the product is a generator.',
              'Ce qui ressemble à de la concurrence est souvent une archive partagée. Voici ce qui change quand le produit est un générateur.',
            )}
          </p>
        </div>
        <div className="edge-grid">
          {edges.map((item) => (
            <article key={item.title} className="edge-card">
              <Check size={18} />
              <h3>{item.title}</h3>
              <p>{item.text}</p>
            </article>
          ))}
        </div>
      </section>

      <div className="page-width" id="generator">
        <Generator lang={lang} />
      </div>

      <section className="format-band">
        <div className="page-width band-inner">
          <ShieldCheck />
          <span>{t('9+ configuration formats', '9+ formats de configuration')}</span>
          <span>{t('On-demand generation', 'Génération à la demande')}</span>
          <span>{t('Choose your network', 'Choisissez votre réseau')}</span>
        </div>
      </section>

      <section className="page-width guide-section">
        <div className="section-heading">
          <div className="eyebrow">{t('THE RIGHT FILE FOR YOUR APP', 'LE BON FICHIER POUR VOTRE APPLICATION')}</div>
          <h2>{t('Know your configuration', 'Comprendre votre configuration')}</h2>
          <p>
            {t(
              'Import steps, file extensions and connection troubleshooting for each supported app.',
              'Importation, extensions de fichiers et dépannage pour chaque application compatible.',
            )}
          </p>
        </div>
        <GuideLinks lang={lang} />
      </section>

      <section className="page-width faq-section">
        <h2>{t('Before you connect', 'Avant de vous connecter')}</h2>
        {[
          [
            t('What is Orange unlimited ~4 days?', 'Qu’est-ce que l’Orange illimité ~4 jours ?'),
            t(
              'Orange 2 is our on-demand server-pool path for Orange-oriented profiles (NetMod, Dark Tunnel, NPV Tunnel). Duration depends on plan and stock — including multi-day windows up to about four days.',
              'Orange 2 est notre parcours à la demande par pool de serveurs pour des profils orientés Orange (NetMod, Dark Tunnel, NPV Tunnel). La durée dépend de la formule et du stock — y compris des fenêtres multi-jours jusqu’à environ quatre jours.',
            ),
          ],
          [
            t('What is VPN Files Generator?', 'Qu’est-ce que VPN Files Generator ?'),
            t(
              'An on-demand generator for HA Tunnel, NetMod, DarkTunnel, SocksIP, ZIVPN, Orange 2, NPV Tunnel and HTTP Injector. Files are created when you click Generate — with stars, weekly wheel and diamonds.',
              'Un générateur à la demande pour HA Tunnel, NetMod, DarkTunnel, SocksIP, ZIVPN, Orange 2, NPV Tunnel et HTTP Injector. Les fichiers sont créés au clic — avec étoiles, roue hebdo et diamants.',
            ),
          ],
          [
            t('Does a VPN config include mobile data?', 'Un fichier VPN inclut-il des données mobiles ?'),
            t(
              'No. A configuration sets up a tunnel. Connectivity depends on your operator, data plan, server and current network conditions. Free or unlimited internet is not guaranteed.',
              'Non. Une configuration prépare un tunnel. La connexion dépend de votre opérateur, forfait, serveur et conditions réseau. Internet gratuit ou illimité n’est pas garanti.',
            ),
          ],
          [
            t('How is this different from Telegram file channels?', 'En quoi est-ce différent des canaux Telegram ?'),
            t(
              'Channels redistribute files that may already be old. Here the configuration is created when you generate — for the app, country and network you select, within your quota.',
              'Les canaux redistribuent des fichiers parfois déjà anciens. Ici la configuration est créée quand vous générez — pour l’app, le pays et le réseau choisis, dans votre quota.',
            ),
          ],
          [
            t('Can every network work the same way?', 'Tous les réseaux fonctionnent-ils pareil ?'),
            t(
              'No. Some free-tier options are capped (for example limited data). Prefer stated premium or higher-capacity options when you need more — and always check the note for your network.',
              'Non. Certaines options gratuites sont plafonnées (par exemple data limitée). Préférez le premium ou les options plus capacitives quand vous avez besoin de plus — et lisez toujours la note de votre réseau.',
            ),
          ],
        ].map(([q, a]) => (
          <details key={q}>
            <summary>{q}</summary>
            <p>{a}</p>
          </details>
        ))}
      </section>
    </Shell>
  );
}

export function Generator({ lang, initialType = 'hat' }: { lang: Lang; initialType?: string }) {
 const session = useSession(); const qc = useQueryClient(); const [type, setType] = useState(initialType); const [diamondProduct, setDiamondProduct] = useState(''); const [wheelMsg, setWheelMsg] = useState(''); const [wheelBusy, setWheelBusy] = useState(false); const [country, setCountry] = useState(''); const [network, setNetwork] = useState(''); const [busy, setBusy] = useState(false); const [error, setError] = useState(''); const [result, setResult] = useState<Generation | null>(null); const [cacheWarning, setCacheWarning] = useState(false);
 const countries = useQuery({ queryKey: ['private', session.user?.id, 'countries'], queryFn: () => session.call<Country[]>('/vpn/countries'), enabled: !!session.user, retry: 1 });
 const networks = useQuery({ queryKey: ['private', session.user?.id, 'networks', country], queryFn: () => session.call<Network[]>(`/vpn/networks?country=${encodeURIComponent(country)}`), enabled: !!session.user && !!country, retry: 1 });
 const quota = useQuery({ queryKey: ['private', session.user?.id, 'quota'], queryFn: () => session.call<Quota>('/user/quota'), enabled: !!session.user });
 useEffect(() => { setCountry(''); setNetwork(''); setResult(null); }, [session.user?.id]);
 useEffect(() => { setType(initialType); }, [initialType]);
 const format = formats.find(f => f.id === type) ?? formats[0];
 async function spinWheel(useExtra = false) {
  if (!session.user) return;
  setWheelBusy(true); setWheelMsg('');
  try {
    const res = await session.call<{ message: string; diamonds?: number; stars?: number }>('/user/diamonds/wheel', { method: 'POST', body: JSON.stringify({ use_extra: useExtra }) });
    setWheelMsg(res.message || 'OK');
    await qc.invalidateQueries({ queryKey: ['private', session.user.id, 'quota'] });
  } catch (e) { setWheelMsg(e instanceof Error ? e.message : 'Erreur roue'); }
  finally { setWheelBusy(false); }
}
 async function generate() { if (!session.user) return; setBusy(true); setError(''); setResult(null); try { const file = await session.call<Generation>('/vpn/generate', { method: 'POST', body: JSON.stringify({ vpn_type: type, country, network, diamond_product: diamondProduct || null }) }); setResult(file); setCacheWarning(!cacheFile(session.user.id, file)); await qc.invalidateQueries({ queryKey: ['private', session.user.id, 'quota'] }); await qc.invalidateQueries({ queryKey: ['private', session.user.id, 'history'] }); } catch (e) { setError(e instanceof Error ? e.message : 'Error'); } finally { setBusy(false); } }
 async function download() { if (!result || !session.user || !session.token) return; try { await downloadFile(result, session.user.id, session.token); } catch (e) { setError(e instanceof Error ? e.message : 'Error'); } }
 return <div className="generator"><div className="generator-top"><div><FileKey2 size={19}/><span>{copy(lang, 'NEW CONFIGURATION', 'NOUVELLE CONFIGURATION')}</span></div><span className="generator-counter">{quota.data ? `${quota.data.remaining} / ${quota.data.limit} ${copy(lang, 'remaining', 'restantes')}` : copy(lang, 'YOUR CONNECTION WORKSPACE', 'VOTRE ESPACE DE CONNEXION')}</span></div><div className="generator-grid"><div className="configuration"><label className="field-label">01 <span>{copy(lang, 'Choose a format', 'Choisissez un format')}</span></label><div className="format-picker" role="group" aria-label={copy(lang, 'VPN format', 'Format VPN')}>{formats.map(f => <Button variant="ghost" key={f.id} className={`format-choice ${type === f.id ? 'selected' : ''}`} onClick={() => { setType(f.id); setResult(null); }}><span className={`format-monogram format-${f.id}`}>{f.short}</span><span>{f.name}<small>{f.ext}</small></span>{type === f.id && <Check size={15}/>}</Button>)}</div><label className="field-label">◆ <span>{copy(lang, 'Diamond product (optional)', 'Produit diamant (optionnel)')}</span></label><select value={diamondProduct} onChange={e => { setDiamondProduct(e.target.value); setResult(null); }}><option value="">{copy(lang, 'None — standard quota', 'Aucun — quota standard')}</option><option value="hat_no_expiry">HA Tunnel longue durée (15 ◆)</option><option value="orange_7">Orange Illimité 7 j (5 ◆)</option><option value="orange_15">Orange Illimité 15 j (9 ◆)</option><option value="orange_30">Orange Illimité 30 j (15 ◆)</option></select><p className="notice">{copy(lang, 'Diamonds are mainly bought from the admin. The weekly wheel grants 1–5 diamonds with probability under 5% each.', 'Les diamants s’achètent surtout auprès de l’admin. La roue hebdo donne 1–5 diamants avec proba < 5 % chacun.')}{quota.data?.diamonds != null ? ` · ${quota.data.diamonds} ◆` : ''}</p>
<div className="wheel-box" style={{marginTop:'0.75rem',padding:'0.75rem',border:'1px solid var(--border, #333)',borderRadius:'0.5rem'}}>
  <strong>{copy(lang, 'Weekly wheel', 'Roue de la semaine')}</strong>
  <p className="notice">{copy(lang, '1 free spin per week. Extra spins cost stars (default 8 ★, admin-configurable). Diamonds remain rare (<5% each).', '1 tour gratuit / semaine. Tours bonus en étoiles (défaut 8 ★, réglable admin). Diamants rares (< 5 % chacun).')}</p>
  <div style={{display:'flex',flexWrap:'wrap',gap:'0.5rem',marginTop:'0.5rem'}}>
    <Button type="button" disabled={wheelBusy || !session.user} onClick={() => void spinWheel(false)}>{copy(lang, 'Free spin', 'Tour gratuit')}</Button>
    <Button type="button" variant="outline" disabled={wheelBusy || !session.user} onClick={() => void spinWheel(true)}>{copy(lang, 'Extra spin (stars)', 'Tour bonus (étoiles)')}</Button>
  </div>
  {wheelMsg ? <p className="notice" role="status">{wheelMsg}</p> : null}
</div>
<div className="location-fields"><label><span className="field-label">02 <span>{copy(lang, 'Country', 'Pays')}</span></span><div className="select-wrap"><Globe2 size={17}/><select aria-label={copy(lang, 'Country', 'Pays')} value={country} disabled={!session.user || countries.isPending} onChange={e => { setCountry(e.target.value); setNetwork(''); setResult(null); }}><option value="">{copy(lang, 'Select country', 'Choisir un pays')}</option>{countries.data?.map(c => <option key={c.name} value={c.name}>{c.name}</option>)}</select></div></label><label><span className="field-label">03 <span>{copy(lang, 'Network', 'Réseau')}</span></span><div className="select-wrap"><Radio size={17}/><select aria-label={copy(lang, 'Network', 'Réseau')} value={network} disabled={!country || networks.isPending} onChange={e => { setNetwork(e.target.value); setResult(null); }}><option value="">{copy(lang, 'Select network', 'Choisir un réseau')}</option>{networks.data?.map(n => <option key={n.name} value={n.name}>{n.name}</option>)}</select></div></label></div>{countries.isError || networks.isError ? <div role="alert" className="error-message">{copy(lang, 'Catalogue unavailable.', 'Catalogue indisponible.')} <Button variant="link" onClick={() => { void countries.refetch(); if (country) void networks.refetch(); }}><RefreshCw/>{copy(lang, 'Retry', 'Réessayer')}</Button></div> : null}{session.user ? <Button className="generate-button" size="lg" disabled={busy || !country || !network || (type !== 'orange' && quota.data?.remaining === 0) || (type === 'orange' && quota.data?.orange_remaining === 0)} onClick={generate}>{busy ? <RefreshCw className="animate-spin"/> : <FileKey2/>}{busy ? copy(lang, 'Generating…', 'Génération…') : copy(lang, 'Generate configuration', 'Générer la configuration')}<ArrowRight/></Button> : <Button asChild className="generate-button" size="lg"><Link to={lang === 'fr' ? '/fr/account' : '/account'}><LockKeyhole/>{copy(lang, 'Sign in to generate', 'Connectez-vous pour générer')}<ArrowRight/></Link></Button>}<p className="fine-print">{copy(lang, 'Availability and daily limits are determined by your account.', 'La disponibilité et les limites quotidiennes dépendent de votre compte.')}</p>{error && <p role="alert" className="error-message">{error}</p>}</div><aside className="file-preview"><div className="preview-top"><span>{copy(lang, 'CONFIGURATION PREVIEW', 'APERÇU DE LA CONFIGURATION')}</span><span className="status-tag">{result ? copy(lang, 'READY', 'PRÊT') : copy(lang, 'DRAFT', 'BROUILLON')}</span></div><div className="file-visual"><div className="circuit circuit-left"/><div className="document-icon"><FileKey2 size={44}/><strong>{format?.ext}</strong></div><div className="circuit circuit-right"/></div><h3>{format?.name}</h3><p>{copy(lang, 'Configuration file', 'Fichier de configuration')}</p><dl><div><dt>{copy(lang, 'Format', 'Format')}</dt><dd>{format?.ext}</dd></div><div><dt>{copy(lang, 'Country', 'Pays')}</dt><dd>{country || '—'}</dd></div><div><dt>{copy(lang, 'Network', 'Réseau')}</dt><dd>{network || '—'}</dd></div><div><dt>{copy(lang, 'Protocol', 'Protocole')}</dt><dd>{format?.transport}</dd></div></dl>{result ? <div className="download-result"><span className="result-name">{result.filename}</span><Button className="w-full" onClick={download}><Download/>{copy(lang, 'Download file', 'Télécharger le fichier')}</Button><small>{copy(lang, 'Expires', 'Expiration')} : {new Date(result.expires_at).toLocaleDateString(lang)}</small>{cacheWarning && <p role="alert">{copy(lang, 'Local cache unavailable. Download this file now.', 'Cache local indisponible. Téléchargez ce fichier maintenant.')}</p>}
<a className="intro-link" href={telegramShareUrl()} target="_blank" rel="noreferrer">{copy(lang, 'Share the bot (1 click)', 'Partager le bot (1 clic)')}</a>
</div> : <div className="preview-note"><ShieldCheck size={17}/>{copy(lang, 'Built for your selected app', 'Adapté à votre application')}</div>}</aside></div></div>;
}
