<script lang="ts">
	import { page } from '$app/state';
	import { NAV_ITEMS, isActive } from '$lib/nav';
	import Icon from './Icon.svelte';
</script>

<nav class="tabbar" aria-label="Main">
	<ul>
		{#each NAV_ITEMS as item (item.href)}
			<li>
				<a
					href={item.href}
					class={{ active: isActive(item.href, page.url.pathname, item.aliases) }}
					aria-current={isActive(item.href, page.url.pathname, item.aliases) ? 'page' : undefined}
				>
					<Icon name={item.icon} size={20} />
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
		grid-template-columns: repeat(5, minmax(0, 1fr));
		margin: 0;
		padding: 0;
		list-style: none;
		min-height: var(--tabbar-height);
	}
	li {
		min-width: 0;
	}
	a {
		display: flex;
		flex-direction: column;
		align-items: center;
		justify-content: center;
		gap: 3px;
		min-height: 44px;
		height: 100%;
		padding: 6px 2px;
		color: var(--color-text-muted);
		text-decoration: none;
		font-size: 0.6875rem;
		line-height: 1.15;
		font-weight: var(--weight-medium);
		text-align: center;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	a.active {
		color: var(--color-primary);
		font-weight: var(--weight-semibold);
	}
	a.active :global(svg) {
		stroke-width: 2.2;
	}
</style>
