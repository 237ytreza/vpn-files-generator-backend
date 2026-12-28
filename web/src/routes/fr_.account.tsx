import { createFileRoute } from '@tanstack/react-router';
import { Account } from '@/features/vpn/account';
import { copy, seo } from '@/features/vpn/data';
export const Route = createFileRoute('/fr_/account')({ head: () => seo('fr', '/account', copy('fr', 'Your VPN account', 'Votre compte VPN'), copy('fr', 'Sign in or register to generate VPN configurations and manage your allowance.', 'Connectez-vous ou inscrivez-vous pour générer vos configurations VPN et gérer votre quota.'), true), component: () => <Account lang="fr"/> });
