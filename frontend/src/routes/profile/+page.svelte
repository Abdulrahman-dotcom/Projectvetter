<script lang="ts">
	import AsyncState from '$lib/components/AsyncState.svelte';
</script>

<svelte:head><title>Profile · ProjectVetter AI</title></svelte:head>

<h1>Profile</h1>
<AsyncState
	status="empty"
	emptyTitle="Sign in to see your profile"
	emptyMessage="Your name, school, department and settings will live here."
/>
