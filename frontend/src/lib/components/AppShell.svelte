<script lang="ts">
	import { page } from '$app/state';
	import type { Snippet } from 'svelte';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import type { UserEntitlements } from '$lib/api/types';
	import { auth } from '$lib/stores/auth.svelte';
	import BottomTabBar from './BottomTabBar.svelte';
	import LaunchBanner from './LaunchBanner.svelte';
	import OfflineBanner from './OfflineBanner.svelte';
	import Sidebar from './Sidebar.svelte';
	import ToastHost from './ToastHost.svelte';
	import TopBar from './TopBar.svelte';

	let { children }: { children: Snippet } = $props();
	let paymentsEnabled = $state(false);
	let freePeriodEndsAt = $state<string | null>(null);
	let configLoaded = $state(false);
	let readyCount = $state(0);
	let totalChapters = $state(5);
	let hasProject = $state(false);
	let entitlements = $state<UserEntitlements | null>(null);

	const AUTH_ROUTES = ['/login', '/forgot-password', '/reset-password'];
	const isAuthRoute = $derived(AUTH_ROUTES.includes(page.url.pathname));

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
			entitlements = null;
			return;
		}
		void auth.session;
		Promise.all([
			api.getCurrentProject().catch(() => null),
			api.getMyEntitlements().catch(() => null)
		]).then(([proj, ent]) => {
			if (proj) {
				hasProject = true;
				totalChapters = proj.chapters.length || 5;
				readyCount = proj.chapters.filter((c) => c.status === 'ready').length;
			} else {
				hasProject = false;
			}
			entitlements = ent;
		});
	});
</script>

<a class="skip-link" href="#main">Skip to content</a>

<div class={['shell', { 'auth-mode': isAuthRoute }]}>
	{#if !isAuthRoute}
		<div class="sidebar-slot"><Sidebar {entitlements} /></div>
	{/if}
	<div class="main-col">
		<OfflineBanner />
		<TopBar {readyCount} {totalChapters} {hasProject} {isAuthRoute} />
		{#if configLoaded && !isAuthRoute}
			<LaunchBanner {paymentsEnabled} {freePeriodEndsAt} />
		{/if}
		<main id="main" tabindex="-1">
			{#key page.url.pathname}
				<div class="route-stage">
					{@render children()}
				</div>
			{/key}
		</main>
	</div>
	{#if !isAuthRoute}
		<div class="tabbar-slot"><BottomTabBar /></div>
	{/if}
	<ToastHost />
</div>

<style>
	.skip-link {
		position: fixed;
		left: var(--space-4);
		top: var(--space-4);
		z-index: 100;
		padding: var(--space-2) var(--space-4);
		background: var(--color-primary);
		color: var(--color-text-on-primary);
		border-radius: var(--radius-md);
		opacity: 0;
		pointer-events: none;
		transform: translateY(-200%);
	}
	.skip-link:focus {
		opacity: 1;
		pointer-events: auto;
		transform: translateY(0);
	}
	.shell {
		min-height: 100dvh;
		width: 100%;
		max-width: 100%;
	}
	.main-col {
		min-height: 100dvh;
		min-width: 0;
		flex: 1;
		width: 100%;
		display: flex;
		flex-direction: column;
	}
	main {
		width: 100%;
		max-width: var(--content-max);
		margin: 0 auto;
		padding: var(--space-6) var(--space-4)
			calc(var(--tabbar-height) + env(safe-area-inset-bottom) + var(--space-8));
		outline: none;
		flex: 1;
		min-width: 0;
	}
	.route-stage {
		animation: pv-fade-in var(--duration-fast) var(--ease-out) both;
	}
	.shell.auth-mode main {
		padding-bottom: var(--space-10);
	}
	/* Mobile (< 768px): fixed bottom tab bar, no sidebar. */
	.sidebar-slot {
		display: none;
	}
	@media (min-width: 768px) {
		.shell:not(.auth-mode) {
			display: flex;
			align-items: stretch;
		}
		.shell:not(.auth-mode) .sidebar-slot {
			display: block;
			width: 220px;
			flex-shrink: 0;
		}
		.shell:not(.auth-mode) .tabbar-slot {
			display: none;
		}
		main {
			padding: var(--space-6) var(--space-6) var(--space-8);
		}
	}
	@media (min-width: 1024px) {
		.shell:not(.auth-mode) .sidebar-slot {
			width: var(--sidebar-width);
		}
	}
</style>
