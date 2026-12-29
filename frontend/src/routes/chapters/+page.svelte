<script lang="ts">
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import StatusBadge from '$lib/components/StatusBadge.svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { workspace } from '$lib/stores/workspace.svelte';

	const project = $derived(workspace.project);
	const status = $derived<AsyncStatus>(
		!auth.ready
			? 'loading'
			: !auth.isSignedIn
				? 'empty'
				: workspace.loading && !workspace.hasLoaded
					? 'loading'
					: workspace.error && !workspace.hasLoaded
						? 'error'
						: project
							? 'ready'
							: 'empty'
	);
	const errorMessage = $derived(workspace.error);

	async function load() {
		if (!auth.ready || !auth.isSignedIn || !auth.session) return;
		await workspace.ensureLoaded(auth.session.userId, { force: true });
	}

	$effect(() => {
		if (auth.ready && auth.isSignedIn && auth.session) {
			void workspace.ensureLoaded(auth.session.userId);
		}
	});
</script>

<svelte:head><title>Chapters · ProjectVetter AI</title></svelte:head>

<h1>Chapters</h1>

{#if !auth.ready}
	<AsyncState status="loading" />
{:else if !auth.isSignedIn}
	<AsyncState
		status="empty"
		emptyIcon="chapters"
		emptyTitle="Sign in to view your chapters"
		emptyMessage="Once you sign in and set up your project, all five chapters will show here."
	>
		{#snippet emptyAction()}
			<a class="btn btn-primary" href="/login">Sign in</a>
		{/snippet}
	</AsyncState>
{:else}
	<AsyncState
		{status}
		{errorMessage}
		onretry={load}
		emptyIcon="chapters"
		emptyTitle="Set up your project first"
		emptyMessage="Add your project topic and department to unlock your five chapters."
	>
		{#snippet emptyAction()}
			<a class="btn btn-primary" href="/setup">Set up project</a>
		{/snippet}

		{#if project}
			<div class="chapters-header-row">
				<p class="subtitle">{project.topic}</p>
				<a class="btn btn-secondary compile-link" href="/compile">Download full project</a>
			</div>
			<ol class="chapter-list">
				{#each project.chapters as chapter (chapter.id)}
					<li class="card chapter-card">
						<div class="meta">
							<span class="num">Chapter {chapter.number}</span>
							<StatusBadge status={chapter.status} />
						</div>
						<h2>{chapter.title}</h2>
						<div class="card-actions">
							{#if chapter.status === 'needs_fixes' || chapter.status === 'ready'}
								<a class="btn btn-primary" href={`/chapters/${chapter.id}/results`}>View feedback</a>
								<a class="btn btn-secondary" href={`/chapters/${chapter.id}/upload`}>
									Upload new version
								</a>
							{:else}
								<a class="btn btn-primary" href={`/chapters/${chapter.id}/upload`}>
									{chapter.status === 'not_started' ? 'Upload draft' : 'Upload new version'}
								</a>
							{/if}
						</div>
					</li>
				{/each}
			</ol>
		{/if}
	</AsyncState>
{/if}

<style>
	.chapters-header-row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-3);
		margin-bottom: var(--space-5);
	}
	.subtitle {
		color: var(--color-text-muted);
		margin: 0;
	}
	.compile-link {
		flex-shrink: 0;
	}
	.chapter-list {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		grid-template-columns: 1fr;
		gap: var(--space-4);
	}
	.chapter-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		height: 100%;
	}
	.meta {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-2);
	}
	.num {
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--color-primary);
	}
	.chapter-card h2 {
		font-size: var(--text-lg);
		margin: 0;
	}
	.card-actions {
		margin-top: auto;
		padding-top: var(--space-2);
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.card-actions .btn {
		width: 100%;
	}
	@media (min-width: 640px) {
		.card-actions {
			flex-direction: row;
			flex-wrap: wrap;
		}
		.card-actions .btn {
			width: auto;
		}
	}
	@media (min-width: 768px) {
		.chapter-list {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}
</style>
