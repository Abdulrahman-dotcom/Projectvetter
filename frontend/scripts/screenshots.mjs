// Dev helper: captures signed-in mobile and desktop screenshots of the redesigned Home dashboard.
// Usage: node scripts/screenshots.mjs <outDir>   (expects `npm run preview` on :4173)
import { chromium, devices } from '@playwright/test';

const out = process.argv[2] ?? 'screenshots';
const browser = await chromium.launch();

const sampleProject = {
	id: 'proj-1',
	user_id: 'local-tunde@ui.edu.ng',
	topic: 'Mobile Banking and Financial Inclusion in Rural South-West Nigeria',
	school: 'University of Ibadan',
	department: 'Economics',
	supervisor_name: 'Prof. Adeyemi',
	status: 'active',
	chapters: [
		{ id: 'ch-1', project_id: 'proj-1', number: 1, title: 'Introduction', chapter_type: 'intro', status: 'ready', marked_ready_manually: false, current_version_id: 'v1', updated_at: new Date().toISOString() },
		{ id: 'ch-2', project_id: 'proj-1', number: 2, title: 'Literature Review', chapter_type: 'lit_review', status: 'ready', marked_ready_manually: false, current_version_id: 'v2', updated_at: new Date().toISOString() },
		{ id: 'ch-3', project_id: 'proj-1', number: 3, title: 'Methodology', chapter_type: 'method', status: 'needs_fixes', marked_ready_manually: false, current_version_id: 'v3', updated_at: new Date().toISOString() },
		{ id: 'ch-4', project_id: 'proj-1', number: 4, title: 'Data & Results', chapter_type: 'results', status: 'uploaded', marked_ready_manually: false, current_version_id: 'v4', updated_at: new Date().toISOString() },
		{ id: 'ch-5', project_id: 'proj-1', number: 5, title: 'Conclusion', chapter_type: 'conclusion', status: 'not_started', marked_ready_manually: false, current_version_id: null, updated_at: new Date().toISOString() }
	],
	created_at: new Date().toISOString(),
	updated_at: new Date().toISOString()
};

const sampleReport = {
	id: 'rep-3',
	chapter_version_id: 'v3',
	chapter_id: 'ch-3',
	version_no: 2,
	overall_score: 58,
	ready_score_threshold: 75,
	rubric_scores: [],
	summary: 'Good methodology outline with 3 quick fixes.',
	issues: [
		{
			id: 'i1',
			report_id: 'rep-3',
			severity: 'critical',
			category: 'Sampling Formula',
			location_hint: 'Section 3.3',
			explanation: 'Confidence level is omitted.',
			suggested_fix: 'add the confidence level to your sample size formula. Mentioning 95% confidence makes it airtight for your defense panel.',
			status: 'open'
		},
		{ id: 'i2', report_id: 'rep-3', severity: 'major', category: 'Citations', location_hint: '3.2', explanation: 'Add source.', suggested_fix: 'Cite Yamane (1967).', status: 'open' },
		{ id: 'i3', report_id: 'rep-3', severity: 'minor', category: 'Tone', location_hint: '3.1', explanation: 'Tighten wording.', suggested_fix: 'Use past tense.', status: 'open' }
	],
	model: 'fake-dr-ai-v1',
	prompt_version: 'v1',
	detail_level: 'full',
	cached: false,
	created_at: new Date().toISOString()
};

for (const [name, opts] of [
	['mobile-dashboard', devices['Pixel 7']],
	['desktop-dashboard', { viewport: { width: 1366, height: 860 } }]
]) {
	const ctx = await browser.newContext(opts);
	const page = await ctx.newPage();
	await page.addInitScript(() => {
		window.sessionStorage.setItem(
			'pv_demo_session',
			JSON.stringify({ accessToken: 'demo', userId: 'local-tunde', email: 'tunde@ui.edu.ng' })
		);
	});
	await page.route('**/api/v1/**', async (route) => {
		const path = new URL(route.request().url()).pathname.replace(/^\/api\/v1/, '');
		if (path === '/config/public') {
			return route.fulfill({ json: { ready_score_threshold: 75, payments_enabled: false, formatting_enabled: false, free_period_ends_at: null, max_upload_mb: 10, default_chapter_titles: [] } });
		}
		if (path === '/me') {
			return route.fulfill({ json: { user_id: 'local-tunde', email: 'tunde@ui.edu.ng', full_name: 'Tunde Adeyemi', school: 'University of Ibadan', department: 'Economics', phone: null, phone_verified_at: null, is_founding_student: true, referral_code: 'TUNDE123', created_at: new Date().toISOString() } });
		}
		if (path === '/projects/current') return route.fulfill({ json: sampleProject });
		if (path === '/chapters/ch-3/report') return route.fulfill({ json: sampleReport });
		return route.fulfill({ status: 404, json: {} });
	});
	await page.goto('http://localhost:4173/');
	await page.getByRole('heading', { level: 1 }).waitFor();
	await page.getByText('Let\'s polish Chapter 3').waitFor();
	await page.screenshot({ path: `${out}/${name}.png`, fullPage: true });
}
await browser.close();
