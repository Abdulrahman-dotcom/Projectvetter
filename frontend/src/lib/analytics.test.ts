import { describe, expect, it, vi } from 'vitest';
import { sanitizeProps, trackEvent } from './analytics';

describe('privacy-friendly analytics', () => {
	it('only keeps safe allowlisted properties', () => {
		const dirty = {
			chapter_number: 2,
			file_type: 'pdf',
			export_format: 'pdf',
			email: 'ada@unilag.edu.ng',
			chapter_text: 'secret draft'
		} as unknown as Parameters<typeof sanitizeProps>[0];

		expect(sanitizeProps(dirty)).toEqual({
			chapter_number: 2,
			file_type: 'pdf',
			export_format: 'pdf'
		});
	});

	it('forwards funnel events to plausible when present without throwing', () => {
		const spy = vi.fn();
		(window as unknown as { plausible?: typeof spy }).plausible = spy;
		trackEvent('chapter_uploaded', { chapter_number: 1, file_type: 'docx' });
		expect(spy).toHaveBeenCalledWith('chapter_uploaded', {
			props: { chapter_number: 1, file_type: 'docx' }
		});
		delete (window as unknown as { plausible?: typeof spy }).plausible;
	});
});
