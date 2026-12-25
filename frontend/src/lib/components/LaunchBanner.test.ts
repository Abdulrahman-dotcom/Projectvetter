import { fireEvent, render, screen } from '@testing-library/svelte';
import { beforeEach, describe, expect, it } from 'vitest';
import LaunchBanner from './LaunchBanner.svelte';

describe('LaunchBanner', () => {
	beforeEach(() => {
		window.sessionStorage.clear();
	});

	it('shows free launch access and can be dismissed', async () => {
		render(LaunchBanner, { paymentsEnabled: false, freePeriodEndsAt: null });
		expect(screen.getByRole('status')).toHaveTextContent(/Free launch access/);
		await fireEvent.click(screen.getByRole('button', { name: 'Dismiss launch banner' }));
		expect(screen.queryByRole('status')).toBeNull();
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
