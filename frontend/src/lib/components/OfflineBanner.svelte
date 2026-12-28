<script lang="ts">
	import { onMount } from 'svelte';
	import Icon from './Icon.svelte';

	type NetworkInfo = {
		effectiveType?: string;
		addEventListener?: (type: string, listener: () => void) => void;
		removeEventListener?: (type: string, listener: () => void) => void;
	};

	let online = $state(true);
	let slowNetwork = $state(false);

	function refreshNetworkState() {
		online = navigator.onLine;
		const conn = (navigator as Navigator & { connection?: NetworkInfo }).connection;
		slowNetwork = Boolean(
			conn?.effectiveType && (conn.effectiveType === 'slow-2g' || conn.effectiveType === '2g')
		);
	}

	function handleRetry() {
		refreshNetworkState();
		if (navigator.onLine) {
			window.location.reload();
		}
	}

	onMount(() => {
		refreshNetworkState();
		const conn = (navigator as Navigator & { connection?: NetworkInfo }).connection;
		window.addEventListener('online', refreshNetworkState);
		window.addEventListener('offline', refreshNetworkState);
		conn?.addEventListener?.('change', refreshNetworkState);
		return () => {
			window.removeEventListener('online', refreshNetworkState);
			window.removeEventListener('offline', refreshNetworkState);
			conn?.removeEventListener?.('change', refreshNetworkState);
		};
	});
</script>

{#if !online}
	<div class="offline" role="status" aria-live="polite">
		<div class="offline-copy">
			<Icon name="wifi-off" size={18} />
			<span>You're offline. Your work is safe; reconnect and retry to sync.</span>
		</div>
		<button type="button" class="retry-btn" onclick={handleRetry}>Retry</button>
	</div>
{:else if slowNetwork}
	<div class="offline" role="status" aria-live="polite">
		<div class="offline-copy">
			<Icon name="alert" size={18} />
			<span>Slow mobile connection detected — uploads and reviews may take a little longer.</span>
		</div>
	</div>
{/if}

<style>
	.offline {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-2) var(--space-3);
		padding: var(--space-2) var(--space-4);
		background: var(--color-warning-50);
		color: var(--color-warning-700);
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
	}
	.offline-copy {
		display: flex;
		align-items: center;
		gap: var(--space-2);
	}
	.retry-btn {
		min-height: 44px;
		min-width: 44px;
		padding: 0 var(--space-3);
		border-radius: var(--radius-md);
		border: 1px solid var(--color-warning-700);
		background: transparent;
		color: var(--color-warning-700);
		font-size: var(--text-sm);
		font-weight: var(--weight-semibold);
		cursor: pointer;
	}
	.retry-btn:hover {
		background: var(--color-surface);
	}
</style>
