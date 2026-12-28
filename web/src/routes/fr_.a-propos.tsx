import { createFileRoute } from '@tanstack/react-router';
import { About, aboutHead } from '@/features/vpn/about';
export const Route = createFileRoute('/fr_/a-propos')({ head: () => aboutHead('fr'), component: () => <About lang="fr"/> });