const EMAIL_RE = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
const SENSITIVE_KEY_RE = /(password|passwd|secret|token|email|auth|cookie|phone|text|content|document|body|file)/i;

export function scrubString(input: string, maxLen = 300): string {
	const cleaned = input.replace(EMAIL_RE, '[redacted-email]');
	return cleaned.length > maxLen ? `${cleaned.slice(0, maxLen)}…[truncated]` : cleaned;
}

export function scrubPayload(value: unknown): unknown {
	if (typeof value === 'string') return scrubString(value);
	if (Array.isArray(value)) return value.slice(0, 30).map((item) => scrubPayload(item));
	if (value && typeof value === 'object') {
		const out: Record<string, unknown> = {};
		for (const [key, val] of Object.entries(value as Record<string, unknown>)) {
			if (SENSITIVE_KEY_RE.test(key)) {
				out[key] = '[redacted]';
			} else {
				out[key] = scrubPayload(val);
			}
		}
		return out;
	}
	return value;
}

export function parseSentryDsn(dsn: string): { envelopeUrl: string; publicKey: string } | null {
	const raw = dsn.trim();
	if (!raw) return null;
	try {
		const url = new URL(raw);
		const projectId = url.pathname.replace(/^\/+|\/+$/g, '').split('/').pop() ?? '';
		if (!url.username || !/^\d+$/.test(projectId)) return null;
		const port = url.port ? `:${url.port}` : '';
		return {
			envelopeUrl: `${url.protocol}//${url.hostname}${port}/api/${projectId}/envelope/`,
			publicKey: url.username
		};
	} catch {
		return null;
	}
}

export function captureError(error: unknown, context: Record<string, unknown> = {}): void {
	if (typeof window === 'undefined') return;
	const dsn = ((import.meta.env as Record<string, string | undefined>).PUBLIC_SENTRY_DSN ?? '').trim();
	const parsed = parseSentryDsn(dsn);
	if (!parsed) return;

	const err = error instanceof Error ? error : new Error(String(error ?? 'Unknown error'));
	const eventId =
		typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
			? crypto.randomUUID().replace(/-/g, '')
			: `${Date.now().toString(16)}${Math.random().toString(16).slice(2, 18)}`;

	const event = {
		event_id: eventId,
		timestamp: new Date().toISOString(),
		level: 'error',
		platform: 'javascript',
		message: scrubString(err.message || err.name),
		exception: {
			values: [
				{
					type: scrubString(err.name || 'Error', 80),
					value: scrubString(err.message || 'Unhandled error')
				}
			]
		},
		tags: {
			route: scrubString(window.location.pathname, 120)
		},
		extra: scrubPayload(context)
	};

	const envelope = [
		JSON.stringify({ event_id: eventId, dsn }),
		JSON.stringify({ type: 'event' }),
		JSON.stringify(event)
	].join('\n');

	void fetch(`${parsed.envelopeUrl}?sentry_version=7&sentry_key=${encodeURIComponent(parsed.publicKey)}`, {
		method: 'POST',
		body: envelope,
		keepalive: true,
		mode: 'cors'
	}).catch(() => {
		// Never throw from telemetry reporting.
	});
}
