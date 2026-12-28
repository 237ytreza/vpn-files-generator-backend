import { createFileRoute } from '@tanstack/react-router';
import { PremiumPage } from '@/features/vpn/pages';
import { copy, seo } from '@/features/vpn/data';
export const Route = createFileRoute('/premium')({ head: () => seo('en', '/premium', copy('en', 'Premium VPN configuration membership', 'Abonnement Premium aux configurations VPN'), copy('en', 'Discover Premium membership for more configuration generations. Confirm account quotas and subscription terms.', 'Découvrez le Premium pour générer plus de configurations. Consultez les quotas et conditions de votre abonnement.'), false), component: () => <PremiumPage lang="en"/> });
