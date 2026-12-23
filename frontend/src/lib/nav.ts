export type NavIcon = 'home' | 'chapters' | 'coach' | 'submit' | 'profile';

export interface NavItem {
	label: string;
	href: string;
	icon: NavIcon;
}

/** The five primary destinations. Used by both the mobile tab bar and the desktop sidebar. */
export const NAV_ITEMS: readonly NavItem[] = [
	{ label: 'Home', href: '/', icon: 'home' },
	{ label: 'Chapters', href: '/chapters', icon: 'chapters' },
	{ label: 'Dr. AI', href: '/coach', icon: 'coach' },
	{ label: 'Submit', href: '/submit', icon: 'submit' },
	{ label: 'Profile', href: '/profile', icon: 'profile' }
];

/** Home is active only on "/"; other items are active on their own path and any sub-path. */
export function isActive(href: string, pathname: string): boolean {
	if (href === '/') return pathname === '/';
	return pathname === href || pathname.startsWith(href + '/');
}
