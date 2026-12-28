<script lang="ts">
	import FlowHeader from '$lib/components/FlowHeader.svelte';
</script>

<svelte:head><title>Terms of Use · ProjectVetter AI</title></svelte:head>

<div class="legal-wrap">
	<FlowHeader title="Terms of Use" backHref="/login" />
	<article class="card legal-card">
		<p class="draft-note">
			Draft notice: Full plain-English Terms of Use (including Nigeria Data Protection Act 2023
			review notes) will be finalised in Phase 7 before public launch.
		</p>
		<h2>Using ProjectVetter AI</h2>
		<p>
			ProjectVetter AI is an academic coaching and pre-supervision tool. Dr. AI reviews your
			chapters and suggests improvements — it does not write your project for you and does not
			guarantee a grade or supervisor approval.
		</p>
		<h2>Your account &amp; content</h2>
		<p>
			You retain full ownership of the chapters you upload. Do not upload files you do not have
			permission to share. You may export or permanently delete your account and files anytime from
			the Account page.
		</p>
	</article>
</div>

<style>
	.legal-wrap {
		max-width: 48rem;
		margin: 0 auto;
	}
	.legal-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.draft-note {
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font-size: var(--text-sm);
	}
</style>
