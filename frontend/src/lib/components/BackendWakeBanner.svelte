<script lang="ts">
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import Icon from './Icon.svelte';

	type WakeState = 'idle' | 'waking' | 'asleep' | 'ready';

	let {
		slowThresholdMs = 1500,
		onrecovered
	}: {
		slowThresholdMs?: number;
		onrecovered?: () => void;
	} = $props();

	let wakeState = $state<WakeState>('idle');
	let retrying = $state(false);
	let hadDelay = false;

	async function ping(isManual = false) {
		if (typeof navigator !== 'undefined' && !navigator.onLine) {
			return;
		}
		if (isManual) {
			retrying = true;
			wakeState = 'waking';
		}

		const slowTimer = setTimeout(() => {
			if (wakeState !== 'ready') {
				hadDelay = true;
				wakeState = 'waking';
			}
		}, slowThresholdMs);

		try {
			await api.checkHealth(10000);
			clearTimeout(slowTimer);
			const wasDelayed = hadDelay || wakeState === 'waking' || wakeState === 'asleep';
			wakeState = 'ready';
			retrying = false;
			if (wasDelayed && onrecovered) {
				onrecovered();
			}
		} catch {
			clearTimeout(slowTimer);
			hadDelay = true;
			wakeState = 'asleep';
			retrying = false;
		}
	}

	onMount(() => {
		void ping(false);
	});
</script>

{#if wakeState === 'waking' || wakeState === 'asleep'}
	<div
		class={['wake-banner', wakeState, 'no-print']}
		role={wakeState === 'asleep' ? 'alert' : 'status'}
		aria-live="polite"
	>
		<div class="wake-copy">
			{#if wakeState === 'waking'}
				<span class="typing-dots" aria-hidden="true">
					<span></span><span></span><span></span>
				</span>
				<span>Waking up the server, one moment…</span>
			{:else}
				<Icon name="alert" size={18} />
				<span>The server is waking up or temporarily unavailable. One moment, or try again.</span>
			{/if}
		</div>
		{#if wakeState === 'asleep'}
			<button
				type="button"
				class="btn btn-secondary wake-retry"
				disabled={retrying}
				onclick={() => ping(true)}
			>
				{retrying ? 'Retrying…' : 'Retry'}
			</button>
		{/if}
	</div>
{/if}

<style>
	.wake-banner {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-3);
		padding: var(--space-2) var(--space-4);
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
		border-bottom: 1px solid var(--color-border);
		animation: pv-fade-in var(--duration-base) var(--ease-out) both;
	}
	.wake-banner.waking {
		background: var(--color-primary-soft);
		color: var(--color-primary);
	}
	.wake-banner.asleep {
		background: var(--color-warning-50);
		color: var(--color-warning-700);
	}
	.wake-copy {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		min-width: 0;
	}
	.wake-retry {
		min-height: 44px;
		padding: 0 var(--space-4);
	}
	.typing-dots {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		flex-shrink: 0;
	}
	.typing-dots span {
		width: 6px;
		height: 6px;
		border-radius: var(--radius-full);
		background: var(--color-primary);
		animation: pv-typing-dot 900ms var(--ease-out) infinite;
	}
	.typing-dots span:nth-child(2) {
		animation-delay: 140ms;
	}
	.typing-dots span:nth-child(3) {
		animation-delay: 280ms;
	}
</style>
