<script lang="ts">
	import AsyncState from '$lib/components/AsyncState.svelte';
</script>

<svelte:head><title>Submit · ProjectVetter AI</title></svelte:head>

<h1>Final Submission</h1>
<AsyncState
	status="empty"
	emptyTitle="Locked until all chapters are ready"
	emptyMessage="When all five chapters are marked ready, you can prepare your final document here."
/>
