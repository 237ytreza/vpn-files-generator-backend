import { createFileRoute } from '@tanstack/react-router';
import { PremiumPage } from '@/features/vpn/pages';
import { copy, seo } from '@/features/vpn/data';
export const Route = createFileRoute('/fr_/premium')({ head: () => seo('fr', '/premium', copy('fr', 'Premium VPN configuration membership', 'Abonnement Premium aux configurations VPN'), copy('fr', 'Discover Premium membership for more configuration generations. Confirm account quotas and subscription terms.', 'Découvrez le Premium pour générer plus de configurations. Consultez les quotas et conditions de votre abonnement.'), false), component: () => <PremiumPage lang="fr"/> });
