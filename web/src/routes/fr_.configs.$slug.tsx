import { createFileRoute, notFound } from '@tanstack/react-router';
import { Guide } from '@/features/vpn/pages';
import { formats, copy, seo } from '@/features/vpn/data';
export const Route = createFileRoute('/fr_/configs/$slug')({
 loader: ({params}) => { const format = formats.find(f => f.slug === params.slug); if (!format) throw notFound(); return format; },
 head: ({ loaderData }) => seo(
   'fr',
   `/configs/${loaderData?.slug ?? ''}`,
   copy(
     'fr',
     `${loaderData?.name ?? 'VPN'} ${loaderData?.ext ?? ''} — generate on demand | VPN Files Generator`,
     `${loaderData?.name ?? 'VPN'} ${loaderData?.ext ?? ''} — génération à la demande | VPN Files Generator`,
   ),
   copy(
     'fr',
     `Generate a fresh ${loaderData?.name ?? 'VPN'} (${loaderData?.ext ?? ''}) configuration with VPN Files Generator when you click — not a recycled channel upload. Country, network, import guide.`,
     `Générez une configuration ${loaderData?.name ?? 'VPN'} (${loaderData?.ext ?? ''}) fraîche avec VPN Files Generator au clic — pas un upload de canal recyclé. Pays, réseau, guide d’importation.`,
   ),
 ),
 component: GuideRoute,
});
function GuideRoute() { const { slug } = Route.useParams(); return <Guide lang="fr" slug={slug}/>; }
