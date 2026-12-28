<script lang="ts">
	import { page } from '$app/state';
	import type { UserEntitlements } from '$lib/api/types';
	import { NAV_ITEMS, isActive } from '$lib/nav';
	import { auth } from '$lib/stores/auth.svelte';
	import Icon from './Icon.svelte';

	let { entitlements = null }: { entitlements?: UserEntitlements | null } = $props();

	const coachUsed = $derived(entitlements?.coach_messages_used_today ?? 0);
	const coachLimit = $derived(entitlements?.coach_messages_limit_day ?? 30);
	const coachPct = $derived.by(() => {
		if (!coachLimit) return 0;
		return Math.min(100, Math.round((coachUsed / coachLimit) * 100));
	});
</script>

<aside class="sidebar">
	<a class="brand" href="/">
		<span class="logo" aria-hidden="true"><Icon name="cap" size={20} /></span>
		<span>ProjectVetter <strong>AI</strong></span>
	</a>
	<nav aria-label="Main">
		<ul>
			{#each NAV_ITEMS as item (item.href)}
				<li>
					<a
						href={item.href}
						class={{ active: isActive(item.href, page.url.pathname, item.aliases) }}
						aria-current={isActive(item.href, page.url.pathname, item.aliases) ? 'page' : undefined}
					>
						<Icon name={item.icon} size={20} />
						<span>{item.label}</span>
					</a>
				</li>
			{/each}
		</ul>
	</nav>

	{#if auth.isSignedIn}
		<div class="usage-card" aria-label="Plan usage">
			<div class="usage-head">
				<span class="plan-label">{entitlements?.active_plan_name ?? 'Free Launch'}</span>
				<span class="usage-count">{coachUsed}/{coachLimit}</span>
			</div>
			<p class="usage-sub">Dr. AI messages today</p>
			<div
				class="usage-bar"
				role="progressbar"
				aria-label="Dr. AI messages used today"
				aria-valuemin={0}
				aria-valuemax={coachLimit}
				aria-valuenow={coachUsed}
			>
				<span style={`width: ${coachPct}%`}></span>
			</div>
			{#if entitlements?.payments_enabled}
				<a class="usage-link" href="/plans">Manage plan</a>
			{/if}
		</div>
	{/if}
</aside>

<style>
	.sidebar {
		position: sticky;
		top: 0;
		height: 100dvh;
		width: 100%;
		overflow-y: auto;
		background: var(--color-surface);
		border: 0;
		border-right: 1px solid var(--color-border);
		padding: var(--space-5) var(--space-3);
		display: flex;
		flex-direction: column;
		gap: var(--space-6);
	}
	@media (min-width: 1024px) {
		.sidebar {
			padding: var(--space-5) var(--space-4);
		}
	}
	.brand {
		display: flex;
		align-items: center;
		gap: var(--space-3);
		padding: var(--space-1) var(--space-2);
		color: var(--color-text);
		text-decoration: none;
		font-size: var(--text-lg);
		font-weight: var(--weight-semibold);
		letter-spacing: -0.02em;
	}
	.brand strong {
		color: var(--color-primary);
	}
	.logo {
		display: grid;
		place-items: center;
		width: 36px;
		height: 36px;
		border-radius: var(--radius-md);
		background: var(--color-primary-soft);
		color: var(--color-primary);
	}
	ul {
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
		margin: 0;
		padding: 0;
		list-style: none;
	}
	a:not(.brand):not(.usage-link) {
		display: flex;
		align-items: center;
		gap: var(--space-3);
		min-height: 44px;
		padding: 0 var(--space-3);
		border-radius: var(--radius-md);
		color: var(--color-neutral-700);
		text-decoration: none;
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
		transition:
			background var(--duration-fast),
			color var(--duration-fast);
	}
	a:not(.brand):not(.usage-link):hover {
		background: var(--color-surface-muted);
	}
	a.active {
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font-weight: var(--weight-semibold);
	}
	.usage-card {
		margin-top: auto;
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-bg);
		border: 1px solid var(--color-border);
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.usage-head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-2);
		font-size: var(--text-xs);
	}
	.plan-label {
		font-weight: var(--weight-semibold);
		color: var(--color-text);
	}
	.usage-count {
		font-weight: var(--weight-semibold);
		color: var(--color-primary);
	}
	.usage-sub {
		margin: 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.usage-bar {
		height: 5px;
		border-radius: var(--radius-full);
		background: var(--color-border);
		overflow: hidden;
	}
	.usage-bar span {
		display: block;
		height: 100%;
		border-radius: var(--radius-full);
		background: var(--color-primary);
		transition: width var(--duration-slow) var(--ease-out);
	}
	.usage-link {
		margin-top: 2px;
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-decoration: none;
	}
	.usage-link:hover {
		text-decoration: underline;
	}
</style>
