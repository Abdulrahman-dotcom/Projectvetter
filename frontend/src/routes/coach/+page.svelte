<script lang="ts">
	import AsyncState from '$lib/components/AsyncState.svelte';
</script>

<svelte:head><title>Dr. AI · ProjectVetter AI</title></svelte:head>

<h1>Dr. AI</h1>
<AsyncState
	status="empty"
	emptyTitle="Ask Dr. AI about your feedback"
	emptyMessage="After a chapter is reviewed, you can ask Dr. AI to explain any issue and how to fix it."
/>
