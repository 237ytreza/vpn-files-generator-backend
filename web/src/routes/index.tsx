import { createFileRoute } from '@tanstack/react-router';
import { Home } from '@/features/vpn/generator';
import { copy, seo } from '@/features/vpn/data';

export const Route = createFileRoute('/')({
  head: () => {
    const title = copy(
      'en',
      'Orange unlimited 4 days, HA Tunnel & NetMod — on-demand VPN files',
      'Orange illimité 4 jours, HA Tunnel & NetMod — fichiers VPN à la demande',
    );
    const description = copy(
      'en',
      'Generate Orange unlimited (up to 4 days), HA Tunnel Plus, NetMod, DarkTunnel, NPV Tunnel and HTTP Injector configs on demand. Stars, wheel, diamonds and referral — not recycled Telegram uploads.',
      'Générez Orange illimité (jusqu’à 4 jours), HA Tunnel Plus, NetMod, DarkTunnel, NPV Tunnel et HTTP Injector à la demande. Étoiles, roue, diamants et parrainage — pas des uploads Telegram recyclés.',
    );
    const base = seo('en', '', title, description);
    const faq = {
      '@context': 'https://schema.org',
      '@type': 'FAQPage',
      mainEntity: [
        {
          '@type': 'Question',
          name: 'What is Orange unlimited 4 days on VPN Files Generator?',
          acceptedAnswer: {
            '@type': 'Answer',
            text: 'Orange 2 delivers on-demand Orange-oriented profiles for NetMod, Dark Tunnel or NPV Tunnel, with server pools and plan-based duration (multi-day windows up to about 4 days depending on stock and plan). Files are generated when you request them, not redistributed from old channel posts.',
          },
        },
        {
          '@type': 'Question',
          name: 'Which VPN apps does VPN Files Generator support?',
          acceptedAnswer: {
            '@type': 'Answer',
            text: 'HA Tunnel Plus (.hat), NetMod Syna (.nm), DarkTunnel (.dark), SocksIP (.sip), ZIVPN, classic Orange, Orange 2 server pool, NPV Tunnel (.npvt) and HTTP Injector (.ehi).',
          },
        },
        {
          '@type': 'Question',
          name: 'How is this different from Telegram VPN file channels?',
          acceptedAnswer: {
            '@type': 'Answer',
            text: 'Channels often share the same uploaded file for hours. VPN Files Generator creates a configuration when you click Generate, with country and network selection, history, stars, weekly wheel, diamonds for custom durations, and referral rewards.',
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
  component: () => <Home lang="en" />,
});
