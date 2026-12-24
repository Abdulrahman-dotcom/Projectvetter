<script lang="ts">
	import type { Snippet } from 'svelte';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import { auth } from '$lib/stores/auth.svelte';
	import BottomTabBar from './BottomTabBar.svelte';
	import LaunchBanner from './LaunchBanner.svelte';
	import OfflineBanner from './OfflineBanner.svelte';
	import Sidebar from './Sidebar.svelte';
	import TopBar from './TopBar.svelte';

	let { children }: { children: Snippet } = $props();
	let paymentsEnabled = $state(false);
	let freePeriodEndsAt = $state<string | null>(null);
	let configLoaded = $state(false);
	let readyCount = $state(0);
	let totalChapters = $state(5);
	let hasProject = $state(false);

	onMount(async () => {
		try {
			const cfg = await api.getPublicConfig();
			paymentsEnabled = cfg.payments_enabled;
			freePeriodEndsAt = cfg.free_period_ends_at;
			configLoaded = true;
		} catch {
			// Keep banner unobtrusive if API is unreachable during offline boot.
		}
	});

	$effect(() => {
		if (!auth.ready || !auth.isSignedIn) {
			hasProject = false;
			readyCount = 0;
			return;
		}
		void auth.session;
		api
			.getCurrentProject()
			.then((proj) => {
				if (proj) {
					hasProject = true;
					totalChapters = proj.chapters.length || 5;
					readyCount = proj.chapters.filter((c) => c.status === 'ready').length;
				} else {
					hasProject = false;
				}
			})
			.catch(() => {
				hasProject = false;
			});
	});
</script>

<a class="skip-link" href="#main">Skip to content</a>

<div class="shell">
	<div class="sidebar-slot"><Sidebar /></div>
	<div class="main-col">
		<OfflineBanner />
		{#if configLoaded}
			<LaunchBanner {paymentsEnabled} {freePeriodEndsAt} />
		{/if}
		<TopBar {readyCount} {totalChapters} {hasProject} />
		<main id="main" tabindex="-1">
			{@render children()}
		</main>
	</div>
	<div class="tabbar-slot"><BottomTabBar /></div>
</div>

<style>
	.skip-link {
		position: absolute;
		left: var(--space-4);
		top: -100px;
		z-index: 100;
		padding: var(--space-2) var(--space-4);
		background: var(--color-primary);
		color: var(--color-text-on-primary);
		border-radius: var(--radius-md);
	}
	.skip-link:focus {
		top: var(--space-4);
	}
	main {
		max-width: var(--content-max);
		margin: 0 auto;
		padding: var(--space-6) var(--space-4) calc(var(--tabbar-height) + var(--space-8));
		outline: none;
	}
	/* Mobile first: tab bar visible, sidebar hidden. display:none also removes it from the a11y tree. */
	.sidebar-slot {
		display: none;
	}
	@media (min-width: 768px) {
		.sidebar-slot {
			display: block;
		}
		.tabbar-slot {
			display: none;
		}
		.main-col {
			margin-left: var(--sidebar-width);
		}
		main {
			padding: var(--space-8) var(--space-8) var(--space-12);
		}
	}
</style>
