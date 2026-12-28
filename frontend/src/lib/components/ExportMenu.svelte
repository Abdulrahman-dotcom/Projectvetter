<script lang="ts">
	import { trackEvent } from '$lib/analytics';
	import { api } from '$lib/api/client';
	import { toast } from '$lib/stores/toast.svelte';
	import Icon from './Icon.svelte';

	export interface ExportOption {
		id: string;
		label: string;
		hint?: string;
		path?: string;
		fallbackFilename?: string;
		action?: 'print';
	}

	let {
		options,
		label = 'Export',
		variant = 'secondary'
	}: {
		options: ExportOption[];
		label?: string;
		variant?: 'primary' | 'secondary';
	} = $props();

	let open = $state(false);
	let busyId = $state<string | null>(null);
	let wrapEl: HTMLDivElement | undefined = $state();

	function handleWindowClick(event: MouseEvent) {
		if (open && wrapEl && !wrapEl.contains(event.target as Node)) {
			open = false;
		}
	}

	function handleWindowKeydown(event: KeyboardEvent) {
		if (open && event.key === 'Escape') {
			open = false;
		}
	}

	async function runOption(opt: ExportOption) {
		open = false;
		if (opt.action === 'print') {
			if (typeof window !== 'undefined') window.print();
			return;
		}
		if (!opt.path) return;
		busyId = opt.id;
		try {
			const filename = await api.downloadExport(
				opt.path,
				opt.fallbackFilename ?? `ProjectVetter_export_${opt.id}`
			);
			trackEvent('export_downloaded', { export_format: opt.id });
			toast.show(`Downloaded ${filename}`, 'success');
		} catch (err) {
			toast.show(
				err instanceof Error ? err.message : 'Could not export right now. Please try again.',
				'error'
			);
		} finally {
			busyId = null;
		}
	}
</script>

<svelte:window onclick={handleWindowClick} onkeydown={handleWindowKeydown} />

<div class="export-wrap no-print" bind:this={wrapEl}>
	<button
		type="button"
		class={['btn', variant === 'primary' ? 'btn-primary' : 'btn-secondary']}
		aria-haspopup="menu"
		aria-expanded={open}
		disabled={busyId !== null}
		onclick={() => (open = !open)}
	>
		<Icon name="download" size={16} />
		<span>{busyId ? 'Exporting…' : label}</span>
	</button>

	{#if open}
		<div class="export-menu" role="menu" aria-label={label}>
			{#each options as opt (opt.id)}
				<button
					type="button"
					class="export-item"
					role="menuitem"
					onclick={() => runOption(opt)}
				>
					<span class="item-label">{opt.label}</span>
					{#if opt.hint}
						<span class="item-hint">{opt.hint}</span>
					{/if}
				</button>
			{/each}
		</div>
	{/if}
</div>

<style>
	.export-wrap {
		position: relative;
		display: inline-flex;
	}
	.export-menu {
		position: absolute;
		top: calc(100% + var(--space-1));
		right: 0;
		z-index: 40;
		min-width: 248px;
		max-width: min(300px, calc(100vw - var(--space-8)));
		padding: var(--space-2);
		border-radius: var(--radius-md);
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		box-shadow: var(--shadow-lg);
		display: flex;
		flex-direction: column;
		gap: 2px;
		animation: pv-fade-in var(--duration-fast) var(--ease-out) both;
	}
	.export-item {
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: 2px;
		width: 100%;
		min-height: 44px;
		padding: var(--space-2) var(--space-3);
		border: none;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--color-text);
		font: inherit;
		text-align: left;
		cursor: pointer;
		transition: background-color var(--duration-fast) var(--ease-out);
	}
	.export-item:hover {
		background: var(--color-primary-soft);
		color: var(--color-primary);
	}
	.item-label {
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
	}
	.item-hint {
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
</style>
