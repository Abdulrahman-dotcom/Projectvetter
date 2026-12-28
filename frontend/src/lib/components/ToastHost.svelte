<script lang="ts">
	import Icon from '$lib/components/Icon.svelte';
	import { toast } from '$lib/stores/toast.svelte';
</script>

{#if toast.items.length > 0}
	<div class="toast-host" aria-live="polite" aria-atomic="false">
		{#each toast.items as item (item.id)}
			<div class={['toast-item', item.tone]} role="status">
				<span class="toast-icon" aria-hidden="true">
					<Icon name={item.tone === 'error' ? 'alert' : 'check'} size={16} />
				</span>
				<span class="toast-text">{item.message}</span>
				<button
					type="button"
					class="toast-close"
					aria-label="Dismiss notification"
					onclick={() => toast.dismiss(item.id)}
				>
					<span aria-hidden="true">×</span>
				</button>
			</div>
		{/each}
	</div>
{/if}

<style>
	.toast-host {
		position: fixed;
		right: var(--space-4);
		bottom: calc(var(--tabbar-height) + var(--space-4));
		z-index: 90;
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
		max-width: min(360px, calc(100vw - var(--space-8)));
		pointer-events: none;
	}
	@media (min-width: 768px) {
		.toast-host {
			bottom: var(--space-6);
			right: var(--space-6);
		}
	}
	.toast-item {
		pointer-events: auto;
		display: flex;
		align-items: center;
		gap: var(--space-2);
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		box-shadow: var(--shadow-lg);
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
		color: var(--color-text);
		animation: pv-fade-up var(--duration-base) var(--ease-out) both;
	}
	.toast-item.success {
		border-color: var(--color-success-600);
		background: var(--color-success-50);
		color: var(--color-success-700);
	}
	.toast-item.info {
		border-color: var(--color-primary-200);
		background: var(--color-primary-soft);
		color: var(--color-primary);
	}
	.toast-item.error {
		border-color: var(--color-danger-200);
		background: var(--color-danger-50);
		color: var(--color-danger-700);
	}
	.toast-icon {
		display: inline-flex;
		flex-shrink: 0;
	}
	.toast-text {
		flex: 1;
		min-width: 0;
	}
	.toast-close {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		width: 44px;
		height: 44px;
		margin: calc(var(--space-2) * -1) calc(var(--space-3) * -1) calc(var(--space-2) * -1) 0;
		border: none;
		border-radius: var(--radius-sm);
		background: transparent;
		color: inherit;
		font-size: 1.125rem;
		line-height: 1;
		cursor: pointer;
		opacity: 0.75;
		transition: opacity var(--duration-fast) var(--ease-out);
	}
	.toast-close:hover {
		opacity: 1;
	}
</style>
