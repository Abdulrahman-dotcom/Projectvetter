<script lang="ts">
	import { onMount } from 'svelte';
	import Icon from './Icon.svelte';

	const DISMISS_KEY = 'pv_launch_banner_dismissed';

	let {
		paymentsEnabled,
		freePeriodEndsAt,
		now = new Date()
	}: {
		paymentsEnabled: boolean;
		freePeriodEndsAt: string | null;
		now?: Date;
	} = $props();

	let dismissed = $state(false);

	onMount(() => {
		try {
			dismissed = window.sessionStorage.getItem(DISMISS_KEY) === '1';
		} catch {
			dismissed = false;
		}
	});

	function handleDismiss() {
		dismissed = true;
		try {
			window.sessionStorage.setItem(DISMISS_KEY, '1');
		} catch {
			// Ignore storage errors in restricted contexts.
		}
	}

	const endDate = $derived(freePeriodEndsAt ? new Date(freePeriodEndsAt) : null);
	const inLaunch = $derived(!paymentsEnabled || (endDate !== null && now < endDate));
	const daysLeft = $derived.by(() => {
		if (!endDate) return null;
		const diff = endDate.getTime() - now.getTime();
		if (diff <= 0) return 0;
		return Math.ceil(diff / (1000 * 60 * 60 * 24));
	});
	const formattedDate = $derived.by(() => {
		if (!endDate) return '';
		try {
			return new Intl.DateTimeFormat('en-NG', {
				day: 'numeric',
				month: 'short',
				year: 'numeric'
			}).format(endDate);
		} catch {
			return freePeriodEndsAt ?? '';
		}
	});
</script>

{#if inLaunch && !dismissed}
	<div class="launch-banner" role="status">
		<span class="banner-copy">
			{#if endDate && daysLeft !== null && daysLeft <= 14}
				<strong>Free launch access ends in {daysLeft} {daysLeft === 1 ? 'day' : 'days'}</strong> (until {formattedDate}).
			{:else if endDate}
				<strong>Free launch access</strong> until {formattedDate} — all vetting features unlocked.
			{:else}
				<strong>Free launch access</strong> — full chapter vetting &amp; Dr. AI unlocked within fair-use limits.
			{/if}
		</span>
		<button
			type="button"
			class="dismiss-btn"
			aria-label="Dismiss launch banner"
			onclick={handleDismiss}
		>
			<Icon name="close" size={16} />
		</button>
	</div>
{/if}

<style>
	.launch-banner {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: var(--space-2);
		padding: var(--space-2) var(--space-4);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		border-bottom: 1px solid var(--color-primary-100);
		font-size: var(--text-xs);
		line-height: 1.45;
		text-align: center;
	}
	.banner-copy {
		flex: 1;
		min-width: 0;
		overflow-wrap: break-word;
	}
	.dismiss-btn {
		flex-shrink: 0;
		display: grid;
		place-items: center;
		width: 44px;
		height: 44px;
		margin: calc(var(--space-2) * -1) calc(var(--space-2) * -1) calc(var(--space-2) * -1) 0;
		border: none;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--color-primary);
		cursor: pointer;
		transition: background-color var(--duration-fast) var(--ease-out);
	}
	.dismiss-btn:hover {
		background: var(--color-primary-100);
	}
	@media print {
		.launch-banner {
			display: none !important;
		}
	}
</style>
