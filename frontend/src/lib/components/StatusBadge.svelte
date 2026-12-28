<script lang="ts">
	import type { ChapterStatus } from '$lib/api/types';
	import { STATUS_LABELS } from '$lib/copy';

	let { status }: { status: ChapterStatus } = $props();
</script>

<span class={['badge', status]}>{STATUS_LABELS[status]}</span>

<style>
	.badge {
		display: inline-flex;
		align-items: center;
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		white-space: nowrap;
		transition:
			background-color var(--duration-base) var(--ease-out),
			color var(--duration-base) var(--ease-out),
			transform var(--duration-base) var(--ease-out);
	}
	.not_started {
		background: var(--color-surface-muted);
		color: var(--color-neutral-700);
	}
	.uploaded,
	.vetting {
		background: var(--color-primary-soft);
		color: var(--color-primary);
	}
	.needs_fixes {
		background: var(--color-warning-50);
		color: var(--color-warning-700);
	}
	.ready {
		background: var(--color-success-50);
		color: var(--color-success-700);
		animation: pv-pulse-ready 360ms var(--ease-out) 1;
	}
</style>
