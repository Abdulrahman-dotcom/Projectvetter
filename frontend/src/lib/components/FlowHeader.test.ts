import { render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';
import FlowHeader from './FlowHeader.svelte';

describe('FlowHeader', () => {
	it('renders a labelled back link and step indicator', () => {
		render(FlowHeader, { title: 'Upload chapter', step: 2, totalSteps: 3, backHref: '/chapters' });
		expect(screen.getByRole('link', { name: 'Go back' })).toHaveAttribute('href', '/chapters');
		expect(screen.getByText('Step 2 of 3')).toBeInTheDocument();
		expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '2');
	});

	it('hides the step indicator for single-step screens', () => {
		render(FlowHeader, { title: 'Details', backHref: '/' });
		expect(screen.queryByRole('progressbar')).toBeNull();
	});
});
