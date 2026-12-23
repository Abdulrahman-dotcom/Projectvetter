<script lang="ts">
	import { page } from '$app/state';
	import { NAV_ITEMS, isActive } from '$lib/nav';
	import Icon from './Icon.svelte';
</script>

<nav class="tabbar" aria-label="Main">
	<ul>
		{#each NAV_ITEMS as item (item.href)}
			{@const active = isActive(item.href, page.url.pathname)}
			<li>
				<a href={item.href} class={{ active }} aria-current={active ? 'page' : undefined}>
					<Icon name={item.icon} size={22} />
					<span>{item.label}</span>
				</a>
			</li>
		{/each}
	</ul>
</nav>

<style>
	.tabbar {
		position: fixed;
		inset: auto 0 0 0;
		z-index: 20;
		background: var(--color-surface);
		border-top: 1px solid var(--color-border);
		padding-bottom: env(safe-area-inset-bottom);
		box-shadow: var(--shadow-md);
	}
	ul {
		display: grid;
		grid-template-columns: repeat(5, 1fr);
		margin: 0;
		padding: 0;
		list-style: none;
		height: var(--tabbar-height);
	}
	a {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 2px;
		height: 100%;
		color: var(--color-text-muted);
		text-decoration: none;
		font-size: var(--text-xs);
		font-weight: var(--weight-medium);
	}
	a.active {
		color: var(--color-primary);
		font-weight: var(--weight-semibold);
	}
	a.active :global(svg) {
		stroke-width: 2.2;
	}
</style>
