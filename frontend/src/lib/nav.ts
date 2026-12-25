export type NavIcon = 'home' | 'chapters' | 'coach' | 'submit' | 'profile';

export interface NavItem {
	label: string;
	href: string;
	aliases?: readonly string[];
	icon: NavIcon;
}

/** The five primary destinations — identical on both mobile bottom tab bar and desktop sidebar. */
export const NAV_ITEMS: readonly NavItem[] = [
	{ label: 'Overview', href: '/', icon: 'home' },
	{ label: 'Chapters', href: '/chapters', icon: 'chapters' },
	{ label: 'Dr. AI', href: '/coach', icon: 'coach' },
	{ label: 'Defense Prep', href: '/defense-prep', aliases: ['/submit'], icon: 'submit' },
	{ label: 'Account', href: '/account', aliases: ['/profile'], icon: 'profile' }
];

/** Overview is active only on "/"; other items are active on their own path, aliases, and sub-paths. */
export function isActive(href: string, pathname: string, aliases: readonly string[] = []): boolean {
	if (href === '/') return pathname === '/';
	const candidates = [href, ...aliases];
	return candidates.some((base) => pathname === base || pathname.startsWith(base + '/'));
}
