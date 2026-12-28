<script lang="ts">
	import { page } from '$app/state';
	import type { Snippet } from 'svelte';
	import { onMount } from 'svelte';
	import { initAnalytics } from '$lib/analytics';
	import { api } from '$lib/api/client';
	import type { ProjectReadiness, UserEntitlements } from '$lib/api/types';
	import { computeReadiness } from '$lib/readiness';
	import { auth } from '$lib/stores/auth.svelte';
	import BackendWakeBanner from './BackendWakeBanner.svelte';
	import BottomTabBar from './BottomTabBar.svelte';
	import FeedbackButton from './FeedbackButton.svelte';
	import LaunchBanner from './LaunchBanner.svelte';
	import OfflineBanner from './OfflineBanner.svelte';
	import Sidebar from './Sidebar.svelte';
	import ToastHost from './ToastHost.svelte';
	import TopBar from './TopBar.svelte';

	let { children }: { children: Snippet } = $props();
	let paymentsEnabled = $state(false);
	let freePeriodEndsAt = $state<string | null>(null);
	let configLoaded = $state(false);
	let readiness = $state<ProjectReadiness | null>(null);
	let entitlements = $state<UserEntitlements | null>(null);

	const readinessSummary = $derived(computeReadiness(readiness));

	const AUTH_ROUTES = ['/login', '/forgot-password', '/reset-password'];
	const PUBLIC_ROUTES = ['/', '/privacy', '/terms'];
	const isPublicPage = $derived(
		PUBLIC_ROUTES.includes(page.url.pathname) && auth.ready && !auth.isSignedIn
	);
	const isAuthRoute = $derived(AUTH_ROUTES.includes(page.url.pathname) || isPublicPage);

	onMount(async () => {
		initAnalytics();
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
			readiness = null;
			entitlements = null;
			return;
		}
		void auth.session;
		Promise.all([
			api.getCurrentProject().catch(() => null),
			api.getMyEntitlements().catch(() => null)
		]).then(async ([proj, ent]) => {
			entitlements = ent;
			if (proj) {
				readiness = await api.getProjectReadiness(proj.id).catch(() => null);
			} else {
				readiness = null;
			}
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
		<BackendWakeBanner />
		<TopBar summary={readinessSummary} {isAuthRoute} />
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
		<footer class="app-footer" aria-label="Legal links">
			<span>ProjectVetter AI</span>
			<nav class="footer-links" aria-label="Legal">
				{#if auth.isSignedIn}
					<FeedbackButton />
					<span aria-hidden="true">·</span>
				{/if}
				<a href="/privacy">Privacy Policy</a>
				<span aria-hidden="true">·</span>
				<a href="/terms">Terms of Use</a>
			</nav>
		</footer>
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
		padding: var(--space-8) var(--space-4)
			calc(var(--tabbar-height) + env(safe-area-inset-bottom) + var(--space-8));
		scroll-margin-top: calc(var(--topbar-height) + var(--space-4));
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
			padding: var(--space-8) var(--space-6) var(--space-8);
		}
	}
	.app-footer {
		width: 100%;
		max-width: var(--content-max);
		margin: 0 auto;
		padding: var(--space-4) var(--space-4)
			calc(var(--tabbar-height) + env(safe-area-inset-bottom) + var(--space-4));
		border-top: 1px solid var(--color-border);
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-2) var(--space-4);
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.footer-links {
		display: inline-flex;
		align-items: center;
		gap: var(--space-2);
	}
	.footer-links a {
		color: var(--color-text-muted);
		text-decoration: underline;
		text-underline-offset: 2px;
	}
	.footer-links a:hover {
		color: var(--color-primary);
	}
	.shell.auth-mode .app-footer {
		padding-bottom: var(--space-6);
	}
	@media (min-width: 768px) {
		.app-footer {
			padding: var(--space-4) var(--space-6) var(--space-6);
		}
	}
	@media print {
		.sidebar-slot,
		.tabbar-slot,
		.skip-link,
		.app-footer {
			display: none !important;
		}
		main {
			max-width: 100%;
			padding: 0;
		}
	}
	@media (min-width: 1024px) {
		.shell:not(.auth-mode) .sidebar-slot {
			width: var(--sidebar-width);
		}
	}
</style>
