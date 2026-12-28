import { createFileRoute } from '@tanstack/react-router';
import { HistoryPage } from '@/features/vpn/pages';
import { copy, seo } from '@/features/vpn/data';
export const Route = createFileRoute('/history')({ head: () => seo('en', '/history', copy('en', 'Your downloaded VPN files', 'Vos fichiers VPN téléchargés'), copy('en', 'Access your generation history and download saved VPN configuration files.', 'Consultez votre historique et téléchargez les configurations VPN conservées.'), true), component: () => <HistoryPage lang="en"/> });
