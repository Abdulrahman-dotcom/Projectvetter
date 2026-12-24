<script lang="ts">
	import type { NavIcon } from '$lib/nav';

	export type IconName =
		| NavIcon
		| 'back'
		| 'alert'
		| 'wifi-off'
		| 'inbox'
		| 'cap'
		| 'paperclip'
		| 'arrow-right'
		| 'check'
		| 'sparkle';

	let { name, size = 24 }: { name: IconName; size?: number } = $props();

	// Crisp 24x24 inline stroke icons (zero external icon bundle weight).
	const paths: Record<IconName, string> = {
		home: 'M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z',
		chapters: 'M4 6h16M4 12h16M4 18h10',
		coach: 'M12 2v3M7 7h10a3 3 0 0 1 3 3v6a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-6a3 3 0 0 1 3-3zM9 12h.01M15 12h.01M9.5 15.5c.8.7 4.2.7 5 0',
		submit: 'M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6l7-3z',
		profile: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21a8 8 0 0 1 16 0',
		cap: 'M2 10l10-5 10 5-10 5-10-5zM6 12.5v4.5c0 1.5 2.7 3 6 3s6-1.5 6-3v-4.5M22 10v6',
		paperclip: 'M21.4 11.1l-9.2 9.2a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 1 1-2.8-2.8l8.5-8.5',
		'arrow-right': 'M5 12h14M13 6l6 6-6 6',
		check: 'M5 13l4 4L19 7',
		sparkle: 'M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z',
		back: 'M15 18l-6-6 6-6',
		alert: 'M12 8v5M12 16.5v.5M10.3 3.9 2.6 17.5A2 2 0 0 0 4.3 20.5h15.4a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z',
		'wifi-off': 'M2 2l20 20M8.5 16.5a5 5 0 0 1 7 0M5 13a10 10 0 0 1 5.2-2.8M19 13a10 10 0 0 0-2.3-1.6M12 20h.01',
		inbox: 'M3 13h5l2 3h4l2-3h5M5 5h14l2 8v6a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-6z'
	};
</script>

<svg
	width={size}
	height={size}
	viewBox="0 0 24 24"
	fill="none"
	stroke="currentColor"
	stroke-width="1.8"
	stroke-linecap="round"
	stroke-linejoin="round"
	aria-hidden="true"
	focusable="false"
>
	<path d={paths[name]} />
</svg>
