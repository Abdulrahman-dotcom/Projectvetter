<script lang="ts">
	import { goto } from '$app/navigation';
	import type { ReadinessSummary } from '$lib/readiness';
	import { auth } from '$lib/stores/auth.svelte';
	import Icon from './Icon.svelte';

	let {
		summary,
		isAuthRoute = false
	}: {
		summary: ReadinessSummary;
		isAuthRoute?: boolean;
	} = $props();

	let menuOpen = $state(false);
	let menuWrap: HTMLDivElement | undefined = $state();

	const pct = $derived(summary.readinessPct);
	const initials = $derived.by(() => {
		const email = auth.session?.email ?? '';
		if (!email) return 'PV';
		return email.slice(0, 2).toUpperCase();
	});

	function handleWindowClick(event: MouseEvent) {
		if (menuOpen && menuWrap && !menuWrap.contains(event.target as Node)) {
			menuOpen = false;
		}
	}

	function handleWindowKeydown(event: KeyboardEvent) {
		if (menuOpen && event.key === 'Escape') {
			menuOpen = false;
		}
	}

	async function handleSignOut() {
		menuOpen = false;
		await auth.signOut();
		await goto('/');
	}
</script>

<svelte:window onclick={handleWindowClick} onkeydown={handleWindowKeydown} />

<header class={['topbar', { 'auth-topbar': isAuthRoute }]}>
	<a class={['brand-link', { 'always-show': isAuthRoute }]} href="/">
		<span class="brand-icon"><Icon name="cap" size={20} /></span>
		<span class="brand-name">ProjectVetter <strong>AI</strong></span>
	</a>

	{#if summary.hasProject && !isAuthRoute}
		<a
			class={['progress-pill', { 'pill-defense-ready': summary.isDefenseReady }]}
			href="/defense-prep"
			aria-label={summary.pillLabel}
			title={summary.pillLabel}
		>
			<span class="pill-text pill-full">{summary.pillLabel}</span>
			<span class="pill-text pill-compact">{summary.pillCompactLabel}</span>
			<span class="pill-track" aria-hidden="true">
				<span class="pill-fill" style={`width: ${pct}%`}></span>
			</span>
		</a>
	{:else}
		<div class="spacer"></div>
	{/if}

	<div class="account-slot" bind:this={menuWrap}>
		{#if auth.isSignedIn}
			<button
				type="button"
				class="avatar-btn"
				aria-label="Account menu"
				aria-haspopup="menu"
				aria-expanded={menuOpen}
				onclick={() => (menuOpen = !menuOpen)}
			>
				<span class="avatar">{initials}</span>
			</button>

			{#if menuOpen}
				<div class="dropdown" role="menu" aria-label="Account options">
					<div class="dropdown-header">
						<span class="dropdown-email">{auth.session?.email}</span>
					</div>
					<a
						class="dropdown-item"
						role="menuitem"
						href="/account"
						onclick={() => (menuOpen = false)}
					>
						<Icon name="profile" size={16} />
						<span>Profile</span>
					</a>
					<button
						type="button"
						class="dropdown-item danger"
						role="menuitem"
						onclick={handleSignOut}
					>
						<Icon name="logout" size={16} />
						<span>Sign out</span>
					</button>
				</div>
			{/if}
		{:else if !isAuthRoute}
			<a class="signin-pill" href="/login">Sign in</a>
		{/if}
	</div>
</header>
{#if summary.hasProject && !isAuthRoute}
	<div class="header-progress-strip" aria-hidden="true">
		<span
			class={['header-progress-fill', { ready: summary.isDefenseReady }]}
			style={`width: ${pct}%`}
		></span>
	</div>
{/if}

<style>
	.topbar {
		position: sticky;
		top: 0;
		z-index: 30;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-2);
		width: 100%;
		max-width: 100%;
		min-width: 0;
		height: var(--topbar-height);
		flex-shrink: 0;
		padding: 0 var(--space-3);
		background: var(--color-surface);
		border: 0;
		border-bottom: 1px solid var(--color-border);
	}
	.brand-link {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		min-width: 0;
		flex-shrink: 1;
		color: var(--color-text);
		text-decoration: none;
		font-size: var(--text-sm);
		font-weight: var(--weight-semibold);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	@media (min-width: 380px) {
		.topbar {
			gap: var(--space-3);
			padding: 0 var(--space-4);
		}
		.brand-link {
			font-size: var(--text-base);
		}
	}
	.brand-icon {
		display: grid;
		place-items: center;
		color: var(--color-primary);
	}
	.brand-name strong {
		color: var(--color-primary);
	}
	.progress-pill {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 3px;
		padding: 4px 10px;
		border-radius: var(--radius-full);
		background: var(--color-surface-muted);
		border: 1px solid var(--color-border);
		text-decoration: none;
		color: var(--color-text);
		min-width: 0;
		max-width: 100%;
		overflow: hidden;
		flex-shrink: 0;
	}
	.progress-pill:hover {
		border-color: var(--color-primary-200);
		background: var(--color-primary-soft);
	}
	.pill-text {
		font-size: clamp(0.6875rem, 2.8vw, 0.75rem);
		line-height: 1.2;
		font-weight: var(--weight-semibold);
		white-space: nowrap;
	}
	.pill-full {
		display: none;
	}
	@media (min-width: 560px) {
		.pill-full {
			display: inline;
		}
		.pill-compact {
			display: none;
		}
	}
	.pill-track {
		display: none;
		height: 4px;
		width: 100%;
		border-radius: var(--radius-full);
		background: var(--color-border);
		overflow: hidden;
	}
	@media (min-width: 360px) {
		.pill-track {
			display: block;
		}
	}
	.header-progress-strip {
		display: block;
		width: 100%;
		height: 3px;
		background: var(--color-border);
		overflow: hidden;
	}
	.header-progress-fill {
		display: block;
		height: 100%;
		background: var(--color-primary);
		transition: width var(--duration-slow) var(--ease-out);
	}
	.header-progress-fill.ready {
		background: var(--color-success-600);
	}
	@media (min-width: 360px) {
		.header-progress-strip {
			display: none;
		}
	}
	.pill-fill {
		display: block;
		height: 100%;
		border-radius: var(--radius-full);
		background: var(--color-primary);
		transition: width var(--duration-slow) var(--ease-out);
	}
	.pill-defense-ready {
		border-color: var(--color-success-600);
		background: var(--color-success-50);
		color: var(--color-success-700);
	}
	.pill-defense-ready .pill-fill {
		background: var(--color-success-600);
	}
	.spacer {
		flex: 1;
	}
	.account-slot {
		position: relative;
		display: flex;
		align-items: center;
	}
	.avatar-btn {
		display: grid;
		place-items: center;
		min-width: 44px;
		min-height: 44px;
		padding: 0;
		border: none;
		border-radius: var(--radius-full);
		background: transparent;
		cursor: pointer;
	}
	.avatar {
		display: grid;
		place-items: center;
		width: 36px;
		height: 36px;
		border-radius: var(--radius-full);
		background: var(--color-primary-soft);
		border: 2px solid var(--color-primary-200);
		color: var(--color-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-bold);
	}
	.dropdown {
		position: absolute;
		top: calc(100% + var(--space-1));
		right: 0;
		min-width: 210px;
		padding: var(--space-2);
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		box-shadow: var(--shadow-lg);
		display: flex;
		flex-direction: column;
		gap: 2px;
		z-index: 30;
	}
	.dropdown-header {
		padding: var(--space-2) var(--space-3);
		border-bottom: 1px solid var(--color-border);
		margin-bottom: var(--space-1);
	}
	.dropdown-email {
		display: block;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.dropdown-item {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		width: 100%;
		min-height: 40px;
		padding: 0 var(--space-3);
		border: none;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--color-text);
		font: inherit;
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
		text-decoration: none;
		text-align: left;
		cursor: pointer;
	}
	.dropdown-item:hover {
		background: var(--color-surface-muted);
	}
	.dropdown-item.danger {
		color: var(--color-danger-700);
	}
	.dropdown-item.danger:hover {
		background: var(--color-danger-50);
	}
	.signin-pill {
		display: inline-flex;
		align-items: center;
		min-height: 40px;
		padding: 0 var(--space-4);
		border-radius: var(--radius-full);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-decoration: none;
		white-space: nowrap;
	}
	.signin-pill:hover {
		background: var(--color-primary-100);
	}
	@media (min-width: 768px) {
		.topbar {
			padding: 0 var(--space-6);
		}
		.brand-link:not(.always-show) {
			display: none;
		}
		.progress-pill {
			margin: 0 auto;
			min-width: 220px;
			text-align: center;
		}
	}
	@media print {
		.topbar {
			display: none !important;
		}
	}
</style>
