<script lang="ts">
	import { onMount } from 'svelte';
	import Icon from './Icon.svelte';

	let online = $state(true);

	onMount(() => {
		online = navigator.onLine;
		const up = () => (online = true);
		const down = () => (online = false);
		window.addEventListener('online', up);
		window.addEventListener('offline', down);
		return () => {
			window.removeEventListener('online', up);
			window.removeEventListener('offline', down);
		};
	});
</script>

{#if !online}
	<div class="offline" role="status">
		<Icon name="wifi-off" size={18} />
		<span>You're offline. Your work is safe; we'll reconnect when your network is back.</span>
	</div>
{/if}

<style>
	.offline {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		padding: var(--space-2) var(--space-4);
		background: var(--color-warning-50);
		color: var(--color-warning-700);
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
	}
</style>
