import { describe, expect, it } from 'vitest';
import { NAV_ITEMS, isActive } from './nav';

describe('nav', () => {
	it('has exactly the five required destinations in order', () => {
		expect(NAV_ITEMS.map((i) => i.label)).toEqual(['Home', 'Chapters', 'Dr. AI', 'Submit', 'Profile']);
	});

	it('marks Home active only on the root path', () => {
		expect(isActive('/', '/')).toBe(true);
		expect(isActive('/', '/chapters')).toBe(false);
	});

	it('marks a section active on sub-paths but not on look-alike paths', () => {
		expect(isActive('/chapters', '/chapters')).toBe(true);
		expect(isActive('/chapters', '/chapters/2/upload')).toBe(true);
		expect(isActive('/chapters', '/chapters-old')).toBe(false);
	});
});
