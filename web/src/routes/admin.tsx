import { createFileRoute } from '@tanstack/react-router';
import { Admin } from '@/features/vpn/admin';
import { copy, seo } from '@/features/vpn/data';
export const Route = createFileRoute('/admin')({ head: () => seo('en', '/admin', copy('en', 'VPN service administration', 'Administration du service VPN'), copy('en', 'Manage VPN service settings and account memberships.', 'Gérez les réglages du service VPN et les abonnements.'), true), component: () => <Admin lang="en"/> });
