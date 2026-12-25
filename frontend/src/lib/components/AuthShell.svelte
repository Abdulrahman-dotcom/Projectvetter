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

<div class="auth-shell">
	<FlowHeader {title} {step} {totalSteps} {backHref} />
	{@render children()}
</div>

<style>
	.auth-shell {
		width: 100%;
		max-width: 28rem; /* max-w-md (448px) */
		margin: 0 auto;
		padding: 0 var(--space-4);
	}
	@media (min-width: 768px) {
		.auth-shell {
			padding: 0 var(--space-6);
		}
	}
</style>
