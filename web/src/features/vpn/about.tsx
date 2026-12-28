import { Link } from '@tanstack/react-router';
import { ArrowRight, ArrowUpRight, Check, Clock3, Download, FileCheck2, FolderClock, Globe2, Layers3, MessageCircle, MousePointer2, ShieldCheck, Sparkles, Zap } from 'lucide-react';
import { Button } from '@/components/ui/button';
import freshConfig from '@/assets/fresh-config.webp.asset.json';
import { copy, seo, type Lang } from './data';
import { GuideLinks, Shell } from './shell';

export function aboutHead(lang: Lang) {
  const title = copy(lang, 'About — on-demand VPN files, not recycled uploads', 'À propos — des fichiers VPN à la demande, pas des uploads recyclés');
  const description = copy(
    lang,
    'VPN Files Generator creates Orange unlimited (~4 days via Orange 2), HA Tunnel, NetMod, DarkTunnel, NPV Tunnel and HTTP Injector configs when you click Generate — unlike Telegram channels that redistribute aging uploads.',
    'VPN Files Generator crée Orange illimité (~4 jours via Orange 2), HA Tunnel, NetMod, DarkTunnel, NPV Tunnel et HTTP Injector au moment où vous cliquez sur Générer — contrairement aux canaux Telegram qui redistribuent des fichiers déjà anciens.',
  );
  const head = seo(lang, '/about', title, description);
  const faqEntities = [
    {
      q: copy(lang, 'What is Orange unlimited 4 days?', 'Qu’est-ce que l’Orange illimité 4 jours ?'),
      a: copy(
        lang,
        'Orange 2 is our server-pool path for Orange-oriented profiles (NetMod, Dark Tunnel, NPV Tunnel). Duration depends on plan and stock — including multi-day windows up to about four days. Files are created when you request them.',
        'Orange 2 est notre parcours par pool de serveurs pour des profils orientés Orange (NetMod, Dark Tunnel, NPV Tunnel). La durée dépend de la formule et du stock — y compris des fenêtres multi-jours jusqu’à environ quatre jours. Les fichiers sont créés à la demande.',
      ),
    },
    {
      q: copy(lang, 'What is VPN Files Generator?', 'Qu’est-ce que VPN Files Generator ?'),
      a: copy(
        lang,
        'VPN Files Generator is an on-demand configuration generator. It creates a file when you click Generate for apps such as HA Tunnel Plus, NetMod Syna, DarkTunnel, SocksIP or ZIVPN, for a chosen country and mobile network — not a shared archive of older uploads.',
        'VPN Files Generator est un générateur de configurations à la demande. Il crée un fichier au clic pour des applications comme HA Tunnel Plus, NetMod Syna, DarkTunnel, SocksIP ou ZIVPN, pour un pays et un réseau mobile choisis — pas une archive de fichiers déjà postés.',
      ),
    },
    {
      q: copy(lang, 'How is it different from Telegram config channels?', 'En quoi diffère-t-il des canaux Telegram de configs ?'),
      a: copy(
        lang,
        'Channels redistribute files that may already be hours old. VPN Files Generator writes the configuration at request time. Fresh does not mean permanent: each file still has its own expiry.',
        'Les canaux redistribuent des fichiers parfois déjà anciens. VPN Files Generator écrit la configuration au moment de la demande. Frais ne signifie pas permanent : chaque fichier a sa propre expiration.',
      ),
    },
    {
      q: copy(lang, 'Which VPN file formats are supported?', 'Quels formats de fichiers VPN sont pris en charge ?'),
      a: copy(
        lang,
        'Supported formats include HA Tunnel Plus (.hat), NetMod Syna (.nm), DarkTunnel (.dark), SocksIP (.sip), ZIVPN (.ziv) and Orange-oriented profiles. Import guides sit next to generation.',
        'Formats pris en charge : HA Tunnel Plus (.hat), NetMod Syna (.nm), DarkTunnel (.dark), SocksIP (.sip), ZIVPN (.ziv) et profils orientés Orange. Les guides d’importation sont à côté de la génération.',
      ),
    },
    {
      q: copy(lang, 'Does a generated file guarantee free or unlimited mobile data?', 'Un fichier généré garantit-il des données mobiles gratuites ou illimitées ?'),
      a: copy(
        lang,
        'No. A configuration only sets up a tunnel. Speed, data caps and success depend on the operator, plan, servers and app. The product states limits where they apply and does not promise free internet.',
        'Non. Une configuration prépare seulement un tunnel. Débit, plafonds et succès dépendent de l’opérateur, du forfait, des serveurs et de l’application. Le produit annonce les limites quand elles existent et ne promet pas Internet gratuit.',
      ),
    },
  ];
  return {
    ...head,
    scripts: [
      {
        type: 'application/ld+json',
        children: JSON.stringify({
          '@context': 'https://schema.org',
          '@type': 'AboutPage',
          name: title,
          description,
          inLanguage: lang,
          mainEntity: {
            '@type': 'SoftwareApplication',
            name: 'VPN Files Generator',
            applicationCategory: 'UtilitiesApplication',
            operatingSystem: 'Web',
            featureList: [
              'On-demand VPN configuration generation',
              'Orange unlimited up to ~4 days (Orange 2 pool)',
              'HA Tunnel Plus, NetMod, DarkTunnel, SocksIP, ZIVPN, NPV Tunnel, HTTP Injector',
              'Stars, weekly wheel, diamonds, referral',
              'Country and mobile network selection',
              'Personal generation history',
            ],
          },
        }).replace(/</g, '\\u003c'),
      },
      {
        type: 'application/ld+json',
        children: JSON.stringify({
          '@context': 'https://schema.org',
          '@type': 'FAQPage',
          mainEntity: faqEntities.map((item) => ({
            '@type': 'Question',
            name: item.q,
            acceptedAnswer: { '@type': 'Answer', text: item.a },
          })),
        }).replace(/</g, '\\u003c'),
      },
    ],
  };
}

export function About({ lang }: { lang: Lang }) {
  const t = (en: string, fr: string) => copy(lang, en, fr);

  const advantages = [
    {
      icon: Zap,
      title: t('Made at your click.', 'Créé à votre clic.'),
      text: t(
        'Your file is generated when you request it. It has not been sitting for hours in a Telegram channel or a community dump.',
        'Votre fichier est généré quand vous le demandez. Il n’attend pas depuis des heures dans un canal Telegram ou un dépôt communautaire.',
      ),
    },
    {
      icon: Globe2,
      title: t('Your network. Your path.', 'Votre réseau. Votre parcours.'),
      text: t(
        'Choose VPN app, country and mobile network step by step. Start from a matched configuration — not a random shared file.',
        'Choisissez l’application VPN, le pays et le réseau mobile étape par étape. Partez d’une configuration adaptée — pas d’un fichier partagé au hasard.',
      ),
    },
    {
      icon: Layers3,
      title: t('One product. Several formats.', 'Un produit. Plusieurs formats.'),
      text: t(
        'HA Tunnel Plus (.hat), NetMod Syna (.nm), DarkTunnel (.dark), SocksIP (.sip), ZIVPN and Orange-oriented configs — with import guides in the same place.',
        'HA Tunnel Plus (.hat), NetMod Syna (.nm), DarkTunnel (.dark), SocksIP (.sip), ZIVPN et configs orientées Orange — avec les guides d’importation au même endroit.',
      ),
    },
    {
      icon: FolderClock,
      title: t('A history, not a lost message.', 'Un historique, pas un message perdu.'),
      text: t(
        'Your generation history keeps files and expiry dates together. No need to scroll chats to find last week’s config.',
        'Votre historique rassemble fichiers et dates d’expiration. Plus besoin de remonter des conversations pour retrouver la config de la semaine dernière.',
      ),
    },
    {
      icon: MessageCircle,
      title: t('Built for Francophone operators too.', 'Pensé aussi pour les opérateurs francophones.'),
      text: t(
        'Many hubs focus on English-speaking Africa. We serve bilingual EN/FR journeys and networks such as MTN and Orange with clear limits — no vague “unlimited” claims.',
        'Beaucoup de hubs ciblent l’Afrique anglophone. Nous proposons un parcours bilingue EN/FR et des réseaux comme MTN et Orange avec des limites claires — sans promesse « illimité » floue.',
      ),
    },
    {
      icon: ShieldCheck,
      title: t('Clarity before you connect.', 'La clarté avant de vous connecter.'),
      text: t(
        'See your allowance, follow the right import guide and check validity. Fresh means generated now — not permanent or guaranteed free data.',
        'Consultez votre quota, suivez le bon guide d’importation et vérifiez la validité. Frais signifie généré maintenant — pas permanent ni données gratuites garanties.',
      ),
    },
  ];

  const comparisons = [
    [
      t('What it really is', 'Ce que c’est vraiment'),
      t('Shared file libraries & Telegram channels', 'Bibliothèques de fichiers & canaux Telegram'),
      t('VPN Files Generator', 'VPN Files Generator'),
    ],
    [
      t('When the file is created', 'Moment de création'),
      t('Before publication — often hours or days earlier', 'Avant publication — souvent des heures ou jours plus tôt'),
      t('When you click Generate', 'Quand vous cliquez sur Générer'),
    ],
    [
      t('Freshness at download', 'Fraîcheur au téléchargement'),
      t('May already be half-expired or dead', 'Peut déjà être à moitié expiré ou mort'),
      t('Created for that request', 'Créé pour cette demande'),
    ],
    [
      t('How you get the next file', 'Obtenir le prochain fichier'),
      t('Wait for the next post or uploader', 'Attendre le prochain post ou uploader'),
      t('Generate again within your quota', 'Générer à nouveau dans votre quota'),
    ],
    [
      t('Choosing a config', 'Choix de la configuration'),
      t('Browse whatever was posted', 'Parcourir ce qui a été posté'),
      t('Select app, country and network', 'Choisir app, pays et réseau'),
    ],
    [
      t('Finding previous files', 'Retrouver d’anciens fichiers'),
      t('Search chats and download folders', 'Chercher dans les chats et téléchargements'),
      t('Personal history in the product', 'Historique personnel dans le produit'),
    ],
    [
      t('Status & honesty', 'Statut & honnêteté'),
      t('Often “not confirmed” or silent expiry', 'Souvent « non confirmé » ou expiration silencieuse'),
      t('Clear limits (e.g. data caps) and no fake guarantees', 'Limites claires (ex. plafonds data) sans fausses garanties'),
    ],
  ];

  const alternatives = [
    {
      title: t('Telegram & WhatsApp channels', 'Canaux Telegram & WhatsApp'),
      text: t(
        'Fast distribution, weak product: files expire, links disappear, and you depend on whoever posts next.',
        'Distribution rapide, produit faible : fichiers qui expirent, liens qui disparaissent, dépendance au prochain post.',
      ),
    },
    {
      title: t('Community file libraries', 'Bibliothèques de fichiers communautaires'),
      text: t(
        'Useful catalogues by country and app — but still redistributed uploads. Status is often unconfirmed.',
        'Catalogues utiles par pays et app — mais toujours des uploads redistribués. Le statut est souvent non confirmé.',
      ),
    },
    {
      title: t('Static download blogs', 'Blogs de téléchargement statiques'),
      text: t(
        'SEO pages and password-locked zips. Little automation, little personalisation, frequent dead files.',
        'Pages SEO et zips protégés par mot de passe. Peu d’automatisation, peu de personnalisation, fichiers souvent morts.',
      ),
    },
    {
      title: t('SSH / free-account portals', 'Portails SSH / comptes gratuits'),
      text: t(
        'They create a server account — not a carrier-oriented .hat / .nm / .dark file for your mobile network.',
        'Ils créent un compte serveur — pas un fichier .hat / .nm / .dark orienté opérateur pour votre réseau mobile.',
      ),
    },
  ];

  const questions = [
    [
      t('What makes an on-demand VPN file different?', 'Qu’est-ce qui change avec un fichier VPN à la demande ?'),
      t(
        'A shared file is created before publication, so part of its validity may already be gone when you find it. We create the configuration when you request generation. The file still has its own expiry — check it before importing.',
        'Un fichier partagé est créé avant sa publication : une partie de sa validité peut déjà être écoulée quand vous le trouvez. Nous créons la configuration lors de votre demande. Le fichier a toujours sa propre expiration — vérifiez-la avant l’importation.',
      ),
    ],
    [
      t('Are you competing with Telegram groups?', 'Concurrencez-vous les groupes Telegram ?'),
      t(
        'Channels remain useful for news and community. Our product replaces the scavenger hunt for a working upload with a generator: app → country → network → file.',
        'Les canaux restent utiles pour l’actu et la communauté. Notre produit remplace la chasse au fichier encore valide par un générateur : app → pays → réseau → fichier.',
      ),
    ],
    [
      t('Does fresh mean it never expires?', 'Un fichier frais n’expire-t-il jamais ?'),
      t(
        'No. Fresh means generated on demand, not permanent. Validity depends on service settings and your account. Downloading a saved copy does not renew expiry.',
        'Non. Frais signifie généré à la demande, pas permanent. La validité dépend des réglages du service et de votre compte. Télécharger une copie conservée ne renouvelle pas l’expiration.',
      ),
    ],
    [
      t('Does a fresh configuration guarantee a connection?', 'Une configuration fraîche garantit-elle la connexion ?'),
      t(
        'No configuration can guarantee speed, free mobile data or compatibility with every network. Your operator, app version, servers and settings still matter. Use the service only on networks you are authorized to access.',
        'Aucune configuration ne garantit vitesse, données gratuites ou compatibilité totale. L’opérateur, la version de l’app, les serveurs et les paramètres restent déterminants. Utilisez le service uniquement sur les réseaux autorisés.',
      ),
    ],
  ];

  return (
    <Shell lang={lang}>
      <div className="about-page">
        <section className="about-hero">
          <img
            className="about-hero-image"
            src={freshConfig.url}
            width="1200"
            height="675"
            alt={t(
              'Smartphone and configuration documents illustrating on-demand VPN file creation',
              'Téléphone et documents illustrant la création de fichiers VPN à la demande',
            )}
            fetchPriority="high"
          />
          <div className="page-width about-hero-inner">
            <div className="about-kicker">
              <Sparkles size={15} />
              {t('GENERATOR — NOT A FILE DUMP', 'GÉNÉRATEUR — PAS UN DÉPÔT DE FICHIERS')}
            </div>
            <h1>
              VPN Files Generator
              <span>
                {t('Fresh files.', 'Fichiers frais.')}
                <br />
                {t('Your timing.', 'Votre instant.')}
              </span>
            </h1>
            <p>
              {t(
                'Most alternatives redistribute configs someone uploaded earlier. We generate yours when you click — for your app, country and network.',
                'La plupart des alternatives redistribuent des configs déjà uploadées. Nous générons la vôtre au clic — pour votre app, votre pays et votre réseau.',
              )}
            </p>
            <div className="about-actions">
              <Button asChild size="lg">
                <Link to={lang === 'fr' ? '/fr' : '/'}>
                  {t('Generate my file', 'Générer mon fichier')}
                  <ArrowRight />
                </Link>
              </Button>
              <a className="about-text-link" href="#the-difference">
                {t('See the difference', 'Voir la différence')}
                <ArrowUpRight size={16} />
              </a>
            </div>
            <div className="about-hero-note">
              <Check size={15} />
              {t(
                'On-demand generation · Multi-format · EN / FR · Clear limits',
                'Génération à la demande · Multi-formats · EN / FR · Limites claires',
              )}
            </div>
          </div>
        </section>

        <div className="about-proof-band">
          <div className="page-width about-proof-inner">
            <div>
              <MousePointer2 />
              <span>
                <strong>{t('At your click', 'À votre clic')}</strong>
                {t('Not at an earlier upload', 'Pas lors d’une publication antérieure')}
              </span>
            </div>
            <div>
              <Clock3 />
              <span>
                <strong>24/7</strong>
                {t('Automated requests, within your quota', 'Demandes automatisées, dans votre quota')}
              </span>
            </div>
            <div>
              <FileCheck2 />
              <span>
                <strong>{t('Your configuration', 'Votre configuration')}</strong>
                {t('App · country · network', 'App · pays · réseau')}
              </span>
            </div>
          </div>
        </div>

        <section className="page-width about-section about-manifesto">
          <div>
            <div className="about-kicker">{t('WHY WE EXIST', 'NOTRE RAISON D’ÊTRE')}</div>
            <h2>
              {t(
                'Libraries store files. We create them.',
                'Les bibliothèques stockent des fichiers. Nous les créons.',
              )}
            </h2>
            <p className="about-section-lead">
              {t(
                'Telegram channels, community hubs and download blogs solve discovery — not freshness. When a post is already old, you inherit yesterday’s expiry. VPN Files Generator is built so the configuration starts with your request.',
                'Canaux Telegram, hubs communautaires et blogs de téléchargement résolvent la découverte — pas la fraîcheur. Quand un post est déjà vieux, vous héritez de l’expiration d’hier. VPN Files Generator est conçu pour que la configuration commence avec votre demande.',
              )}
            </p>
          </div>
        </section>

        <section className="page-width about-section" id="the-difference">
          <div className="about-kicker">{t('VS PSEUDO-COMPETITION', 'FACE À LA PSEUDO-CONCURRENCE')}</div>
          <h2>
            {t(
              'Same need. Different product.',
              'Même besoin. Produit différent.',
            )}
          </h2>
          <p className="about-section-lead">
            {t(
              'What looks like competition is often a shared archive. Here is how an on-demand generator differs.',
              'Ce qui ressemble à de la concurrence est souvent une archive partagée. Voici ce qui change avec un générateur à la demande.',
            )}
          </p>
          <div className="about-compare-wrap">
            <table className="about-compare">
              <thead>
                <tr>
                  {comparisons[0].map((cell) => (
                    <th key={cell}>{cell}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {comparisons.slice(1).map((row) => (
                  <tr key={row[0]}>
                    {row.map((cell, i) => (
                      <td key={`${row[0]}-${i}`}>{cell}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="page-width about-section">
          <div className="about-kicker">{t('WHAT EXISTS OUT THERE', 'CE QUI EXISTE DEHORS')}</div>
          <h2>{t('Useful tools — different jobs.', 'Des outils utiles — d’autres métiers.')}</h2>
          <div className="about-grid">
            {alternatives.map((item) => (
              <article key={item.title} className="about-card">
                <h3>{item.title}</h3>
                <p>{item.text}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="page-width about-section">
          <div className="about-kicker">{t('OUR EDGE', 'NOTRE AVANTAGE')}</div>
          <h2>{t('Six reasons to generate here.', 'Six raisons de générer ici.')}</h2>
          <div className="about-grid about-advantages">
            {advantages.map((item) => (
              <article key={item.title} className="about-card">
                <item.icon size={20} />
                <h3>{item.title}</h3>
                <p>{item.text}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="page-width about-section">
          <div className="about-kicker">{t('HOW IT WORKS', 'COMMENT ÇA MARCHE')}</div>
          <h2>{t('Three clear steps.', 'Trois étapes claires.')}</h2>
          <ol className="about-steps">
            {[
              [
                t('Choose your path', 'Choisissez votre parcours'),
                t('Select the VPN app, country and mobile network available in the catalogue.', 'Sélectionnez l’app VPN, le pays et le réseau mobile disponibles dans le catalogue.'),
              ],
              [
                t('Generate', 'Générez'),
                t('Request a fresh configuration. The service creates it on demand.', 'Demandez une configuration fraîche. Le service la crée à la demande.'),
              ],
              [
                t('Download & import', 'Téléchargez et importez'),
                t('Save the file, check its expiry and follow the guide for your application.', 'Enregistrez le fichier, vérifiez son expiration et suivez le guide de votre application.'),
              ],
            ].map(([title, text], i) => (
              <li key={title}>
                <span>{i + 1}</span>
                <h3>{title}</h3>
                <p>{text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section className="page-width about-section about-guides">
          <div className="about-kicker">{t('THE RIGHT FILE. THE RIGHT GUIDE.', 'LE BON FICHIER. LE BON GUIDE.')}</div>
          <h2>{t('Make your next import simpler.', 'Simplifiez votre prochaine importation.')}</h2>
          <p className="about-section-lead">
            {t(
              'Explore formats, follow the import steps and find practical troubleshooting advice.',
              'Explorez les formats, suivez les étapes d’importation et retrouvez des conseils de dépannage concrets.',
            )}
          </p>
          <GuideLinks lang={lang} />
        </section>

        <section className="about-premium-band">
          <div className="page-width about-premium-inner">
            <div>
              <div className="about-kicker">{t('READY FOR MORE?', 'ENVIE D’ALLER PLUS LOIN ?')}</div>
              <h2>{t('More configurations. Same freedom to choose.', 'Plus de configurations. Toujours le choix.')}</h2>
              <p>
                {t(
                  'Generate regularly? Explore Premium for an extended allowance — including higher-capacity options when free tiers are limited. Always within stated terms.',
                  'Vous générez régulièrement ? Découvrez le Premium pour un quota étendu — y compris des options plus capacitives quand le gratuit est limité. Toujours dans les conditions annoncées.',
                )}
              </p>
            </div>
            <Button asChild size="lg">
              <Link to={lang === 'fr' ? '/fr/premium' : '/premium'}>
                {t('Explore Premium', 'Découvrir le Premium')}
                <ArrowUpRight />
              </Link>
            </Button>
          </div>
        </section>

        <section className="page-width about-section about-faq">
          <div className="about-kicker">{t('CLEAR ANSWERS', 'DES RÉPONSES CLAIRES')}</div>
          <h2>{t('Fresh files. No false promises.', 'Des fichiers frais. Sans fausses promesses.')}</h2>
          {questions.map(([question, answer]) => (
            <details key={question}>
              <summary>
                {question}
                <span>+</span>
              </summary>
              <p>{answer}</p>
            </details>
          ))}
          <div className="about-closing">
            <h3>{t('Your next file should begin with you.', 'Votre prochain fichier commence avec vous.')}</h3>
            <Button asChild size="lg">
              <Link to={lang === 'fr' ? '/fr' : '/'}>
                {t('Create my configuration', 'Créer ma configuration')}
                <ArrowRight />
              </Link>
            </Button>
          </div>
        </section>
      </div>
    </Shell>
  );
}
