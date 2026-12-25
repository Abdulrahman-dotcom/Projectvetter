<script lang="ts">
	import type { Snippet } from 'svelte';
	import FlowHeader from './FlowHeader.svelte';

	let {
		title,
		step,
		totalSteps,
		backHref,
		children
	}: {
		title: string;
		step?: number;
		totalSteps?: number;
		backHref: string;
		children: Snippet;
	} = $props();
</script>

<div class="form-shell">
	<FlowHeader {title} {step} {totalSteps} {backHref} />
	{@render children()}
</div>

<style>
	.form-shell {
		width: 100%;
		max-width: 48rem; /* max-w-3xl (768px) */
		margin: 0 auto;
		padding: 0 var(--space-4);
	}
	@media (min-width: 768px) {
		.form-shell {
			padding: 0 var(--space-6);
		}
	}
</style>
