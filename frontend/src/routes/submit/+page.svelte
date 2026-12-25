<script lang="ts">
	import { api } from '$lib/api/client';
	import type { ChapterReadinessItem, ProjectReadiness } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import StatusBadge from '$lib/components/StatusBadge.svelte';
	import { formatShortDate } from '$lib/copy';
	import { auth } from '$lib/stores/auth.svelte';

	let status = $state<AsyncStatus>('loading');
	let readiness = $state<ProjectReadiness | null>(null);
	let errorMessage = $state('');

	let exporting = $state(false);
	let exportError = $state('');
	let exportSuccess = $state('');

	function chapterHref(item: ChapterReadinessItem): string {
		if (item.status === 'needs_fixes' || item.status === 'ready') {
			return `/chapters/${item.id}/results`;
		}
		return `/chapters/${item.id}/upload`;
	}

	async function load() {
		if (!auth.ready) return;
		if (!auth.isSignedIn) {
			readiness = null;
			status = 'empty';
			return;
		}
		status = 'loading';
		errorMessage = '';
		try {
			const project = await api.getCurrentProject();
			if (!project) {
				readiness = null;
				status = 'empty';
				return;
			}
			readiness = await api.getProjectReadiness(project.id);
			status = 'ready';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Could not load readiness status.';
			status = 'error';
		}
	}

	$effect(() => {
		if (auth.ready) {
			void auth.session;
			void load();
		}
	});

	async function handleExport() {
		if (!readiness) return;
		exporting = true;
		exportError = '';
		exportSuccess = '';
		try {
			const created = await api.createProjectExport(readiness.project_id, 'general_academic');
			readiness = { ...readiness, exports: [created, ...readiness.exports] };
			exportSuccess = 'Your formatted document request is complete.';
		} catch (err) {
			exportError = err instanceof Error ? err.message : 'Could not start formatting right now.';
		} finally {
			exporting = false;
		}
	}
</script>

<svelte:head><title>Defense Prep · ProjectVetter AI</title></svelte:head>

<h1>Defense Prep</h1>
<p class="lead">
	When all five chapters are ready, you can merge and format your project into a clean, print-ready
	academic document.
</p>

{#if !auth.ready}
	<AsyncState status="loading" />
{:else if !auth.isSignedIn}
	<AsyncState
		status="empty"
		emptyIcon="submit"
		emptyTitle="Sign in to check submission readiness"
		emptyMessage="Final Submission unlocks automatically once all five chapters are marked ready."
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
		emptyIcon="submit"
		emptyTitle="Set up your project first"
		emptyMessage="Your five-chapter readiness checklist will appear here right after project setup."
	>
		{#snippet emptyAction()}
			<a class="btn btn-primary" href="/setup">Set up project</a>
		{/snippet}

		{#if readiness}
			{#if !readiness.unlocked}
				<section class="card lock-card" aria-labelledby="lock-heading">
					<p class="eyebrow">Locked · {readiness.ready_count} of {readiness.total_chapters} ready</p>
					<h2 id="lock-heading">Finish your remaining chapters to unlock</h2>
					<p>
						Final Submission unlocks once all five chapters reach the recommended
						{readiness.ready_score_threshold}% (or are marked ready after review).
					</p>
					{#if readiness.next_unfinished_chapter}
						<a
							class="btn btn-primary"
							href={chapterHref(readiness.next_unfinished_chapter)}
						>
							Continue Chapter {readiness.next_unfinished_chapter.number}: {readiness.next_unfinished_chapter.title}
						</a>
					{/if}
				</section>
			{:else}
				<section class="card unlock-card" aria-labelledby="unlock-heading">
					<p class="eyebrow">Unlocked · All 5 chapters ready</p>
					<h2 id="unlock-heading">Your project is ready for Final Submission</h2>

					{#if readiness.payments_enabled}
						<p class="banner banner-info" role="status">
							Ready to submit? Get the Final Submission pack on
							<a href="/plans">Plans &amp; Billing</a> (1 free formatted export is included per account).
						</p>
					{/if}

					{#if exportError}
						<p class="banner banner-error" role="alert">{exportError}</p>
					{/if}
					{#if exportSuccess}
						<p class="banner banner-success" role="status">{exportSuccess}</p>
					{/if}

					{#if !readiness.formatting_enabled}
						<p class="soon-note">
							One-click document formatting (General Academic Template — 1 free formatted export
							included) will open here as soon as the formatting service is enabled. Your five
							chapters are verified and ready.
						</p>
					{:else}
						<p>
							Template: <strong>General Academic Template</strong> (includes 1 free formatted export
							per account).
						</p>
						<button
							type="button"
							class="btn btn-primary"
							disabled={exporting}
							onclick={handleExport}
						>
							{exporting ? 'Preparing formatted document…' : 'Generate formatted document'}
						</button>
					{/if}
				</section>

				{#if readiness.exports.length > 0}
					<section class="section" aria-labelledby="exports-heading">
						<h2 id="exports-heading">Your formatted exports</h2>
						<ul class="checklist">
							{#each readiness.exports as exp (exp.id)}
								<li class="card check-row">
									<div>
										<strong>General Academic Template</strong>
										<p class="meta">
											Status: {exp.status} · {formatShortDate(exp.created_at)}
										</p>
									</div>
									{#if exp.download_url}
										<span class="ready-pill">Ready</span>
									{/if}
								</li>
							{/each}
						</ul>
					</section>
				{/if}
			{/if}

			<section class="section" aria-labelledby="checklist-heading">
				<h2 id="checklist-heading">Readiness checklist</h2>
				<ol class="checklist">
					{#each readiness.chapters as ch (ch.id)}
						<li class="card check-row">
							<div>
								<a class="ch-link" href={chapterHref(ch)}>
									<strong>Chapter {ch.number}:</strong> {ch.title}
								</a>
								<p class="meta">
									{#if ch.latest_score !== null}
										Latest score: {ch.latest_score}%
										{#if ch.marked_ready_manually && ch.below_recommended_threshold}
											· Marked ready manually (below {readiness.ready_score_threshold}%)
										{/if}
									{:else}
										Not uploaded yet
									{/if}
								</p>
							</div>
							<StatusBadge status={ch.status} />
						</li>
					{/each}
				</ol>
			</section>
		{/if}
	</AsyncState>
{/if}

<style>
	.lead {
		color: var(--color-text-muted);
		margin-bottom: var(--space-6);
	}
	.lock-card,
	.unlock-card {
		border-left: 4px solid var(--color-primary);
		margin-bottom: var(--space-8);
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: var(--space-3);
	}
	.unlock-card {
		border-left-color: var(--color-success-700);
	}
	.eyebrow {
		margin: 0;
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--color-primary);
	}
	.soon-note {
		margin: 0;
		color: var(--color-text-muted);
	}
	.section {
		margin-bottom: var(--space-8);
	}
	.section h2 {
		font-size: var(--text-lg);
		margin-bottom: var(--space-4);
	}
	.checklist {
		list-style: none;
		padding: 0;
		margin: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.check-row {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: center;
		gap: var(--space-3);
		padding: var(--space-4);
	}
	.check-row > div {
		min-width: 0;
	}
	.ch-link {
		color: var(--color-text);
		text-decoration: none;
	}
	.ch-link:hover {
		color: var(--color-primary);
	}
	.meta {
		margin: var(--space-1) 0 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.ready-pill {
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		background: var(--color-success-50);
		color: var(--color-success-700);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
	}
</style>
