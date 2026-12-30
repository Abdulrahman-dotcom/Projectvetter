import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api } from '$lib/api/client';
import { auth } from '$lib/stores/auth.svelte';

describe('api client auth headers', () => {
	const originalFetch = globalThis.fetch;
	const originalCreateObjectURL = URL.createObjectURL;
	const originalRevokeObjectURL = URL.revokeObjectURL;

	beforeEach(() => {
		auth.session = {
			accessToken: 'test-jwt-token-123',
			userId: 'user-1',
			email: 'ada@unilag.edu.ng',
			username: 'ada_unilag'
		};
		URL.createObjectURL = vi.fn(() => 'blob:mock-url');
		URL.revokeObjectURL = vi.fn();
	});

	afterEach(() => {
		auth.session = null;
		globalThis.fetch = originalFetch;
		URL.createObjectURL = originalCreateObjectURL;
		URL.revokeObjectURL = originalRevokeObjectURL;
		vi.restoreAllMocks();
	});

	it('sends Authorization Bearer token on JSON requests, exports, and compiled downloads', async () => {
		const seenHeaders: Array<{ url: string; auth: string | null }> = [];
		globalThis.fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
			const headers = new Headers(init?.headers);
			seenHeaders.push({ url: String(input), auth: headers.get('Authorization') });
			const url = String(input);
			if (url.includes('/compile/') || url.includes('/export/')) {
				return new Response(new Blob(['ok']), {
					status: 200,
					headers: { 'Content-Disposition': 'attachment; filename="out.docx"' }
				});
			}
			return new Response(JSON.stringify(null), {
				status: 200,
				headers: { 'Content-Type': 'application/json' }
			});
		}) as typeof fetch;

		await api.getCurrentProject();
		await api.downloadExport('/projects/proj-1/export/slides.pptx', 'slides.pptx');
		await api.downloadCompiledProject('proj-1', 'docx', 'academic_1_5', 'project.docx');

		expect(seenHeaders).toHaveLength(3);
		for (const entry of seenHeaders) {
			expect(entry.auth, `missing Authorization header on ${entry.url}`).toBe(
				'Bearer test-jwt-token-123'
			);
		}
	});
});
