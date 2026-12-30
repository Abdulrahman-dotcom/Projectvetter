import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('Phase 5: Submit tab shows locked checklist + shortcut, then unlocks when all 5 chapters are ready', async ({
	page
}) => {
	let unlocked = false;

	await page.route('**/api/v1/**', async (route) => {
		const url = new URL(route.request().url());
		const path = url.pathname.replace(/^\/api\/v1/, '');

		if (path === '/config/public') {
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

		if (path === '/projects/current') {
			return route.fulfill({
				json: {
					id: 'proj-1',
					user_id: 'local-ada@unilag.edu.ng',
					topic: 'Solar Microgrids in Kano',
					school: 'BUK',
					department: 'Electrical Engineering',
					supervisor_name: 'Dr. Bello',
					status: 'active',
					chapters: [],
					created_at: new Date().toISOString(),
					updated_at: new Date().toISOString()
				}
			});
		}

		if (path === '/projects/proj-1/readiness') {
			const chapters = [1, 2, 3, 4, 5].map((n) => ({
				id: `ch-${n}`,
				number: n,
				title: `Chapter Title ${n}`,
				status: unlocked || n <= 2 ? 'ready' : 'not_started',
				latest_score: unlocked || n <= 2 ? 82 : null,
				marked_ready_manually: false,
				below_recommended_threshold: false
			}));
			return route.fulfill({
				json: {
					project_id: 'proj-1',
					project_topic: 'Solar Microgrids in Kano',
					unlocked,
					ready_count: unlocked ? 5 : 2,
					total_chapters: 5,
					ready_score_threshold: 75,
					formatting_enabled: false,
					payments_enabled: false,
					next_unfinished_chapter: unlocked ? null : chapters[2],
					chapters,
					exports: []
				}
			});
		}

		return route.fulfill({ status: 404, json: { detail: 'Unmocked' } });
	});

	// Sign in via local preview mode.
	await page.goto('/login');
	await page.getByLabel('Username').fill('ada_unilag');
	await page.getByLabel('Password', { exact: true }).fill('Password123!');
	await page.locator('form').getByRole('button', { name: 'Sign in' }).click();
	await expect(page).toHaveURL('/');

	// 1. In-progress state (2 of 5 ready) shows shortcut to Chapter 3.
	await page.goto('/submit');
	await expect(page.locator('#main').getByText(/2 of 5 chapters ready/)).toBeVisible();
	await expect(page.getByRole('link', { name: /Continue chapter/ })).toHaveAttribute(
		'href',
		'/chapters/ch-3/upload'
	);

	// Accessibility check on in-progress Defense Prep screen.
	const axeLocked = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
	expect(axeLocked.violations).toEqual([]);

	// 2. Defense-ready state (all 5 ready) shows real Defense Prep actions.
	unlocked = true;
	await page.evaluate(() => {
		for (const k of Object.keys(window.sessionStorage)) {
			if (k.startsWith('pv_ws_cache_')) window.sessionStorage.removeItem(k);
		}
	});
	await page.reload();
	await expect(page.getByText('Defense ready', { exact: true })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Download full project' })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Likely panel questions' })).toBeVisible();

	const axeUnlocked = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
	expect(axeUnlocked.violations).toEqual([]);
});
