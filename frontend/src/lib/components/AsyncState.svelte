<script lang="ts" module>
	export type AsyncStatus = 'loading' | 'empty' | 'error' | 'ready';
</script>

<script lang="ts">
	import type { Snippet } from 'svelte';
	import EmptyState from './EmptyState.svelte';
	import Icon, { type IconName } from './Icon.svelte';

	let {
		status,
		emptyTitle = 'Nothing here yet',
		emptyMessage = '',
		emptyIcon = 'inbox',
		boxed = true,
		errorMessage = 'Something went wrong on our side. Your work is safe. Please try again.',
		slowAfterMs = 8000,
		onretry,
		emptyAction,
		children
	}: {
		status: AsyncStatus;
		emptyTitle?: string;
		emptyMessage?: string;
		emptyIcon?: IconName;
		boxed?: boolean;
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
	<div class="state loading-state" role="status" aria-live="polite" aria-busy="true">
		<div class="skeleton" aria-hidden="true">
			<span class="sk-title"></span>
			<span class="sk-card"></span>
			<span class="sk-line"></span>
			<span class="sk-line short"></span>
		</div>
		<span class="visually-hidden">Loading…</span>
		{#if slow}
			<p class="hint">
				This is taking longer than usual. Your network may be slow, so please hold on.
			</p>
		{/if}
	</div>
{:else if status === 'error'}
	<div class={['state', 'error', { 'card boxed': boxed }]} role="alert">
		<Icon name="alert" size={32} />
		<p>{errorMessage}</p>
		{#if onretry}
			<button type="button" class="btn btn-secondary" onclick={onretry}>Try again</button>
		{/if}
	</div>
{:else if status === 'empty'}
	<EmptyState title={emptyTitle} message={emptyMessage} icon={emptyIcon} action={emptyAction} />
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
	.boxed {
		max-width: 540px;
		margin: var(--space-6) auto;
		padding: var(--space-10) var(--space-6);
		border-radius: var(--radius-xl);
		box-shadow: var(--shadow-md);
	}
	.state p {
		max-width: 42ch;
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
		max-width: 560px;
	}
	.skeleton span {
		display: block;
		border-radius: var(--radius-md);
		background: var(--color-surface-muted);
		animation: pulse 1.2s ease-in-out infinite;
	}
	.skeleton .sk-title {
		height: 24px;
		width: 48%;
		margin: 0 auto;
	}
	.skeleton .sk-card {
		height: 112px;
		width: 100%;
		border-radius: var(--radius-lg);
	}
	.skeleton .sk-line {
		height: 16px;
		width: 100%;
	}
	.skeleton .short {
		width: 64%;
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
