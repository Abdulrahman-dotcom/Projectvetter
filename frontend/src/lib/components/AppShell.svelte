<script lang="ts">
	import type { Snippet } from 'svelte';
	import BottomTabBar from './BottomTabBar.svelte';
	import OfflineBanner from './OfflineBanner.svelte';
	import Sidebar from './Sidebar.svelte';

	let { children }: { children: Snippet } = $props();
</script>

<a class="skip-link" href="#main">Skip to content</a>

<div class="shell">
	<div class="sidebar-slot"><Sidebar /></div>
	<div class="main-col">
		<OfflineBanner />
		<main id="main" tabindex="-1">
			{@render children()}
		</main>
	</div>
	<div class="tabbar-slot"><BottomTabBar /></div>
</div>

<style>
	.skip-link {
		position: absolute;
		left: var(--space-4);
		top: -100px;
		z-index: 100;
		padding: var(--space-2) var(--space-4);
		background: var(--color-primary);
		color: var(--color-text-on-primary);
		border-radius: var(--radius-md);
	}
	.skip-link:focus {
		top: var(--space-4);
	}
	main {
		max-width: var(--content-max);
		margin: 0 auto;
		padding: var(--space-6) var(--space-4) calc(var(--tabbar-height) + var(--space-8));
		outline: none;
	}
	/* Mobile first: tab bar visible, sidebar hidden. display:none also removes it from the a11y tree. */
	.sidebar-slot {
		display: none;
	}
	@media (min-width: 768px) {
		.sidebar-slot {
			display: block;
		}
		.tabbar-slot {
			display: none;
		}
		.main-col {
			margin-left: var(--sidebar-width);
		}
		main {
			padding: var(--space-10) var(--space-8);
		}
	}
</style>
