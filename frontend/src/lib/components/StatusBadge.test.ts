import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import StatusBadge from './StatusBadge.svelte';

describe('StatusBadge', () => {
	it('renders plain-language labels for chapter statuses', () => {
		const { rerender } = render(StatusBadge, { status: 'not_started' });
		expect(screen.getByText('Not started')).toBeInTheDocument();

		rerender({ status: 'uploaded' });
		expect(screen.getByText('Uploaded')).toBeInTheDocument();

		rerender({ status: 'needs_fixes' });
		expect(screen.getByText('Needs fixes')).toBeInTheDocument();

		rerender({ status: 'ready' });
		expect(screen.getByText('Ready')).toBeInTheDocument();
	});
});
