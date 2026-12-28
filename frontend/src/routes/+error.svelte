<script lang="ts">
	import { page } from '$app/state';
	import Icon from '$lib/components/Icon.svelte';

	const isNotFound = $derived(page.status === 404);

	function handleReload() {
		if (typeof window !== 'undefined') {
			window.location.reload();
		}
	}
</script>

<svelte:head>
	<title>{isNotFound ? 'Page not found' : 'Something went wrong'} · ProjectVetter AI</title>
</svelte:head>

<section class="error-wrap" role="alert" aria-live="polite">
	<div class="card error-card">
		<div class="error-icon" aria-hidden="true">
			<Icon name={isNotFound ? 'inbox' : 'alert'} size={28} />
		</div>
		<p class="error-code">{isNotFound ? '404 · Page not found' : `Error ${page.status || 500}`}</p>
		<h1>
			{isNotFound ? "We couldn't find that page" : "Something went wrong, we've been notified"}
		</h1>
		<p class="error-desc">
			{#if isNotFound}
				The link may be outdated or mistyped. Your project and chapters are still safe.
			{:else}
				An unexpected error happened while loading this screen. Try reloading — if it keeps
				happening, check your connection and try again shortly.
			{/if}
		</p>
		<div class="error-actions">
			{#if !isNotFound}
				<button type="button" class="btn btn-primary" onclick={handleReload}>
					<span>Reload page</span>
				</button>
			{/if}
			<a class={['btn', isNotFound ? 'btn-primary' : 'btn-secondary']} href="/">
				<span>Back to Overview</span>
			</a>
			{#if isNotFound}
				<a class="btn btn-secondary" href="/chapters">
					<span>View Chapters</span>
				</a>
			{/if}
		</div>
	</div>
</section>

<style>
	.error-wrap {
		max-width: 34rem;
		margin: var(--space-8) auto;
	}
	.error-card {
		text-align: center;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: var(--space-3);
		padding: var(--space-8) var(--space-6);
	}
	.error-icon {
		width: 56px;
		height: 56px;
		border-radius: var(--radius-pill);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		display: inline-flex;
		align-items: center;
		justify-content: center;
	}
	.error-code {
		margin: 0;
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		letter-spacing: 0.06em;
		text-transform: uppercase;
		color: var(--color-primary);
	}
	h1 {
		margin: 0;
		font-size: var(--text-2xl);
		line-height: 1.25;
	}
	.error-desc {
		margin: 0;
		color: var(--color-text-muted);
		max-width: 28rem;
		line-height: 1.55;
	}
	.error-actions {
		margin-top: var(--space-2);
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: var(--space-3);
	}
</style>
