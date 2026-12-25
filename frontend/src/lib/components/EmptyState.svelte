<script lang="ts">
	import type { Snippet } from 'svelte';
	import Icon, { type IconName } from './Icon.svelte';

	let {
		title,
		message = '',
		icon = 'inbox',
		action
	}: {
		title: string;
		message?: string;
		icon?: IconName;
		action?: Snippet;
	} = $props();
</script>

<div class="card empty-card">
	<span class={['icon-badge', { 'icon-primary': icon === 'coach' }]} aria-hidden="true">
		<Icon name={icon} size={28} />
	</span>
	<h2>{title}</h2>
	{#if message}<p>{message}</p>{/if}
	{#if action}
		<div class="empty-action">{@render action()}</div>
	{/if}
</div>

<style>
	.empty-card {
		display: flex;
		flex-direction: column;
		align-items: center;
		text-align: center;
		gap: var(--space-3);
		width: 100%;
		max-width: 540px;
		margin: var(--space-6) auto;
		padding: var(--space-10) var(--space-6);
		border-radius: var(--radius-xl);
		box-shadow: var(--shadow-md);
		color: var(--color-text-muted);
	}
	.icon-badge {
		display: grid;
		place-items: center;
		width: 56px;
		height: 56px;
		border-radius: var(--radius-lg);
		background: var(--color-surface-muted);
		color: var(--color-text-muted);
	}
	.icon-primary {
		background: var(--color-primary-soft);
		color: var(--color-primary);
	}
	h2 {
		color: var(--color-text);
		font-size: var(--text-lg);
		margin: 0;
	}
	p {
		max-width: 44ch;
		margin: 0;
		font-size: var(--text-sm);
	}
	.empty-action {
		margin-top: var(--space-2);
	}
</style>
