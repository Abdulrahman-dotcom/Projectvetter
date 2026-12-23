<script lang="ts">
	import AsyncState from '$lib/components/AsyncState.svelte';
</script>

<svelte:head><title>Chapters · ProjectVetter AI</title></svelte:head>

<h1>Chapters</h1>
<AsyncState
	status="empty"
	emptyTitle="Your chapters will appear here"
	emptyMessage="Once your project is set up, you'll see all five chapters and their review status."
/>
