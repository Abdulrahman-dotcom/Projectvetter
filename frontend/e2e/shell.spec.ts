import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

const DESTINATIONS = [
	{ label: 'Overview', path: '/', heading: /Welcome/ },
	{ label: 'Chapters', path: '/chapters', heading: 'Chapters' },
	{ label: 'Dr. AI', path: '/coach', heading: 'Dr. AI' },
	{ label: 'Defense Prep', path: '/defense-prep', heading: 'Defense Prep' },
	{ label: 'Account', path: '/account', heading: 'Account' }
];

test('primary navigation reaches all five destinations', async ({ page }) => {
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
