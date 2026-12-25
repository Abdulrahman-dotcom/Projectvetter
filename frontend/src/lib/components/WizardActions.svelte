<script lang="ts">
	let {
		backLabel = 'Back',
		backHref,
		onback,
		primaryLabel,
		primaryDisabled = false
	}: {
		backLabel?: string;
		backHref?: string;
		onback?: () => void;
		primaryLabel: string;
		primaryDisabled?: boolean;
	} = $props();
</script>

<div class="wizard-actions">
	{#if backHref}
		<a class="btn btn-secondary wizard-btn" href={backHref}>{backLabel}</a>
	{:else if onback}
		<button type="button" class="btn btn-secondary wizard-btn" onclick={onback}>{backLabel}</button>
	{/if}
	<button type="submit" class="btn btn-primary wizard-btn" disabled={primaryDisabled}>
		{primaryLabel}
	</button>
</div>

<style>
	/* Mobile (< 640px): stacked full-width with primary Continue on top. */
	.wizard-actions {
		display: flex;
		flex-direction: column-reverse;
		align-items: stretch;
		gap: var(--space-3);
		padding-top: var(--space-5);
		border-top: 1px solid var(--color-border);
	}
	.wizard-btn {
		width: 100%;
	}
	/* Desktop (>= 640px): centered, equal ~224px width, Back on left, Continue on right. */
	@media (min-width: 640px) {
		.wizard-actions {
			flex-direction: row;
			justify-content: center;
			align-items: center;
			gap: var(--space-4);
		}
		.wizard-btn {
			width: 224px;
			max-width: 100%;
		}
	}
</style>
