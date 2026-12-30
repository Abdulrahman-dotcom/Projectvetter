import { expect, test } from '@playwright/test';

const BREAKPOINTS = [360, 390, 768, 1024, 1440, 1920];
const ROUTES = ['/', '/login', '/chapters', '/coach', '/defense-prep', '/account', '/setup'];

test('no horizontal overflow across 360, 390, 768, 1024, 1440 and 1920px viewports', async ({
	page
}) => {
	test.setTimeout(90_000);
	for (const width of BREAKPOINTS) {
		await page.setViewportSize({ width, height: 840 });
		for (const path of ROUTES) {
			await page.goto(path);
			await page.getByRole('heading', { level: 1 }).waitFor();
			const overflow = await page.evaluate(
				() => document.documentElement.scrollWidth - window.innerWidth
			);
			expect(overflow, `overflow on ${path} at ${width}px`).toBeLessThanOrEqual(1);
		}
	}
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

	// Sign in and verify /setup progress bar is the exact same width as the form card.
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
