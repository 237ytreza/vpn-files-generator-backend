import { createFileRoute } from '@tanstack/react-router';
import { HistoryPage } from '@/features/vpn/pages';
import { copy, seo } from '@/features/vpn/data';
export const Route = createFileRoute('/fr_/history')({ head: () => seo('fr', '/history', copy('fr', 'Your downloaded VPN files', 'Vos fichiers VPN téléchargés'), copy('fr', 'Access your generation history and download saved VPN configuration files.', 'Consultez votre historique et téléchargez les configurations VPN conservées.'), true), component: () => <HistoryPage lang="fr"/> });
