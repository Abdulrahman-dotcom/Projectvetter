import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('end-to-end Phase 2 flow: upload -> polling -> vetting results -> filter -> manual ready', async ({
	page
}) => {
	let chapterStatus: 'not_started' | 'vetting' | 'needs_fixes' | 'ready' = 'not_started';
	let markedManually = false;

	const report = {
		id: 'rep-1',
		chapter_version_id: 'ver-1',
		chapter_id: 'ch-1',
		version_no: 1,
		overall_score: 64,
		ready_score_threshold: 75,
		rubric_scores: [
			{
				key: 'background_and_problem',
				label: 'Background & Problem Statement',
				score: 72,
				weight: 25,
				comment: 'Clear context, sharpen the problem gap.'
			},
			{
				key: 'citations_and_evidence',
				label: 'Citations & Grounding',
				score: 45,
				weight: 15,
				comment: 'Missing citations for key claims.'
			}
		],
		summary: 'Solid opening structure, but add in-text citations before submitting to your supervisor.',
		issues: [
			{
				id: 'iss-1',
				report_id: 'rep-1',
				severity: 'critical',
				category: 'Citations & Grounding',
				location_hint: 'Section 1.1',
				explanation: 'No in-text citations support the outage statistics.',
				suggested_fix: 'Cite the primary report or paper for each statistic using (Author, Year).',
				status: 'open'
			},
			{
				id: 'iss-2',
				report_id: 'rep-1',
				severity: 'minor',
				category: 'Academic Tone',
				location_hint: 'Opening paragraph',
				explanation: 'One sentence uses informal phrasing.',
				suggested_fix: 'Replace casual wording with objective academic phrasing.',
				status: 'open'
			}
		],
		model: 'fake-dr-ai-v1',
		prompt_version: 'v1',
		detail_level: 'full',
		cached: false,
		created_at: new Date().toISOString()
	};

	await page.route('**/api/v1/**', async (route) => {
		const url = new URL(route.request().url());
		const path = url.pathname.replace(/^\/api\/v1/, '');
		const method = route.request().method();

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
		if (path === '/chapters/ch-1' && method === 'GET') {
			return route.fulfill({
				json: {
					id: 'ch-1',
					project_id: 'proj-1',
					number: 1,
					title: 'Introduction',
					chapter_type: 'intro',
					status: chapterStatus,
					marked_ready_manually: markedManually,
					current_version_id: chapterStatus === 'not_started' ? null : 'ver-1',
					updated_at: new Date().toISOString()
				}
			});
		}
		if (path === '/chapters/ch-1/versions' && method === 'GET') {
			return route.fulfill({ json: [] });
		}
		if (path === '/chapters/ch-1/versions' && method === 'POST') {
			chapterStatus = 'vetting';
			return route.fulfill({
				status: 201,
				json: {
					id: 'ver-1',
					chapter_id: 'ch-1',
					version_no: 1,
					original_filename: 'ch1.pdf',
					file_type: 'pdf',
					size_bytes: 200,
					text_hash: 'a'.repeat(64),
					uploaded_at: new Date().toISOString(),
					job_id: 'job-1'
				}
			});
		}
		if (path === '/jobs/job-1' && method === 'GET') {
			chapterStatus = 'needs_fixes';
			return route.fulfill({
				json: {
					id: 'job-1',
					type: 'vet_chapter',
					status: 'completed',
					attempts: 1,
					last_error: null,
					result: { report_id: 'rep-1' },
					created_at: new Date().toISOString(),
					updated_at: new Date().toISOString()
				}
			});
		}
		if (path === '/chapters/ch-1/report' && method === 'GET') {
			return route.fulfill({ json: report });
		}
		if (path === '/chapters/ch-1/mark-ready' && method === 'POST') {
			chapterStatus = 'ready';
			markedManually = true;
			return route.fulfill({
				json: {
					id: 'ch-1',
					project_id: 'proj-1',
					number: 1,
					title: 'Introduction',
					chapter_type: 'intro',
					status: 'ready',
					marked_ready_manually: true,
					current_version_id: 'ver-1',
					updated_at: new Date().toISOString()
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

	// Upload chapter -> polls job -> lands on Vetting Results.
	await page.goto('/chapters/ch-1/upload');
	await page.locator('input[type="file"]').setInputFiles({
		name: 'ch1.pdf',
		mimeType: 'application/pdf',
		buffer: Buffer.from('%PDF-1.4\n%%EOF\n')
	});
	await page.getByRole('button', { name: 'Upload chapter' }).click();

	await expect(page).toHaveURL('/chapters/ch-1/results');
	await expect(page.getByRole('heading', { name: '64%' })).toBeVisible();
	await expect(page.getByText(/Solid opening structure/)).toBeVisible();

	// Filter to Critical issues only.
	await page.getByRole('button', { name: 'Critical (1)' }).click();
	await expect(page.getByText('No in-text citations support the outage statistics.')).toBeVisible();
	await expect(page.getByText('One sentence uses informal phrasing.')).toHaveCount(0);

	// Accessibility check on Results screen.
	const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
	expect(axe.violations).toEqual([]);

	// Manual mark-ready below threshold shows warning and succeeds on confirm.
	await page.getByRole('button', { name: 'Mark ready anyway' }).click();
	await expect(page.getByRole('alert')).toContainText('below the recommended');
	await page.getByRole('button', { name: 'Yes, mark ready anyway' }).click();
	await expect(page.getByText(/You marked this chapter ready manually/)).toBeVisible();
});
