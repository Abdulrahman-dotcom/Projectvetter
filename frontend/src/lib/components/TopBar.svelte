<script lang="ts">
	import { auth } from '$lib/stores/auth.svelte';
	import Icon from './Icon.svelte';

	let {
		readyCount = 0,
		totalChapters = 5,
		hasProject = false
	}: {
		readyCount?: number;
		totalChapters?: number;
		hasProject?: boolean;
	} = $props();

	const pct = $derived(totalChapters > 0 ? Math.round((readyCount / totalChapters) * 100) : 0);
	const initials = $derived.by(() => {
		const email = auth.session?.email ?? '';
		if (!email) return 'PV';
		return email.slice(0, 2).toUpperCase();
	});
</script>

<header class="topbar">
	<a class="mobile-brand" href="/">
		<span class="brand-icon"><Icon name="cap" size={20} /></span>
		<span class="brand-name">ProjectVetter <strong>AI</strong></span>
	</a>

	{#if hasProject}
		<a class="progress-pill" href="/submit" aria-label={`${readyCount} of ${totalChapters} chapters ready`}>
			<span class="pill-text pill-full">{readyCount} of {totalChapters} chapters ready · {pct}%</span>
			<span class="pill-text pill-compact">{readyCount}/{totalChapters} ready · {pct}%</span>
			<span class="pill-track" aria-hidden="true">
				<span class="pill-fill" style={`width: ${pct}%`}></span>
			</span>
		</a>
	{:else}
		<div class="spacer"></div>
	{/if}

	<div class="account-slot">
		{#if auth.isSignedIn}
			<a class="avatar-link" href="/profile" aria-label="Account profile">
				<span class="avatar">{initials}</span>
			</a>
		{:else}
			<a class="signin-pill" href="/login">Sign in</a>
		{/if}
	</div>
</header>

<style>
	.topbar {
		position: sticky;
		top: 0;
		z-index: 15;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-3);
		min-height: var(--topbar-height);
		padding: var(--space-2) var(--space-4);
		background: var(--color-surface);
		border-bottom: 1px solid var(--color-border);
	}
	.mobile-brand {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		color: var(--color-text);
		text-decoration: none;
		font-size: var(--text-base);
		font-weight: var(--weight-semibold);
		white-space: nowrap;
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
		gap: 4px;
		padding: 6px 12px;
		border-radius: var(--radius-full);
		background: var(--color-surface-muted);
		border: 1px solid var(--color-border);
		text-decoration: none;
		color: var(--color-text);
		min-width: 0;
	}
	.progress-pill:hover {
		border-color: var(--color-primary-200);
		background: var(--color-primary-soft);
	}
	.pill-text {
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		white-space: nowrap;
	}
	.pill-full {
		display: none;
	}
	@media (min-width: 480px) {
		.pill-full {
			display: inline;
		}
		.pill-compact {
			display: none;
		}
	}
	.pill-track {
		display: block;
		height: 4px;
		width: 100%;
		border-radius: var(--radius-full);
		background: var(--color-border);
		overflow: hidden;
	}
	.pill-fill {
		display: block;
		height: 100%;
		border-radius: var(--radius-full);
		background: var(--color-primary);
	}
	.spacer {
		flex: 1;
	}
	.account-slot {
		display: flex;
		align-items: center;
	}
	.avatar-link {
		display: grid;
		place-items: center;
		text-decoration: none;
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
	.signin-pill {
		display: inline-flex;
		align-items: center;
		min-height: 36px;
		padding: 0 var(--space-4);
		border-radius: var(--radius-full);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-decoration: none;
	}
	.signin-pill:hover {
		background: var(--color-primary-100);
	}
	@media (min-width: 768px) {
		.topbar {
			padding: var(--space-2) var(--space-8);
		}
		.mobile-brand {
			display: none;
		}
		.progress-pill {
			margin: 0 auto;
			min-width: 220px;
			text-align: center;
		}
	}
</style>
