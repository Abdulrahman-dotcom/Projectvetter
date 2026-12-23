<script lang="ts">
	import { page } from '$app/state';
	import { NAV_ITEMS, isActive } from '$lib/nav';
	import Icon from './Icon.svelte';
</script>

<aside class="sidebar">
	<a class="brand" href="/">
		<span class="logo" aria-hidden="true">PV</span>
		<span>ProjectVetter <strong>AI</strong></span>
	</a>
	<nav aria-label="Main">
		<ul>
			{#each NAV_ITEMS as item (item.href)}
				{@const active = isActive(item.href, page.url.pathname)}
				<li>
					<a href={item.href} class={{ active }} aria-current={active ? 'page' : undefined}>
						<Icon name={item.icon} size={20} />
						<span>{item.label}</span>
					</a>
				</li>
			{/each}
		</ul>
	</nav>
</aside>

<style>
	.sidebar {
		position: fixed;
		inset: 0 auto 0 0;
		width: var(--sidebar-width);
		background: var(--color-surface);
		border-right: 1px solid var(--color-border);
		padding: var(--space-6) var(--space-4);
		display: flex;
		flex-direction: column;
		gap: var(--space-8);
	}
	.brand {
		display: flex;
		align-items: center;
		gap: var(--space-3);
		padding: 0 var(--space-2);
		color: var(--color-text);
		text-decoration: none;
		font-size: var(--text-lg);
	}
	.brand strong {
		color: var(--color-primary);
	}
	.logo {
		display: grid;
		place-items: center;
		width: 36px;
		height: 36px;
		border-radius: var(--radius-md);
		background: var(--color-primary);
		color: var(--color-text-on-primary);
		font-weight: var(--weight-bold);
		font-size: var(--text-sm);
	}
	ul {
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
		margin: 0;
		padding: 0;
		list-style: none;
	}
	a:not(.brand) {
		display: flex;
		align-items: center;
		gap: var(--space-3);
		min-height: 44px;
		padding: 0 var(--space-3);
		border-radius: var(--radius-md);
		color: var(--color-neutral-700);
		text-decoration: none;
		font-weight: var(--weight-medium);
	}
	a:not(.brand):hover {
		background: var(--color-surface-muted);
	}
	a.active {
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font-weight: var(--weight-semibold);
	}
</style>
