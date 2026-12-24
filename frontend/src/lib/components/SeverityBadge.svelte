<script lang="ts">
	import type { IssueSeverity } from '$lib/api/types';

	let { severity }: { severity: IssueSeverity } = $props();

	const labels: Record<IssueSeverity, string> = {
		critical: 'Critical',
		major: 'Major',
		minor: 'Minor'
	};
</script>

<span class={['sev', severity]}>{labels[severity]}</span>

<style>
	.sev {
		display: inline-flex;
		align-items: center;
		padding: var(--space-1) var(--space-2);
		border-radius: var(--radius-sm);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}
	.critical {
		background: var(--color-severity-critical-bg);
		color: var(--color-severity-critical);
	}
	.major {
		background: var(--color-severity-major-bg);
		color: var(--color-severity-major);
	}
	.minor {
		background: var(--color-severity-minor-bg);
		color: var(--color-severity-minor);
	}
</style>
