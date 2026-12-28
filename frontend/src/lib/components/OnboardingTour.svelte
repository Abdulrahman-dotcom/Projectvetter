<script lang="ts">
	import { onMount } from 'svelte';

	const STORAGE_KEY = 'pv_onboarding_done_v1';

	const TOUR_STEPS = [
		{
			title: '1. Set up your 5 chapters',
			body: 'Add your project topic, school, and department (or click "Try with a sample chapter" to explore right away).'
		},
		{
			title: '2. Upload Word (.docx) or PDF drafts',
			body: 'Upload each chapter as you write. You can upload new versions anytime and compare your progress.'
		},
		{
			title: '3. Fix Dr. AI notes & citations',
			body: 'Work through critical and major notes first. Remember: Dr. AI guides your revisions, it never writes your project for you.'
		},
		{
			title: '4. Export your Defense Prep pack',
			body: 'Once all 5 chapters are ready with zero open notes, download your slides outline (.pptx), mock panel questions, and readiness report.'
		}
	];

	let visible = $state(false);
	let stepIndex = $state(0);

	const current = $derived(TOUR_STEPS[stepIndex]);

	onMount(() => {
		try {
			if (!localStorage.getItem(STORAGE_KEY)) {
				visible = true;
			}
		} catch {
			visible = false;
		}
	});

	function finish() {
		visible = false;
		try {
			localStorage.setItem(STORAGE_KEY, '1');
		} catch {
			// ignore storage restrictions
		}
	}

	function next() {
		if (stepIndex < TOUR_STEPS.length - 1) {
			stepIndex += 1;
		} else {
			finish();
		}
	}

	function prev() {
		if (stepIndex > 0) stepIndex -= 1;
	}
</script>

{#if visible}
	<section class="card tour-card" aria-label="Quick start guide">
		<div class="tour-head">
			<span class="tour-badge">Quick guide · Step {stepIndex + 1} of {TOUR_STEPS.length}</span>
			<button type="button" class="tour-skip" onclick={finish}>Skip guide</button>
		</div>
		<h2>{current.title}</h2>
		<p>{current.body}</p>
		<div class="tour-actions">
			{#if stepIndex > 0}
				<button type="button" class="btn btn-secondary" onclick={prev}>Back</button>
			{/if}
			<button type="button" class="btn btn-primary" onclick={next}>
				{stepIndex === TOUR_STEPS.length - 1 ? 'Got it' : 'Next'}
			</button>
		</div>
	</section>
{/if}

<style>
	.tour-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		border-left: 4px solid var(--color-primary);
		background: var(--color-primary-soft);
	}
	.tour-head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-2);
	}
	.tour-badge {
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		color: var(--color-primary);
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}
	.tour-skip {
		min-height: 44px;
		padding: 0 var(--space-2);
		border: 0;
		background: transparent;
		color: var(--color-text-muted);
		font-size: var(--text-xs);
		text-decoration: underline;
		cursor: pointer;
	}
	h2 {
		margin: 0;
		font-size: var(--text-base);
		color: var(--color-text);
	}
	p {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
		line-height: 1.55;
	}
	.tour-actions {
		display: flex;
		gap: var(--space-2);
		justify-content: flex-end;
	}
</style>
