import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

const DESTINATIONS = [
	{ label: 'Overview', path: '/', heading: /Good (morning|afternoon|evening)|Welcome/ },
	{ label: 'Chapters', path: '/chapters', heading: 'Chapters' },
	{ label: 'Dr. AI', path: '/coach', heading: 'Dr. AI' },
	{ label: 'Defense Prep', path: '/defense-prep', heading: 'Defense Prep' },
	{ label: 'Account', path: '/account', heading: 'Account' }
];

async function seedSignedInSession(page: import('@playwright/test').Page) {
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
		if (url.endsWith('/projects/current')) {
			return route.fulfill({ json: null });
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
					phone: null,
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
					coach_messages_used_today: 0,
					coach_messages_limit_day: 30,
					exports_used: 0,
					exports_limit: 5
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
}

test('primary navigation reaches all five destinations', async ({ page }) => {
	await seedSignedInSession(page);
	await page.goto('/');
	const nav = page.getByRole('navigation', { name: 'Main' });
	await expect(nav).toHaveCount(1); // only the tab bar OR the sidebar is exposed, never both

	for (const d of DESTINATIONS) {
		await nav.getByRole('link', { name: d.label }).click();
		await expect(page).toHaveURL(d.path);
		await expect(page.getByRole('heading', { level: 1, name: d.heading })).toBeVisible();
		await expect(nav.getByRole('link', { name: d.label })).toHaveAttribute('aria-current', 'page');
	}
});

test('uses a bottom tab bar on mobile and a sidebar on desktop', async ({ page, isMobile }) => {
	await seedSignedInSession(page);
	await page.goto('/');
	const box = await page.getByRole('navigation', { name: 'Main' }).boundingBox();
	const viewport = page.viewportSize()!;
	expect(box).not.toBeNull();
	if (isMobile) {
		expect(box!.y + box!.height).toBeGreaterThan(viewport.height - 100); // docked at the bottom
		expect(box!.width).toBeGreaterThan(viewport.width - 2);
	} else {
		expect(box!.x).toBeLessThan(50); // on the left
		expect(box!.height).toBeGreaterThan(200);
	}
});

test('deep links work (SPA fallback)', async ({ page }) => {
	await page.goto('/defense-prep');
	await expect(page.getByRole('heading', { level: 1, name: 'Defense Prep' })).toBeVisible();
});

for (const d of DESTINATIONS) {
	test(`no automatically detectable a11y violations on ${d.label}`, async ({ page }) => {
		await page.goto(d.path);
		await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
		const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
		expect(results.violations).toEqual([]);
	});
}
