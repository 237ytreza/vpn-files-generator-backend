import { createFileRoute } from '@tanstack/react-router';
import { Admin } from '@/features/vpn/admin';
import { copy, seo } from '@/features/vpn/data';
export const Route = createFileRoute('/fr_/admin')({ head: () => seo('fr', '/admin', copy('fr', 'VPN service administration', 'Administration du service VPN'), copy('fr', 'Manage VPN service settings and account memberships.', 'Gérez les réglages du service VPN et les abonnements.'), true), component: () => <Admin lang="fr"/> });
