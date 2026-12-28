import { createFileRoute } from '@tanstack/react-router';
import { Privacy } from '@/features/vpn/pages';
import { copy, seo } from '@/features/vpn/data';
export const Route = createFileRoute('/fr_/privacy')({ head: () => seo('fr', '/privacy', copy('fr', 'Privacy and terms', 'Confidentialité et conditions'), copy('fr', 'Read how account data and local VPN configuration files are handled.', 'Découvrez comment sont traités vos données de compte et vos fichiers VPN locaux.'), false), component: () => <Privacy lang="fr"/> });
