// Dev helper: screenshots of the app shell at mobile and desktop sizes.
// Usage: node scripts/screenshots.mjs <outDir>   (expects `npm run preview` on :4173)
import { chromium, devices } from '@playwright/test';

const out = process.argv[2] ?? 'screenshots';
const browser = await chromium.launch();
for (const [name, opts] of [
	['mobile', devices['Pixel 7']],
	['desktop', { viewport: { width: 1280, height: 800 } }]
]) {
	const page = await (await browser.newContext(opts)).newPage();
	for (const path of ['/', '/chapters']) {
		await page.goto('http://localhost:4173' + path);
		await page.getByRole('heading', { level: 1 }).waitFor();
		const slug = path === '/' ? 'home' : path.slice(1);
		await page.screenshot({ path: `${out}/${name}-${slug}.png` });
	}
}
await browser.close();
