<script lang="ts">
	import AsyncState from '$lib/components/AsyncState.svelte';
</script>

<svelte:head><title>Home · ProjectVetter AI</title></svelte:head>

<h1>Welcome 👋</h1>
<p class="lead">Get each chapter reviewed by Dr. AI before it reaches your supervisor.</p>

<section class="card next-step" aria-labelledby="next-step-title">
	<p class="eyebrow">Your next step</p>
	<h2 id="next-step-title">Set up your project</h2>
	<p>Tell us your topic and department, then upload your first chapter. It takes about two minutes.</p>
	<a class="btn btn-primary" href="/chapters">Get started</a>
</section>

<section aria-labelledby="progress-title" class="progress">
	<h2 id="progress-title">Overall progress</h2>
	<AsyncState
		status="empty"
		emptyTitle="No chapters yet"
		emptyMessage="Your progress across all five chapters will show here once you upload."
	/>
</section>

<style>
	.lead {
		color: var(--color-text-muted);
		margin-bottom: var(--space-6);
	}
	.next-step {
		border-left: 4px solid var(--color-primary);
		margin-bottom: var(--space-8);
	}
	.eyebrow {
		margin: 0 0 var(--space-1);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		letter-spacing: 0.06em;
		text-transform: uppercase;
		color: var(--color-primary);
	}
	.progress h2 {
		font-size: var(--text-lg);
	}
</style>
