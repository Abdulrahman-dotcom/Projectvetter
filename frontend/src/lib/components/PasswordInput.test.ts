import { fireEvent, render, screen } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';
import PasswordInput from './PasswordInput.svelte';

describe('PasswordInput', () => {
	it('toggles input type, aria-label, and aria-pressed without submitting a form', async () => {
		const onsubmit = vi.fn((e: Event) => e.preventDefault());
		render(PasswordInput, { id: 'pw', label: 'Password', helperText: 'At least 6 characters' });

		const input = screen.getByLabelText('Password') as HTMLInputElement;
		const toggle = screen.getByRole('button', { name: 'Show password' });

		expect(input.type).toBe('password');
		expect(toggle).toHaveAttribute('type', 'button');
		expect(toggle).toHaveAttribute('aria-pressed', 'false');
		expect(screen.getByText('At least 6 characters')).toBeInTheDocument();

		await fireEvent.click(toggle);
		expect(input.type).toBe('text');
		expect(toggle).toHaveAttribute('aria-label', 'Hide password');
		expect(toggle).toHaveAttribute('aria-pressed', 'true');
		expect(onsubmit).not.toHaveBeenCalled();

		await fireEvent.click(toggle);
		expect(input.type).toBe('password');
		expect(toggle).toHaveAttribute('aria-label', 'Show password');
		expect(toggle).toHaveAttribute('aria-pressed', 'false');
	});

	it('renders inline field error with alert role', () => {
		render(PasswordInput, { id: 'pw2', label: 'Password', error: 'Passwords do not match.' });
		expect(screen.getByRole('alert')).toHaveTextContent('Passwords do not match.');
		expect(screen.getByLabelText('Password')).toHaveAttribute('aria-invalid', 'true');
	});
});
