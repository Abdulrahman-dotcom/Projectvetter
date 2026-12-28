import { describe, expect, it } from 'vitest';
import { parseSentryDsn, scrubPayload, scrubString } from './monitoring';

describe('monitoring PII scrubbing', () => {
	it('redacts emails and truncates long strings', () => {
		expect(scrubString('Login failed for student@unilag.edu.ng')).toBe(
			'Login failed for [redacted-email]'
		);
		expect(scrubString('a'.repeat(400)).endsWith('…[truncated]')).toBe(true);
	});

	it('redacts sensitive keys including document text and passwords', () => {
		const cleaned = scrubPayload({
			password: 'secret',
			chapter_text: 'Chapter 1 full text',
			email: 'ada@example.com',
			route: '/chapters/1/results'
		}) as Record<string, unknown>;

		expect(cleaned.password).toBe('[redacted]');
		expect(cleaned.chapter_text).toBe('[redacted]');
		expect(cleaned.email).toBe('[redacted]');
		expect(cleaned.route).toBe('/chapters/1/results');
	});

	it('parses valid Sentry DSNs and rejects invalid ones', () => {
		expect(parseSentryDsn('https://pub123@o1.ingest.sentry.io/42')).toEqual({
			envelopeUrl: 'https://o1.ingest.sentry.io/api/42/envelope/',
			publicKey: 'pub123'
		});
		expect(parseSentryDsn('')).toBeNull();
		expect(parseSentryDsn('invalid')).toBeNull();
	});
});
