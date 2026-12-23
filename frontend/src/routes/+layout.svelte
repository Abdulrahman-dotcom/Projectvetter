<script lang="ts">
	import '@fontsource-variable/inter';
	import '$lib/styles/global.css';
	import AppShell from '$lib/components/AppShell.svelte';

	let { children } = $props();
</script>

<AppShell>
	{@render children()}
</AppShell>
