import { describe, expect, it } from 'vitest';
import {
	assertProductionAuthConfigured,
	isDemoAuthAllowed
} from '$lib/stores/auth.svelte';

describe('production auth guard', () => {
	it('disallows demo auth in production builds on non-localhost hosts', () => {
		expect(isDemoAuthAllowed(true, 'projectvetter.vercel.app')).toBe(false);
		expect(isDemoAuthAllowed(true, 'projectvetter-preview.vercel.app')).toBe(false);
		expect(() =>
			assertProductionAuthConfigured({
				supabaseConfigured: false,
				isProd: true,
				hostname: 'projectvetter.vercel.app'
			})
		).toThrow(/PUBLIC_SUPABASE_URL/);
	});

	it('allows Supabase-configured production builds and local dev/preview hosts', () => {
		expect(() =>
			assertProductionAuthConfigured({
				supabaseConfigured: true,
				isProd: true,
				hostname: 'projectvetter.vercel.app'
			})
		).not.toThrow();
		expect(isDemoAuthAllowed(false, 'projectvetter.vercel.app')).toBe(true);
		expect(isDemoAuthAllowed(true, 'localhost')).toBe(true);
	});
});
