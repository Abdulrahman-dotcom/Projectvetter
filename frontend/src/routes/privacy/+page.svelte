<script lang="ts">
	import FlowHeader from '$lib/components/FlowHeader.svelte';
</script>

<svelte:head><title>Privacy Policy · ProjectVetter AI</title></svelte:head>

<div class="legal-wrap">
	<FlowHeader title="Privacy Policy" backHref="/login" />
	<article class="card legal-card">
		<p class="draft-note">
			Draft notice: Full plain-English Privacy Policy (including Nigeria Data Protection Act 2023
			review notes) will be finalised in Phase 7 before public launch.
		</p>
		<h2>What we collect</h2>
		<p>
			We store your username, email address, optional name, project details, uploaded chapters, and
			review notes strictly to provide ProjectVetter AI features to your account.
		</p>
		<h2>Your control</h2>
		<p>
			Your chapters are stored in private per-user storage and are never shared with other users.
			You can export your data or permanently delete your account and uploaded files anytime from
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
