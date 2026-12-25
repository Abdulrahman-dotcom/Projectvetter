import { describe, expect, it } from 'vitest';
import { NAV_ITEMS, isActive } from './nav';

describe('nav', () => {
	it('has the five identical destinations in order', () => {
		expect(NAV_ITEMS.map((i) => i.label)).toEqual([
			'Overview',
			'Chapters',
			'Dr. AI',
			'Defense Prep',
			'Account'
		]);
	});

	it('marks Overview active only on the root path', () => {
		expect(isActive('/', '/')).toBe(true);
		expect(isActive('/', '/chapters')).toBe(false);
	});

	it('marks a section active on sub-paths and aliases but not on look-alike paths', () => {
		expect(isActive('/chapters', '/chapters')).toBe(true);
		expect(isActive('/chapters', '/chapters/2/upload')).toBe(true);
		expect(isActive('/chapters', '/chapters-old')).toBe(false);
		expect(isActive('/defense-prep', '/submit', ['/submit'])).toBe(true);
		expect(isActive('/account', '/profile', ['/profile'])).toBe(true);
	});
});
