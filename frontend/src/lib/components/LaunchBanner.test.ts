import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import LaunchBanner from './LaunchBanner.svelte';

describe('LaunchBanner', () => {
	it('shows free launch access when payments are disabled', () => {
		render(LaunchBanner, { paymentsEnabled: false, freePeriodEndsAt: null });
		expect(screen.getByRole('status')).toHaveTextContent(/Free launch access/);
	});

	it('shows a countdown in the final 14 days', () => {
		const now = new Date('2026-03-01T00:00:00Z');
		const end = '2026-03-08T00:00:00Z';
		render(LaunchBanner, { paymentsEnabled: true, freePeriodEndsAt: end, now });
		expect(screen.getByRole('status')).toHaveTextContent(/ends in 7 days/);
	});

	it('hides once paid mode is active and launch period has ended', () => {
		const now = new Date('2026-04-01T00:00:00Z');
		const end = '2026-03-08T00:00:00Z';
		render(LaunchBanner, { paymentsEnabled: true, freePeriodEndsAt: end, now });
		expect(screen.queryByRole('status')).toBeNull();
	});
});
