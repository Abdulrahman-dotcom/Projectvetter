<script lang="ts" module>
	export type AsyncStatus = 'loading' | 'empty' | 'error' | 'ready';
</script>

<script lang="ts">
	import type { Snippet } from 'svelte';
	import Icon from './Icon.svelte';

	let {
		status,
		emptyTitle = 'Nothing here yet',
		emptyMessage = '',
		errorMessage = "Something went wrong on our side. Your work is safe. Please try again.",
		slowAfterMs = 8000,
		onretry,
		emptyAction,
		children
	}: {
		status: AsyncStatus;
		emptyTitle?: string;
		emptyMessage?: string;
		errorMessage?: string;
		slowAfterMs?: number;
		onretry?: () => void;
		emptyAction?: Snippet;
		children?: Snippet;
	} = $props();

	let slow = $state(false);

	$effect(() => {
		slow = false;
		if (status !== 'loading') return;
		const t = setTimeout(() => (slow = true), slowAfterMs);
		return () => clearTimeout(t);
	});
</script>

{#if status === 'loading'}
	<div class="state" role="status" aria-live="polite" aria-busy="true">
		<div class="skeleton" aria-hidden="true">
			<span></span><span></span><span class="short"></span>
		</div>
		<span class="visually-hidden">Loading…</span>
		{#if slow}
			<p class="hint">This is taking longer than usual. Your network may be slow, so please hold on.</p>
		{/if}
	</div>
{:else if status === 'error'}
	<div class="state error" role="alert">
		<Icon name="alert" size={32} />
		<p>{errorMessage}</p>
		{#if onretry}
			<button type="button" class="btn btn-secondary" onclick={onretry}>Try again</button>
		{/if}
	</div>
{:else if status === 'empty'}
	<div class="state empty">
		<Icon name="inbox" size={32} />
		<h2>{emptyTitle}</h2>
		{#if emptyMessage}<p>{emptyMessage}</p>{/if}
		{#if emptyAction}{@render emptyAction()}{/if}
	</div>
{:else if children}
	{@render children()}
{/if}

<style>
	.state {
		display: flex;
		flex-direction: column;
		align-items: center;
		text-align: center;
		gap: var(--space-3);
		padding: var(--space-8) var(--space-4);
		color: var(--color-text-muted);
	}
	.state h2 {
		color: var(--color-text);
		font-size: var(--text-lg);
		margin: 0;
	}
	.state p {
		max-width: 36ch;
		margin: 0;
	}
	.error {
		color: var(--color-danger-700);
	}
	.error p {
		color: var(--color-text);
	}
	.skeleton {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		width: 100%;
		max-width: 420px;
	}
	.skeleton span {
		height: 16px;
		border-radius: var(--radius-sm);
		background: var(--color-surface-muted);
		animation: pulse 1.4s ease-in-out infinite;
	}
	.skeleton .short {
		width: 60%;
	}
	.hint {
		font-size: var(--text-sm);
	}
	@keyframes pulse {
		50% {
			opacity: 0.5;
		}
	}
</style>
