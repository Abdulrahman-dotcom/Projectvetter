import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('end-to-end Phase 1 flow: sign in -> project setup -> chapters -> upload -> profile', async ({
	page
}) => {
	// Stateful mock of the FastAPI backend so the full flow runs deterministically in CI.
	let profile = {
		user_id: 'local-ada@unilag.edu.ng',
		email: 'ada@unilag.edu.ng',
		full_name: '',
		school: '',
		department: '',
		phone: null as string | null,
		phone_verified_at: null,
		is_founding_student: true,
		referral_code: 'FOUND123',
		created_at: new Date().toISOString()
	};
	let project: {
		id: string;
		user_id: string;
		topic: string;
		school: string;
		department: string;
		supervisor_name: string;
		status: 'active';
		chapters: Array<{
			id: string;
			project_id: string;
			number: number;
			title: string;
			chapter_type: string;
			status: string;
			marked_ready_manually: boolean;
			current_version_id: string | null;
			updated_at: string;
		}>;
		created_at: string;
		updated_at: string;
	} | null = null;
	const versions: Array<{
		id: string;
		chapter_id: string;
		version_no: number;
		original_filename: string;
		file_type: 'pdf' | 'docx';
		size_bytes: number;
		text_hash: string;
		uploaded_at: string;
	}> = [];

	await page.route('**/api/v1/**', async (route) => {
		const url = new URL(route.request().url());
		const path = url.pathname.replace(/^\/api\/v1/, '');
		const method = route.request().method();

		if (path === '/config/public' && method === 'GET') {
			return route.fulfill({
				json: {
					ready_score_threshold: 75,
					payments_enabled: false,
					formatting_enabled: false,
					free_period_ends_at: null,
					max_upload_mb: 10,
					default_chapter_titles: [
						{ number: 1, chapter_type: 'intro', title: 'Introduction' },
						{ number: 2, chapter_type: 'lit_review', title: 'Literature Review' },
						{ number: 3, chapter_type: 'method', title: 'Methodology' },
						{ number: 4, chapter_type: 'results', title: 'Results and Discussion' },
						{ number: 5, chapter_type: 'conclusion', title: 'Summary, Conclusion and Recommendations' }
					]
				}
			});
		}

		if (path === '/me' && method === 'GET') {
			return route.fulfill({ json: profile });
		}
		if (path === '/me' && method === 'PATCH') {
			const body = route.request().postDataJSON();
			profile = { ...profile, ...body };
			return route.fulfill({ json: profile });
		}
		if (path === '/me' && method === 'DELETE') {
			project = null;
			return route.fulfill({ json: { deleted: true, message: 'Deleted' } });
		}

		if (path === '/projects/current' && method === 'GET') {
			return route.fulfill({ json: project });
		}
		if (path === '/projects' && method === 'POST') {
			const body = route.request().postDataJSON();
			const now = new Date().toISOString();
			const types = ['intro', 'lit_review', 'method', 'results', 'conclusion'];
			project = {
				id: 'proj-1',
				user_id: profile.user_id,
				topic: body.topic,
				school: body.school,
				department: body.department,
				supervisor_name: body.supervisor_name ?? '',
				status: 'active',
				chapters: (body.chapter_titles as string[]).map((title: string, idx: number) => ({
					id: `ch-${idx + 1}`,
					project_id: 'proj-1',
					number: idx + 1,
					title,
					chapter_type: types[idx],
					status: 'not_started',
					marked_ready_manually: false,
					current_version_id: null,
					updated_at: now
				})),
				created_at: now,
				updated_at: now
			};
			return route.fulfill({ status: 201, json: project });
		}

		const chMatch = path.match(/^\/chapters\/([^/]+)$/);
		if (chMatch && method === 'GET' && project) {
			const ch = project.chapters.find((c) => c.id === chMatch[1]);
			return ch
				? route.fulfill({ json: ch })
				: route.fulfill({ status: 404, json: { detail: 'Not found' } });
		}

		const verMatch = path.match(/^\/chapters\/([^/]+)\/versions$/);
		if (verMatch && method === 'GET') {
			return route.fulfill({ json: versions.filter((v) => v.chapter_id === verMatch[1]) });
		}
		if (verMatch && method === 'POST' && project) {
			const ch = project.chapters.find((c) => c.id === verMatch[1]);
			const created = {
				id: `ver-${versions.length + 1}`,
				chapter_id: verMatch[1],
				version_no: versions.length + 1,
				original_filename: 'chapter1.pdf',
				file_type: 'pdf' as const,
				size_bytes: 120,
				text_hash: 'a'.repeat(64),
				uploaded_at: new Date().toISOString()
			};
			versions.unshift(created);
			if (ch) {
				ch.status = 'uploaded';
				ch.current_version_id = created.id;
			}
			return route.fulfill({ status: 201, json: created });
		}

		return route.fulfill({ status: 404, json: { detail: 'Unmocked route' } });
	});

	// 1. Sign in via username + password (local preview mode).
	await page.goto('/login');
	await page.getByLabel('Username').fill('ada_unilag');
	await page.getByLabel('Password', { exact: true }).fill('Password123!');
	await page.locator('form').getByRole('button', { name: 'Sign in' }).click();

	await expect(page).toHaveURL('/');
	await expect(page.getByRole('heading', { name: 'Set up your project' })).toBeVisible();

	// 2. Project setup (2-step flow).
	await page.getByRole('link', { name: 'Set up project' }).click();
	await expect(page).toHaveURL('/setup');
	await page.getByLabel('Project topic').fill('Solar Microgrids for Small Businesses in Kano');
	await page.getByLabel('University / Polytechnic').fill('Bayero University Kano');
	await page.getByLabel('Department').fill('Electrical Engineering');
	await page.getByLabel('Supervisor name (optional)').fill('Dr. Amina Bello');
	await page.getByRole('button', { name: 'Continue to chapters' }).click();

	await expect(page.getByText('Step 2 of 2')).toBeVisible();
	await page.getByRole('button', { name: 'Save project' }).click();

	// 3. Chapters list shows 5 chapters.
	await expect(page).toHaveURL('/chapters');
	await expect(page.getByText('Chapter 1')).toBeVisible();
	await expect(page.getByText('Chapter 5')).toBeVisible();

	// 4. Upload a valid PDF for Chapter 1.
	await page.getByRole('link', { name: 'Upload draft' }).first().click();
	await expect(page).toHaveURL('/chapters/ch-1/upload');

	const fileInput = page.locator('input[type="file"]');
	await fileInput.setInputFiles({
		name: 'chapter1.pdf',
		mimeType: 'application/pdf',
		buffer: Buffer.from('%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\n%%EOF\n')
	});
	await page.getByRole('button', { name: 'Upload chapter' }).click();
	await expect(page.locator('#main').getByText(/Version 1 uploaded safely/)).toBeVisible();
	await expect(page.getByText('chapter1.pdf')).toBeVisible();

	// Accessibility check on the upload screen.
	const axeUpload = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
	expect(axeUpload.violations).toEqual([]);

	// 5. Account / Profile edit.
	await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'Account' }).click();
	await expect(page).toHaveURL('/account');
	await expect(page.getByText('Founding Student')).toBeVisible();
	await page.getByLabel('What should we call you? (optional)').fill('Ada Okafor');
	await page.getByRole('button', { name: 'Save changes' }).click();
	await expect(page.getByText('Your profile has been updated.')).toBeVisible();
});
