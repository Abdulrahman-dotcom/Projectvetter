import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('Phase 4: Plans screen with anchor pricing, promo code, instalments and Paystack test checkout', async ({
	page
}) => {
	let activePlanCode = 'starter';

	await page.route('**/api/v1/**', async (route) => {
		const url = new URL(route.request().url());
		const path = url.pathname.replace(/^\/api\/v1/, '');
		const method = route.request().method();

		if (path === '/config/public') {
			return route.fulfill({
				json: {
					ready_score_threshold: 75,
					payments_enabled: true,
					formatting_enabled: false,
					free_period_ends_at: '2025-01-01T00:00:00Z',
					max_upload_mb: 10,
					default_chapter_titles: []
				}
			});
		}

		if (path === '/plans' && method === 'GET') {
			return route.fulfill({
				json: [
					{
						id: 'p-starter',
						code: 'starter',
						name: 'Starter (Free)',
						description: 'Vet 1 chapter',
						price_kobo: 0,
						price_ngn: 0,
						per_chapter_ngn: null,
						scope: 'account',
						is_highlighted: false,
						allows_instalments: false,
						features: ['1 chapter review']
					},
					{
						id: 'p-project',
						code: 'project_pass',
						name: 'Project Pass',
						description: 'All 5 chapters',
						price_kobo: 750000,
						price_ngn: 7500,
						per_chapter_ngn: 1500,
						scope: 'project',
						is_highlighted: true,
						allows_instalments: true,
						features: ['All 5 chapters', 'Unlimited re-uploads']
					}
				]
			});
		}

		if (path === '/me/entitlements' && method === 'GET') {
			return route.fulfill({
				json: {
					in_launch_mode: false,
					payments_enabled: true,
					free_period_ends_at: '2025-01-01T00:00:00Z',
					active_plan_code: activePlanCode,
					active_plan_name: activePlanCode === 'project_pass' ? 'Project Pass' : 'Starter (Free)',
					is_founding_student: true,
					founding_discount_available: activePlanCode !== 'project_pass',
					founding_discount_pct: 20,
					referral_code: 'ADA12345',
					vet_runs_limit_per_chapter_day: 3,
					coach_messages_used_today: 0,
					coach_messages_limit_day: 30,
					exports_used: 0,
					exports_limit: 1
				}
			});
		}

		if (path === '/codes/validate' && method === 'POST') {
			return route.fulfill({
				json: {
					valid: true,
					code: 'DEPT25',
					kind: 'group',
					discount_pct: 25,
					discount_kobo: 0,
					message: 'Department/group bundle discount applied (25% off).'
				}
			});
		}

		if (path === '/checkout' && method === 'POST') {
			return route.fulfill({
				status: 201,
				json: {
					reference: 'PV-TESTREF01',
					authorization_url: 'http://localhost:4173/plans?reference=PV-TESTREF01&test_checkout=1',
					amount_kobo: 206250,
					original_amount_kobo: 750000,
					discount_kobo: 337500,
					founding_discount_applied: true,
					applied_code: 'DEPT25',
					instalment_no: 1,
					total_instalments: 2,
					status: 'pending'
				}
			});
		}

		if (path === '/payments/PV-TESTREF01/verify' && method === 'GET') {
			activePlanCode = 'project_pass';
			return route.fulfill({
				json: {
					reference: 'PV-TESTREF01',
					status: 'success',
					plan_code: 'project_pass',
					entitlement_activated: true,
					message: 'Payment confirmed! Your plan is now active.'
				}
			});
		}

		return route.fulfill({ status: 404, json: { detail: 'Unmocked' } });
	});

	// Sign in via local preview mode.
	await page.goto('/login');
	await page.getByLabel('Email address').fill('ada@unilag.edu.ng');
	await page.getByRole('button', { name: 'Send sign-in code' }).click();
	await page.getByLabel('6-digit code').fill('123456');
	await page.getByRole('button', { name: 'Verify and continue' }).click();
	await expect(page).toHaveURL('/');

	await page.goto('/plans');
	await expect(page.getByText('Most popular')).toBeVisible();
	await expect(page.getByText(/Founding Student perk/)).toBeVisible();

	// Apply department bundle code & enable 2-instalment split.
	await page.getByLabel('Referral, promo, or department bundle code').fill('DEPT25');
	await page.getByRole('button', { name: 'Apply' }).click();
	await expect(page.getByText(/25% off/)).toBeVisible();

	await page.getByLabel(/Pay in 2 instalments/).check();

	// Accessibility check on Plans screen.
	const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
	expect(axe.violations).toEqual([]);

	// Paystack test-mode checkout + verification.
	await page.getByRole('button', { name: /Pay ₦.*with Paystack/ }).click();
	await expect(page.getByText('Payment confirmed! Your plan is now active.')).toBeVisible();
});
