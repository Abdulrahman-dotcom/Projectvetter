<script lang="ts">
	import '@fontsource-variable/inter';
	import '$lib/styles/global.css';
	import { onMount } from 'svelte';
	import AppShell from '$lib/components/AppShell.svelte';
	import { auth } from '$lib/stores/auth.svelte';

	let { children } = $props();

	onMount(() => {
		void auth.init();
	});
</script>

<AppShell>
	{@render children()}
</AppShell>
