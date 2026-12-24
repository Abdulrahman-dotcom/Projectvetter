import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import SeverityBadge from './SeverityBadge.svelte';

describe('SeverityBadge', () => {
	it('renders Critical, Major, and Minor labels', () => {
		const { rerender } = render(SeverityBadge, { severity: 'critical' });
		expect(screen.getByText('Critical')).toBeInTheDocument();

		rerender({ severity: 'major' });
		expect(screen.getByText('Major')).toBeInTheDocument();

		rerender({ severity: 'minor' });
		expect(screen.getByText('Minor')).toBeInTheDocument();
	});
});
