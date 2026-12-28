import { createFileRoute } from '@tanstack/react-router';
import { Home } from '@/features/vpn/generator';
import { copy, seo } from '@/features/vpn/data';

export const Route = createFileRoute('/fr')({
  head: () => {
    const title = copy(
      'fr',
      'Orange unlimited 4 days, HA Tunnel & NetMod — on-demand VPN files',
      'Orange illimité 4 jours, HA Tunnel & NetMod — fichiers VPN à la demande',
    );
    const description = copy(
      'fr',
      'Generate Orange unlimited (up to 4 days), HA Tunnel Plus, NetMod, DarkTunnel, NPV Tunnel and HTTP Injector configs on demand. Stars, wheel, diamonds and referral — not recycled Telegram uploads.',
      'Générez Orange illimité (jusqu’à 4 jours), HA Tunnel Plus, NetMod, DarkTunnel, NPV Tunnel et HTTP Injector à la demande. Étoiles, roue, diamants et parrainage — pas des uploads Telegram recyclés.',
    );
    const base = seo('fr', '', title, description);
    const faq = {
      '@context': 'https://schema.org',
      '@type': 'FAQPage',
      mainEntity: [
        {
          '@type': 'Question',
          name: 'Qu’est-ce que l’Orange illimité 4 jours sur VPN Files Generator ?',
          acceptedAnswer: {
            '@type': 'Answer',
            text: 'Orange 2 fournit des profils orientés Orange à la demande pour NetMod, Dark Tunnel ou NPV Tunnel, avec un pool de serveurs et une durée selon la formule (fenêtres multi-jours jusqu’à environ 4 jours selon le stock et le plan). Les fichiers sont créés à la demande, pas redistribués depuis d’anciens posts de canaux.',
          },
        },
        {
          '@type': 'Question',
          name: 'Quelles applications VPN sont prises en charge ?',
          acceptedAnswer: {
            '@type': 'Answer',
            text: 'HA Tunnel Plus (.hat), NetMod Syna (.nm), DarkTunnel (.dark), SocksIP (.sip), ZIVPN, Orange classique, Orange 2 (pool), NPV Tunnel (.npvt) et HTTP Injector (.ehi).',
          },
        },
        {
          '@type': 'Question',
          name: 'En quoi est-ce différent des canaux Telegram de fichiers VPN ?',
          acceptedAnswer: {
            '@type': 'Answer',
            text: 'Les canaux partagent souvent le même fichier pendant des heures. VPN Files Generator crée la configuration au clic, avec pays et réseau, historique, étoiles, roue hebdomadaire, diamants pour durées sur mesure et parrainage.',
          },
        },
      ],
    };
    return {
      ...base,
      scripts: [
        ...(base.scripts || []),
        { type: 'application/ld+json', children: JSON.stringify(faq).replace(/</g, '\\u003c') },
      ],
    };
  },
  component: () => <Home lang="fr" />,
});
