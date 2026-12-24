import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('end-to-end Phase 3 flow: version comparison on Results -> Dr. AI coach chat', async ({
	page
}) => {
	const messages: Array<{
		id: string;
		project_id: string;
		chapter_id: string;
		role: 'user' | 'assistant';
		content: string;
		created_at: string;
	}> = [];

	await page.route('**/api/v1/**', async (route) => {
		const url = new URL(route.request().url());
		const path = url.pathname.replace(/^\/api\/v1/, '');
		const method = route.request().method();

		if (path === '/projects/current' && method === 'GET') {
			return route.fulfill({
				json: {
					id: 'proj-1',
					user_id: 'local-ada@unilag.edu.ng',
					topic: 'Solar Microgrids in Kano',
					school: 'BUK',
					department: 'Electrical Engineering',
					supervisor_name: 'Dr. Bello',
					status: 'active',
					chapters: [
						{
							id: 'ch-1',
							project_id: 'proj-1',
							number: 1,
							title: 'Introduction',
							chapter_type: 'intro',
							status: 'ready',
							marked_ready_manually: false,
							current_version_id: 'ver-2',
							updated_at: new Date().toISOString()
						}
					],
					created_at: new Date().toISOString(),
					updated_at: new Date().toISOString()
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
					status: 'ready',
					marked_ready_manually: false,
					current_version_id: 'ver-2',
					updated_at: new Date().toISOString()
				}
			});
		}

		if (path === '/chapters/ch-1/report' && method === 'GET') {
			return route.fulfill({
				json: {
					id: 'rep-2',
					chapter_version_id: 'ver-2',
					chapter_id: 'ch-1',
					version_no: 2,
					overall_score: 82,
					ready_score_threshold: 75,
					rubric_scores: [
						{
							key: 'citations_and_evidence',
							label: 'Citations & Grounding',
							score: 85,
							weight: 15,
							comment: 'Strong citations added.'
						}
					],
					summary: 'Great improvement! Adding citations brought this chapter above the 75% ready bar.',
					issues: [
						{
							id: 'iss-2',
							report_id: 'rep-2',
							severity: 'minor',
							category: 'Academic Tone',
							location_hint: 'Opening paragraph',
							explanation: 'One sentence can be tightened.',
							suggested_fix: 'Use formal phrasing.',
							status: 'open'
						}
					],
					comparison: {
						previous_version_no: 1,
						previous_score: 64,
						score_delta: 18,
						improved: ['Resolved — Citations & Grounding: Missing in-text citations'],
						still_open: ['Academic Tone: One sentence can be tightened.'],
						new_issues: []
					},
					model: 'fake-dr-ai-v1',
					prompt_version: 'v1',
					detail_level: 'full',
					cached: false,
					created_at: new Date().toISOString()
				}
			});
		}

		if (path === '/coach/threads/ch-1' && method === 'GET') {
			return route.fulfill({
				json: {
					chapter_id: 'ch-1',
					chapter_number: 1,
					chapter_title: 'Introduction',
					latest_score: 82,
					open_issues_count: 1,
					suggested_prompts: ['Give me a quick checklist before I re-upload'],
					messages
				}
			});
		}

		if (path === '/coach/threads/ch-1/messages' && method === 'POST') {
			const body = route.request().postDataJSON();
			const now = new Date().toISOString();
			const userMessage = {
				id: `u-${messages.length + 1}`,
				project_id: 'proj-1',
				chapter_id: 'ch-1',
				role: 'user' as const,
				content: body.content,
				created_at: now
			};
			const assistantMessage = {
				id: `a-${messages.length + 2}`,
				project_id: 'proj-1',
				chapter_id: 'ch-1',
				role: 'assistant' as const,
				content: 'Your latest score is 82%. Fix the minor tone note in Word and you are set.',
				created_at: now
			};
			messages.push(userMessage, assistantMessage);
			return route.fulfill({ status: 201, json: { user_message: userMessage, assistant_message: assistantMessage } });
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

	// 1. Check version comparison card on Results screen.
	await page.goto('/chapters/ch-1/results');
	await expect(page.getByRole('heading', { name: 'Changes since Version 1' })).toBeVisible();
	await expect(page.getByText('+18 pts')).toBeVisible();
	await expect(page.getByText(/Resolved — Citations/)).toBeVisible();

	// 2. Click "Ask Dr. AI" -> lands on /coach?chapter=ch-1 and chats with Dr. AI.
	await page.getByRole('link', { name: 'Ask Dr. AI' }).click();
	await expect(page).toHaveURL('/coach?chapter=ch-1');
	await expect(page.getByText('Latest score: 82%')).toBeVisible();

	await page.getByRole('button', { name: 'Give me a quick checklist before I re-upload' }).click();
	await expect(page.getByText(/Fix the minor tone note in Word/)).toBeVisible();

	// Accessibility check on Dr. AI Coach screen.
	const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
	expect(axe.violations).toEqual([]);
});
