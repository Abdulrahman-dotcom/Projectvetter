import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { api } from '$lib/api/client';
import BackendWakeBanner from './BackendWakeBanner.svelte';

describe('BackendWakeBanner', () => {
	afterEach(() => {
		vi.restoreAllMocks();
	});

	it('stays hidden when health check succeeds quickly', async () => {
		vi.spyOn(api, 'checkHealth').mockResolvedValue({
			status: 'ok',
			environment: 'test',
			version: '0.1.0'
		});
		render(BackendWakeBanner, { props: { slowThresholdMs: 500 } });
		await waitFor(() => expect(api.checkHealth).toHaveBeenCalledTimes(1));
		expect(screen.queryByRole('status')).toBeNull();
		expect(screen.queryByRole('alert')).toBeNull();
	});

	it('shows friendly waking/retry alert when backend is unreachable and recovers on retry', async () => {
		const check = vi
			.spyOn(api, 'checkHealth')
			.mockRejectedValueOnce(new Error('unreachable'))
			.mockResolvedValueOnce({ status: 'ok', environment: 'test', version: '0.1.0' });
		const onrecovered = vi.fn();

		render(BackendWakeBanner, { props: { slowThresholdMs: 50, onrecovered } });

		const alert = await screen.findByRole('alert');
		expect(alert.textContent).toContain('waking up');

		const retryBtn = screen.getByRole('button', { name: /retry/i });
		await fireEvent.click(retryBtn);

		await waitFor(() => expect(check).toHaveBeenCalledTimes(2));
		await waitFor(() => expect(screen.queryByRole('alert')).toBeNull());
		expect(onrecovered).toHaveBeenCalledTimes(1);
	});
});
