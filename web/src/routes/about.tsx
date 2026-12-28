import { createFileRoute } from '@tanstack/react-router';
import { About, aboutHead } from '@/features/vpn/about';
export const Route = createFileRoute('/about')({ head: () => aboutHead('en'), component: () => <About lang="en"/> });