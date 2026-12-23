<script lang="ts">
	import Icon from './Icon.svelte';

	let {
		title,
		step,
		totalSteps,
		backHref
	}: { title: string; step?: number; totalSteps?: number; backHref: string } = $props();

	const showSteps = $derived(step !== undefined && totalSteps !== undefined && totalSteps > 1);
</script>

<header class="flow-header">
	<a class="back" href={backHref} aria-label="Go back">
		<Icon name="back" />
	</a>
	<div class="titles">
		<h1>{title}</h1>
		{#if showSteps}
			<p class="step-label">Step {step} of {totalSteps}</p>
		{/if}
	</div>
</header>
{#if showSteps}
	<div
		class="steps"
		role="progressbar"
		aria-label="Progress"
		aria-valuemin={1}
		aria-valuemax={totalSteps}
		aria-valuenow={step}
	>
		{#each Array.from({ length: totalSteps ?? 0 }, (_, i) => i + 1) as n (n)}
			<span class={['dot', { done: n <= (step ?? 0) }]}></span>
		{/each}
	</div>
{/if}

<style>
	.flow-header {
		display: flex;
		align-items: center;
		gap: var(--space-3);
		margin-bottom: var(--space-3);
	}
	.back {
		display: grid;
		place-items: center;
		width: 44px;
		height: 44px;
		border-radius: var(--radius-full);
		color: var(--color-text);
	}
	.back:hover {
		background: var(--color-surface-muted);
	}
	h1 {
		font-size: var(--text-xl);
		margin: 0;
	}
	.step-label {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.steps {
		display: flex;
		gap: var(--space-2);
		margin-bottom: var(--space-6);
	}
	.dot {
		flex: 1;
		height: 4px;
		border-radius: var(--radius-full);
		background: var(--color-border);
	}
	.dot.done {
		background: var(--color-primary);
	}
</style>
