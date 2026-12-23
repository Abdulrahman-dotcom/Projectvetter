import { render, screen } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';
import AsyncState from './AsyncState.svelte';

describe('AsyncState', () => {
	afterEach(() => vi.useRealTimers());

	it('shows an accessible loading status', () => {
		render(AsyncState, { status: 'loading' });
		expect(screen.getByRole('status')).toHaveAttribute('aria-busy', 'true');
	});

	it('shows a slow-network hint after the threshold', async () => {
		vi.useFakeTimers();
		render(AsyncState, { status: 'loading', slowAfterMs: 1000 });
		expect(screen.queryByText(/taking longer than usual/)).toBeNull();
		await vi.advanceTimersByTimeAsync(1100);
		expect(screen.getByText(/taking longer than usual/)).toBeInTheDocument();
	});

	it('shows the empty state title and message', () => {
		render(AsyncState, { status: 'empty', emptyTitle: 'No chapters', emptyMessage: 'Upload one' });
		expect(screen.getByRole('heading', { name: 'No chapters' })).toBeInTheDocument();
		expect(screen.getByText('Upload one')).toBeInTheDocument();
	});

	it('shows an error with a working retry button', async () => {
		const onretry = vi.fn();
		render(AsyncState, { status: 'error', onretry });
		expect(screen.getByRole('alert')).toHaveTextContent(/Your work is safe/);
		screen.getByRole('button', { name: 'Try again' }).click();
		expect(onretry).toHaveBeenCalledOnce();
	});
});
