<script lang="ts">
	import { api } from '$lib/api/client';
	import type { Chapter, Project } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import StatusBadge from '$lib/components/StatusBadge.svelte';
	import { auth } from '$lib/stores/auth.svelte';

	let status = $state<AsyncStatus>('loading');
	let project = $state<Project | null>(null);
	let errorMessage = $state('');

	async function load() {
		if (!auth.ready) return;
		if (!auth.isSignedIn) {
			project = null;
			status = 'empty';
			return;
		}
		status = 'loading';
		errorMessage = '';
		try {
			project = await api.getCurrentProject();
			status = 'ready';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Could not load your dashboard.';
			status = 'error';
		}
	}

	$effect(() => {
		if (auth.ready) {
			void auth.session;
			void load();
		}
	});

	const readyCount = $derived(project ? project.chapters.filter((c) => c.status === 'ready').length : 0);
	const nextChapter = $derived<Chapter | null>(
		project ? (project.chapters.find((c) => c.status !== 'ready') ?? null) : null
	);
</script>

<svelte:head><title>Home · ProjectVetter AI</title></svelte:head>

<h1>Welcome</h1>
<p class="lead">Get each chapter reviewed by Dr. AI before it reaches your supervisor.</p>

{#if !auth.ready}
	<AsyncState status="loading" />
{:else if !auth.isSignedIn}
	<section class="card next-step" aria-labelledby="next-step-title">
		<p class="eyebrow">Your next step</p>
		<h2 id="next-step-title">Sign in to start your project</h2>
		<p>Create a free account with your email, set up your topic, and upload your first chapter.</p>
		<a class="btn btn-primary" href="/login">Sign in</a>
	</section>

	<section aria-labelledby="progress-title" class="progress">
		<h2 id="progress-title">Overall progress</h2>
		<AsyncState
			status="empty"
			emptyTitle="No chapters yet"
			emptyMessage="Your progress across all five chapters will show here once you sign in."
		/>
	</section>
{:else}
	<AsyncState {status} {errorMessage} onretry={load}>
		{#if !project}
			<section class="card next-step" aria-labelledby="next-step-title">
				<p class="eyebrow">Your next step</p>
				<h2 id="next-step-title">Set up your project</h2>
				<p>Tell us your topic and department, then upload your first chapter. It takes about two minutes.</p>
				<a class="btn btn-primary" href="/setup">Set up project</a>
			</section>

			<section aria-labelledby="progress-title" class="progress">
				<h2 id="progress-title">Overall progress</h2>
				<AsyncState
					status="empty"
					emptyTitle="No chapters yet"
					emptyMessage="Your five chapters will appear here right after project setup."
				/>
			</section>
		{:else}
			<section class="card next-step" aria-labelledby="next-step-title">
				<p class="eyebrow">Your next step</p>
				{#if nextChapter}
					<h2 id="next-step-title">
						{nextChapter.status === 'not_started' ? 'Upload' : 'Continue'} Chapter {nextChapter.number}: {nextChapter.title}
					</h2>
					<p>
						{#if nextChapter.status === 'not_started'}
							Upload your Word (.docx) or PDF draft so Dr. AI can review it for you.
						{:else}
							Your latest draft is saved. You can upload an updated version anytime.
						{/if}
					</p>
					<a class="btn btn-primary" href={`/chapters/${nextChapter.id}/upload`}>
						{nextChapter.status === 'not_started' ? 'Upload chapter' : 'Open chapter'}
					</a>
				{:else}
					<h2 id="next-step-title">All five chapters are ready</h2>
					<p>Great work. Head to Final Submission to review your readiness checklist.</p>
					<a class="btn btn-primary" href="/submit">Go to Submit</a>
				{/if}
			</section>

			<section aria-labelledby="progress-title" class="progress">
				<div class="progress-head">
					<h2 id="progress-title">Overall progress</h2>
					<span class="progress-count">{readyCount} of 5 ready</span>
				</div>
				<div
					class="meter"
					role="progressbar"
					aria-label="Chapters ready"
					aria-valuemin={0}
					aria-valuemax={5}
					aria-valuenow={readyCount}
				>
					<span style={`width: ${(readyCount / 5) * 100}%`}></span>
				</div>
				<p class="topic-summary">{project.topic}</p>
				<ul class="mini-list">
					{#each project.chapters as chapter (chapter.id)}
						<li>
							<a href={`/chapters/${chapter.id}/upload`}>
								<span><strong>Ch. {chapter.number}:</strong> {chapter.title}</span>
								<StatusBadge status={chapter.status} />
							</a>
						</li>
					{/each}
				</ul>
			</section>
		{/if}
	</AsyncState>
{/if}

<style>
	.lead {
		color: var(--color-text-muted);
		margin-bottom: var(--space-6);
	}
	.next-step {
		border-left: 4px solid var(--color-primary);
		margin-bottom: var(--space-8);
	}
	.eyebrow {
		margin: 0 0 var(--space-1);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		letter-spacing: 0.06em;
		text-transform: uppercase;
		color: var(--color-primary);
	}
	.progress h2 {
		font-size: var(--text-lg);
		margin: 0;
	}
	.progress-head {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
		margin-bottom: var(--space-2);
	}
	.progress-count {
		font-size: var(--text-sm);
		font-weight: var(--weight-semibold);
		color: var(--color-primary);
	}
	.meter {
		height: 8px;
		background: var(--color-surface-muted);
		border-radius: var(--radius-full);
		overflow: hidden;
		margin-bottom: var(--space-3);
	}
	.meter span {
		display: block;
		height: 100%;
		background: var(--color-primary);
		transition: width var(--duration-fast);
	}
	.topic-summary {
		font-size: var(--text-sm);
		color: var(--color-text-muted);
		margin-bottom: var(--space-4);
	}
	.mini-list {
		list-style: none;
		padding: 0;
		margin: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.mini-list a {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: var(--space-3);
		padding: var(--space-3) var(--space-4);
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		text-decoration: none;
		color: var(--color-text);
	}
	.mini-list a:hover {
		border-color: var(--color-primary-300);
	}
</style>
