import { expect, test, type Page } from '@playwright/test';

const BREAKPOINTS = [320, 360, 390, 412, 768, 1024, 1440, 1920];
const PUBLIC_ROUTES = ['/', '/login', '/forgot-password', '/privacy', '/terms', '/not-a-real-route'];
const AUTH_ROUTES = ['/', '/chapters', '/coach', '/defense-prep', '/compile', '/account', '/setup'];

async function assertNoOverflow(page: Page, label: string) {
	const result = await page.evaluate(() => {
		const vw = window.innerWidth;
		const docOverflow = document.documentElement.scrollWidth - vw;
		const offenders: Array<{ tag: string; cls: string; right: number; vw: number }> = [];
		const elements = document.querySelectorAll('body *');
		for (const el of elements) {
			const htmlEl = el as HTMLElement;
			const style = window.getComputedStyle(htmlEl);
			if (
				style.display === 'none' ||
				style.visibility === 'hidden' ||
				style.opacity === '0' ||
				style.position === 'fixed'
			) {
				continue;
			}
			// Skip visually-hidden skip links / sr-only elements
			if (htmlEl.classList.contains('visually-hidden') || htmlEl.classList.contains('skip-link')) {
				continue;
			}
			const rect = htmlEl.getBoundingClientRect();
			if (rect.width === 0 || rect.height === 0) continue;
			if (rect.right > vw + 1) {
				offenders.push({
					tag: htmlEl.tagName.toLowerCase(),
					cls: typeof htmlEl.className === 'string' ? htmlEl.className.slice(0, 60) : '',
					right: Math.round(rect.right),
					vw
				});
				if (offenders.length >= 5) break;
			}
		}
		return { docOverflow, offenders };
	});

	expect(result.docOverflow, `document scrollWidth overflow on ${label}`).toBeLessThanOrEqual(1);
	expect(
		result.offenders,
		`elements extending beyond viewport on ${label}: ${JSON.stringify(result.offenders)}`
	).toEqual([]);
}

test('no horizontal overflow or off-viewport elements on public & 404 screens across all 8 widths', async ({
	page
}) => {
	test.setTimeout(90_000);
	for (const width of BREAKPOINTS) {
		await page.setViewportSize({ width, height: 840 });
		for (const path of PUBLIC_ROUTES) {
			await page.goto(path);
			await page.getByRole('heading', { level: 1 }).waitFor();
			await assertNoOverflow(page, `${path} (public) @ ${width}px`);
		}
	}
});

test('no horizontal overflow or off-viewport elements on signed-in screens across all 8 widths', async ({
	page
}) => {
	test.setTimeout(90_000);

	const mockChapters = [
		{ id: 'ch-1', project_id: 'proj-1', number: 1, title: 'Introduction', chapter_type: 'intro', status: 'ready', marked_ready_manually: false, current_version_id: 'v1', updated_at: null },
		{ id: 'ch-2', project_id: 'proj-1', number: 2, title: 'Literature Review', chapter_type: 'lit_review', status: 'ready', marked_ready_manually: false, current_version_id: 'v2', updated_at: null },
		{ id: 'ch-3', project_id: 'proj-1', number: 3, title: 'Methodology', chapter_type: 'method', status: 'ready', marked_ready_manually: false, current_version_id: 'v3', updated_at: null },
		{ id: 'ch-4', project_id: 'proj-1', number: 4, title: 'Results and Discussion', chapter_type: 'results', status: 'ready', marked_ready_manually: false, current_version_id: 'v4', updated_at: null },
		{ id: 'ch-5', project_id: 'proj-1', number: 5, title: 'Summary, Conclusion and Recommendations', chapter_type: 'conclusion', status: 'ready', marked_ready_manually: false, current_version_id: 'v5', updated_at: null }
	];
	const mockProject = {
		id: 'proj-1',
		user_id: 'local-backfilled-ada',
		topic: 'Mobile Banking and Financial Inclusion in Rural South-West Nigeria',
		school: 'University of Lagos',
		department: 'Computer Science',
		supervisor_name: 'Dr. A. Bello',
		status: 'active',
		chapters: mockChapters,
		created_at: null,
		updated_at: null
	};

	await page.route('**/api/v1/**', async (route) => {
		const url = route.request().url();
		if (url.endsWith('/health')) {
			return route.fulfill({ json: { status: 'ok', environment: 'test', version: '0.1.0' } });
		}
		if (url.endsWith('/config/public')) {
			return route.fulfill({
				json: {
					ready_score_threshold: 75,
					payments_enabled: false,
					formatting_enabled: false,
					free_period_ends_at: null,
					max_upload_mb: 10,
					default_chapter_titles: []
				}
			});
		}
		if (url.endsWith('/me')) {
			return route.fulfill({
				json: {
					user_id: 'local-backfilled-ada',
					email: 'ada@unilag.edu.ng',
					username: 'ada_unilag',
					full_name: 'Ada Okafor',
					school: 'University of Lagos',
					department: 'Computer Science',
					phone: '08012345678',
					phone_verified_at: null,
					is_founding_student: true,
					referral_code: 'ADA2026',
					created_at: null
				}
			});
		}
		if (url.endsWith('/me/entitlements')) {
			return route.fulfill({
				json: {
					in_launch_mode: true,
					payments_enabled: false,
					free_period_ends_at: null,
					active_plan_code: 'free',
					active_plan_name: 'Free launch access',
					is_founding_student: true,
					founding_discount_available: false,
					founding_discount_pct: 0,
					referral_code: 'ADA2026',
					vet_runs_limit_per_chapter_day: 5,
					coach_messages_used_today: 2,
					coach_messages_limit_day: 30,
					exports_used: 0,
					exports_limit: 5
				}
			});
		}
		if (url.endsWith('/projects/current')) {
			return route.fulfill({ json: mockProject });
		}
		if (url.includes('/readiness')) {
			return route.fulfill({
				json: {
					project_id: 'proj-1',
					project_topic: mockProject.topic,
					unlocked: true,
					defense_ready: true,
					open_issues_count: 0,
					ready_count: 5,
					total_chapters: 5,
					ready_score_threshold: 75,
					formatting_enabled: false,
					payments_enabled: false,
					next_unfinished_chapter: null,
					chapters: mockChapters.map((c) => ({
						id: c.id,
						number: c.number,
						title: c.title,
						status: 'ready',
						latest_score: 88,
						open_issues_count: 0,
						top_open_note: null,
						marked_ready_manually: false,
						below_recommended_threshold: false
					})),
					exports: []
				}
			});
		}
		if (url.includes('/compile/preview')) {
			return route.fulfill({
				json: {
					project_id: 'proj-1',
					has_all_five_chapters: true,
					missing_chapters: [],
					can_compile_docx: true,
					docx_disabled_reason: '',
					can_compile_pdf: false,
					pdf_disabled_reason: 'PDF export is coming soon. Download the Word version for now.',
					pdf_engine: 'pypdf_reportlab',
					is_draft: false,
					open_notes_count: 0,
					estimated_pages: 64,
					sections: [{ key: 'title_page', label: 'Title Page', included: true, optional: false, missing_hint: '' }],
					warnings: ['PDF export is coming soon. Download the Word version for now.'],
					templates: [{ id: 'academic_1_5', label: 'Standard 1.5 spacing', description: 'Times New Roman 12pt', line_spacing: 1.5, note: '' }],
					project: mockProject
				}
			});
		}
		if (url.includes('/panel-questions')) {
			return route.fulfill({
				json: {
					project_id: 'proj-1',
					chapters_fingerprint: 'abc123',
					status: 'ready',
					cached: true,
					model: 'fake-dr-ai-v1',
					disclaimer: 'Practice questions, not a prediction of what your panel will ask.',
					daily_limit: 5,
					generations_used_today: 1,
					questions: [
						{
							chapter_number: 1,
							chapter_title: 'Introduction',
							theme: 'Problem Statement',
							question: 'How does your study define financial inclusion in rural South-West Nigeria?',
							answer_hint: 'Cite your Chapter 1 operational definition and CBN baseline.'
						}
					],
					created_at: null
				}
			});
		}
		if (url.includes('/coach/threads/')) {
			return route.fulfill({
				json: {
					chapter_id: 'ch-1',
					chapter_number: 1,
					chapter_title: 'Introduction',
					latest_score: 88,
					open_issues_count: 0,
					suggested_prompts: ['How can I defend my methodology?'],
					messages: []
				}
			});
		}
		return route.fulfill({ status: 404, json: { detail: 'Not found' } });
	});

	await page.addInitScript(() => {
		window.sessionStorage.setItem(
			'pv_demo_session',
			JSON.stringify({
				accessToken: 'demo-token',
				userId: 'local-backfilled-ada',
				email: 'ada@unilag.edu.ng',
				username: 'ada_unilag'
			})
		);
	});

	for (const width of BREAKPOINTS) {
		await page.setViewportSize({ width, height: 840 });
		for (const path of AUTH_ROUTES) {
			await page.goto(path);
			await page.getByRole('heading', { level: 1 }).waitFor();
			await assertNoOverflow(page, `${path} (auth) @ ${width}px`);
		}
	}
});

test('forced dark mode preserves light color-scheme', async ({ page }) => {
	await page.emulateMedia({ colorScheme: 'dark' });
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto('/');
	await page.getByRole('heading', { level: 1 }).waitFor();

	const scheme = await page.evaluate(() => ({
		meta: document.querySelector('meta[name="color-scheme"]')?.getAttribute('content'),
		computed: window.getComputedStyle(document.documentElement).colorScheme
	}));
	expect(scheme.meta).toBe('light');
	expect(scheme.computed).toContain('light');
});

test('sign-in screen hides nav + Sign in pill, centers card, and setup progress bar matches card width', async ({
	page
}) => {
	await page.setViewportSize({ width: 1280, height: 800 });
	await page.goto('/login');

	// Main nav (sidebar / bottom tab bar) and top-right Sign in link are hidden on /login.
	await expect(page.getByRole('navigation', { name: 'Main' })).toHaveCount(0);
	await expect(page.getByRole('link', { name: 'Sign in', exact: true })).toHaveCount(0);

	// Auth card is centered horizontally within the viewport.
	const cardBox = await page.locator('.auth-card').boundingBox();
	expect(cardBox).not.toBeNull();
	const cardCenter = cardBox!.x + cardBox!.width / 2;
	expect(Math.abs(cardCenter - 640)).toBeLessThanOrEqual(4);

	// Username placeholder does not mention admin, and password show/hide toggle works without submitting.
	await expect(page.getByLabel('Username')).toHaveAttribute(
		'placeholder',
		'e.g. ada_unilag or you@email.com'
	);
	const pwInput = page.getByLabel('Password', { exact: true });
	await expect(pwInput).toHaveAttribute('type', 'password');
	await page.getByRole('button', { name: 'Show password' }).click();
	await expect(pwInput).toHaveAttribute('type', 'text');
	await page.getByRole('button', { name: 'Hide password' }).click();
	await expect(pwInput).toHaveAttribute('type', 'password');

	// Forgot password link opens reset-by-email screen with hidden nav.
	await page.getByRole('link', { name: 'Forgot password?' }).click();
	await expect(page).toHaveURL('/forgot-password');
	await expect(page.getByRole('navigation', { name: 'Main' })).toHaveCount(0);
	await page.getByLabel('Email address').fill('ada@unilag.edu.ng');
	await page.getByRole('button', { name: 'Send reset link' }).click();
	await expect(page.getByRole('status')).toContainText('sent a password reset link');

	// Return to /login and verify Create account inline validation.
	await page.goto('/login');
	await page.getByRole('tab', { name: 'Create account' }).click();
	await expect(page.getByText('At least 6 characters')).toBeVisible();
	await page.getByLabel('Username').fill('ada_new_user');
	await page.getByLabel('Password', { exact: true }).fill('Password123!');
	await page.getByLabel('Confirm password').fill('different123');
	await page.locator('form').getByRole('button', { name: 'Create account' }).click();
	await expect(page.locator('#confirm-password-error')).toHaveText('Passwords do not match.');

	// Sign in as seeded demo user and verify /setup progress bar is the exact same width as the form card.
	await page.getByRole('tab', { name: 'Sign in' }).click();
	await page.getByLabel('Username').fill('ada_unilag');
	await page.getByLabel('Password', { exact: true }).fill('Password123!');
	await page.locator('form').getByRole('button', { name: 'Sign in' }).click();
	await expect(page).toHaveURL('/');

	await page.goto('/setup');
	const barBox = await page.getByRole('progressbar', { name: 'Progress' }).boundingBox();
	const setupBox = await page.locator('.setup-card').boundingBox();
	expect(barBox).not.toBeNull();
	expect(setupBox).not.toBeNull();
	expect(Math.abs(barBox!.width - setupBox!.width)).toBeLessThanOrEqual(2);
	expect(Math.abs(barBox!.x - setupBox!.x)).toBeLessThanOrEqual(2);

	// WizardActions buttons on desktop: equal ~224px width and centered inside the card.
	const backBtn = await page.getByRole('link', { name: 'Back', exact: true }).boundingBox();
	const nextBtn = await page.getByRole('button', { name: 'Continue to chapters' }).boundingBox();
	expect(backBtn).not.toBeNull();
	expect(nextBtn).not.toBeNull();
	expect(Math.abs(backBtn!.width - 224)).toBeLessThanOrEqual(2);
	expect(Math.abs(nextBtn!.width - 224)).toBeLessThanOrEqual(2);
});
