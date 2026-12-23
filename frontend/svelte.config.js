import adapter from '@sveltejs/adapter-static';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

/** @type {import('@sveltejs/kit').Config} */
const config = {
	preprocess: vitePreprocess(),
	kit: {
		// SPA mode: static files + index.html fallback, deployable to any static host.
		adapter: adapter({ fallback: 'index.html' })
	}
};

export default config;
