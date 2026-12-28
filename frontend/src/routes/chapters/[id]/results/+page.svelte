<script lang="ts">
	import { page } from '$app/state';
	import { trackEvent } from '$lib/analytics';
	import { api, ApiError } from '$lib/api/client';
	import type { Chapter, IssueSeverity, VettingReport } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import ExportMenu, { type ExportOption } from '$lib/components/ExportMenu.svelte';
	import FlowHeader from '$lib/components/FlowHeader.svelte';
	import SeverityBadge from '$lib/components/SeverityBadge.svelte';
	import StatusBadge from '$lib/components/StatusBadge.svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { toast } from '$lib/stores/toast.svelte';

	const chapterId = $derived(page.params.id ?? '');

	let status = $state<AsyncStatus>('loading');
	let chapter = $state<Chapter | null>(null);
	let report = $state<VettingReport | null>(null);
	let inLaunchMode = $state(true);
	let errorMessage = $state('');

	let filter = $state<'all' | IssueSeverity>('all');
	let confirmingManualReady = $state(false);
	let markingReady = $state(false);
	let actionError = $state('');
	let actionSuccess = $state('');

	async function load() {
		if (!auth.ready || !chapterId) return;
		if (!auth.isSignedIn) {
			status = 'empty';
			return;
		}
		status = 'loading';
		errorMessage = '';
		try {
			const [ch, cfg] = await Promise.all([
				api.getChapter(chapterId),
				api.getPublicConfig().catch(() => null)
			]);
			chapter = ch;
			if (cfg) {
				inLaunchMode =
					!cfg.payments_enabled ||
					(cfg.free_period_ends_at !== null && new Date() < new Date(cfg.free_period_ends_at));
			}
			try {
				report = await api.getLatestReport(chapterId);
				status = 'ready';
				trackEvent('review_viewed', { chapter_number: ch.number });
			} catch (err) {
				if (err instanceof ApiError && err.status === 404) {
					report = null;
					status = 'empty';
				} else {
					throw err;
				}
			}
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Could not load your feedback report.';
			status = 'error';
		}
	}

	$effect(() => {
		if (auth.ready && chapterId) {
			void auth.session;
			void load();
		}
	});

	const counts = $derived.by(() => {
		const issues = report?.issues ?? [];
		return {
			all: issues.length,
			critical: issues.filter((i) => i.severity === 'critical').length,
			major: issues.filter((i) => i.severity === 'major').length,
			minor: issues.filter((i) => i.severity === 'minor').length
		};
	});

	const filteredIssues = $derived.by(() => {
		const issues = report?.issues ?? [];
		const order: Record<IssueSeverity, number> = { critical: 0, major: 1, minor: 2 };
		const list = filter === 'all' ? issues : issues.filter((i) => i.severity === filter);
		return [...list].sort((a, b) => order[a.severity] - order[b.severity]);
	});

	const belowThreshold = $derived(
		report !== null && report.overall_score < report.ready_score_threshold
	);
	const comparison = $derived(report?.comparison ?? null);

	const chapterExportOptions = $derived.by<ExportOption[]>(() => {
		if (!chapter) return [];
		const user = auth.session?.username || 'student';
		return [
			{
				id: 'chapter-pdf',
				label: 'Download review report',
				hint: 'PDF (.pdf)',
				path: `/chapters/${chapter.id}/export/report.pdf`,
				fallbackFilename: `ProjectVetter_${user}_Chapter${chapter.number}Review.pdf`
			},
			{
				id: 'chapter-docx',
				label: 'Download review report',
				hint: 'Word (.docx)',
				path: `/chapters/${chapter.id}/export/report.docx`,
				fallbackFilename: `ProjectVetter_${user}_Chapter${chapter.number}Review.docx`
			},
			{
				id: 'print',
				label: 'Print report',
				hint: 'Clean print layout',
				action: 'print'
			}
		];
	});

	async function handleMarkReady(acknowledge: boolean) {
		if (!chapter) return;
		markingReady = true;
		actionError = '';
		actionSuccess = '';
		try {
			chapter = await api.markChapterReady(chapter.id, true, acknowledge);
			confirmingManualReady = false;
			actionSuccess = chapter.marked_ready_manually
				? 'Chapter marked ready. You can still upload an improved draft anytime.'
				: 'Chapter marked ready.';
			toast.show(actionSuccess);
		} catch (err) {
			actionError = err instanceof Error ? err.message : 'Could not update chapter status.';
		} finally {
			markingReady = false;
		}
	}
</script>

<svelte:head><title>Vetting results · ProjectVetter AI</title></svelte:head>

<FlowHeader
	title={chapter ? `Chapter ${chapter.number}: ${chapter.title}` : 'Vetting results'}
	backHref="/chapters"
/>

{#if !auth.ready}
	<AsyncState status="loading" />
{:else if !auth.isSignedIn}
	<AsyncState
		status="empty"
		emptyTitle="Sign in to view your feedback"
		emptyMessage="Dr. AI's chapter reports are private to your account."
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
		emptyTitle="No review report yet"
		emptyMessage="Upload a draft of this chapter so Dr. AI can score it and list concrete fixes."
	>
		{#snippet emptyAction()}
			<a class="btn btn-primary" href={`/chapters/${chapterId}/upload`}>Upload draft</a>
		{/snippet}

		{#if report && chapter}
			{#if actionError}
				<p class="banner banner-error" role="alert">{actionError}</p>
			{/if}
			{#if actionSuccess}
				<p class="banner banner-success" role="status">{actionSuccess}</p>
			{/if}

			<section class="card score-card" aria-labelledby="score-heading">
				<div class="score-top">
					<div>
						<p class="eyebrow">Version {report.version_no} review</p>
						<h2 id="score-heading" class="score-value">{report.overall_score}%</h2>
						<p class="threshold-note">
							Recommended to mark Ready: <strong>{report.ready_score_threshold}%</strong>
						</p>
						{#if inLaunchMode}
							<span class="launch-pill">Included free during launch</span>
						{/if}
					</div>
					<StatusBadge status={chapter.status} />
				</div>

				{#if chapter.marked_ready_manually && belowThreshold}
					<p class="banner banner-info" role="status">
						You marked this chapter ready manually below the recommended {report.ready_score_threshold}%.
						Fixing the issues below before sending it to your supervisor is still strongly advised.
					</p>
				{/if}

				<p class="summary">{report.summary}</p>
				<p class="integrity-note">
					Dr. AI reviews your work — it does not write it for you. Feedback is academic guidance,
					not a grade or a guarantee of supervisor approval.
				</p>

				<div class="score-actions">
					<a class="btn btn-primary" href={`/chapters/${chapter.id}/upload`}>Upload revised draft</a>
					<a class="btn btn-secondary" href={`/coach?chapter=${chapter.id}`}>Ask Dr. AI</a>
					<ExportMenu options={chapterExportOptions} label="Export" />
					{#if chapter.status !== 'ready'}
						{#if belowThreshold}
							<button
								type="button"
								class="btn btn-secondary"
								onclick={() => (confirmingManualReady = true)}
							>
								Mark ready anyway
							</button>
						{:else}
							<button
								type="button"
								class="btn btn-secondary"
								disabled={markingReady}
								onclick={() => handleMarkReady(false)}
							>
								{markingReady ? 'Saving…' : 'Mark as Ready'}
							</button>
						{/if}
					{/if}
				</div>

				{#if confirmingManualReady}
					<div class="manual-warning" role="alert">
						<p>
							This chapter scored <strong>{report.overall_score}%</strong>, which is below the
							recommended <strong>{report.ready_score_threshold}%</strong>. Are you sure you want to
							mark it ready without fixing the remaining issues first?
						</p>
						<div class="warn-actions">
							<button
								type="button"
								class="btn btn-primary"
								disabled={markingReady}
								onclick={() => handleMarkReady(true)}
							>
								{markingReady ? 'Marking ready…' : 'Yes, mark ready anyway'}
							</button>
							<button
								type="button"
								class="btn btn-secondary"
								onclick={() => (confirmingManualReady = false)}
							>
								Cancel
							</button>
						</div>
					</div>
				{/if}
			</section>

			{#if comparison}
				<section class="card comparison-card" aria-labelledby="comparison-heading">
					<div class="comp-head">
						<h2 id="comparison-heading">Changes since Version {comparison.previous_version_no}</h2>
						<span class={['delta', comparison.score_delta >= 0 ? 'delta-up' : 'delta-down']}>
							{comparison.score_delta >= 0 ? `+${comparison.score_delta}` : comparison.score_delta} pts
						</span>
					</div>
					{#if comparison.improved.length > 0}
						<div class="comp-group">
							<h3>What improved</h3>
							<ul>
								{#each comparison.improved as item (item)}
									<li>{item}</li>
								{/each}
							</ul>
						</div>
					{/if}
					{#if comparison.still_open.length > 0}
						<div class="comp-group">
							<h3>Still open</h3>
							<ul>
								{#each comparison.still_open as item (item)}
									<li>{item}</li>
								{/each}
							</ul>
						</div>
					{/if}
					{#if comparison.new_issues.length > 0}
						<div class="comp-group">
							<h3>New in this version</h3>
							<ul>
								{#each comparison.new_issues as item (item)}
									<li>{item}</li>
								{/each}
							</ul>
						</div>
					{/if}
				</section>
			{/if}

			<section class="section" aria-labelledby="issues-heading">
				<div class="section-head">
					<h2 id="issues-heading">Prioritised feedback ({counts.all})</h2>
					<div class="filters" role="group" aria-label="Filter issues by severity">
						{#each [
							{ key: 'all', label: `All (${counts.all})` },
							{ key: 'critical', label: `Critical (${counts.critical})` },
							{ key: 'major', label: `Major (${counts.major})` },
							{ key: 'minor', label: `Minor (${counts.minor})` }
						] as tab (tab.key)}
							<button
								type="button"
								class={['chip', { active: filter === tab.key }]}
								aria-pressed={filter === tab.key}
								onclick={() => (filter = tab.key as 'all' | IssueSeverity)}
							>
								{tab.label}
							</button>
						{/each}
					</div>
				</div>

				{#if filteredIssues.length === 0}
					<p class="empty-filter">No issues in this category.</p>
				{:else}
					<ul class="issue-list">
						{#each filteredIssues as issue (issue.id)}
							<li class="card issue-card">
								<div class="issue-head">
									<SeverityBadge severity={issue.severity} />
									<span class="category">{issue.category}</span>
									{#if issue.location_hint}
										<span class="loc">· {issue.location_hint}</span>
									{/if}
								</div>
								<p class="explanation">{issue.explanation}</p>
								<div class="fix-box">
									<p class="fix-label">How to fix this</p>
									<p class="fix-text">{issue.suggested_fix}</p>
								</div>
							</li>
						{/each}
					</ul>
				{/if}
			</section>

			<section class="section" aria-labelledby="rubric-heading">
				<h2 id="rubric-heading">Rubric breakdown</h2>
				<ul class="rubric-list">
					{#each report.rubric_scores as item (item.key)}
						<li class="card rubric-row">
							<div class="rubric-head">
								<strong>{item.label}</strong>
								<span class="rubric-score">{item.score}%</span>
							</div>
							<div class="bar" aria-hidden="true">
								<span style={`width: ${item.score}%`}></span>
							</div>
							<p class="rubric-comment">{item.comment}</p>
						</li>
					{/each}
				</ul>
			</section>
		{/if}
	</AsyncState>
{/if}

<style>
	.score-card {
		border-left: 4px solid var(--color-primary);
		margin-bottom: var(--space-8);
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
	}
	.comparison-card {
		margin-bottom: var(--space-8);
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
	}
	.comp-head {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: var(--space-3);
	}
	.comp-head h2 {
		font-size: var(--text-lg);
		margin: 0;
	}
	.delta {
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
	}
	.delta-up {
		background: var(--color-success-50);
		color: var(--color-success-700);
	}
	.delta-down {
		background: var(--color-danger-50);
		color: var(--color-danger-700);
	}
	.comp-group h3 {
		font-size: var(--text-sm);
		margin: 0 0 var(--space-2);
	}
	.comp-group ul {
		margin: 0;
		padding-left: var(--space-5);
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.score-top {
		display: flex;
		justify-content: space-between;
		align-items: flex-start;
		gap: var(--space-4);
	}
	.eyebrow {
		margin: 0 0 var(--space-1);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--color-primary);
	}
	.score-value {
		font-size: 2.25rem;
		line-height: 1.1;
		margin: 0 0 var(--space-1);
	}
	.threshold-note {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.launch-pill {
		display: inline-block;
		margin-top: var(--space-2);
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
	}
	.summary {
		margin: 0;
	}
	.integrity-note {
		margin: 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.score-actions {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.score-actions .btn {
		width: 100%;
	}
	.manual-warning {
		padding: var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-warning-50);
		color: var(--color-warning-700);
	}
	.warn-actions {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.warn-actions .btn {
		width: 100%;
	}
	@media (min-width: 640px) {
		.score-actions,
		.warn-actions {
			flex-direction: row;
			flex-wrap: wrap;
			align-items: center;
		}
		.score-actions .btn,
		.warn-actions .btn {
			width: auto;
		}
	}
	.section {
		margin-bottom: var(--space-8);
	}
	.section-head {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: center;
		gap: var(--space-3);
		margin-bottom: var(--space-4);
	}
	.section h2 {
		font-size: var(--text-lg);
		margin: 0;
	}
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: var(--space-2);
	}
	.chip {
		min-height: 36px;
		padding: 0 var(--space-3);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-full);
		background: var(--color-surface);
		color: var(--color-neutral-700);
		font: inherit;
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		cursor: pointer;
	}
	.chip.active {
		background: var(--color-primary);
		border-color: var(--color-primary);
		color: var(--color-text-on-primary);
	}
	.empty-filter {
		color: var(--color-text-muted);
	}
	.issue-list,
	.rubric-list {
		list-style: none;
		padding: 0;
		margin: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
	}
	.issue-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		animation: pv-fade-up var(--duration-base) var(--ease-out) both;
	}
	.issue-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--space-2);
	}
	.category {
		font-weight: var(--weight-semibold);
	}
	.loc {
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.explanation {
		margin: 0;
	}
	.fix-box {
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-primary-soft);
	}
	.fix-label {
		margin: 0 0 var(--space-1);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--color-primary);
	}
	.fix-text {
		margin: 0;
		font-size: var(--text-sm);
	}
	.rubric-row {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
		padding: var(--space-4);
	}
	.rubric-head {
		display: flex;
		justify-content: space-between;
		gap: var(--space-2);
	}
	.rubric-score {
		font-weight: var(--weight-semibold);
		color: var(--color-primary);
	}
	.bar {
		height: 6px;
		background: var(--color-surface-muted);
		border-radius: var(--radius-full);
		overflow: hidden;
	}
	.bar span {
		display: block;
		height: 100%;
		background: var(--color-primary);
		transition: width var(--duration-slow) var(--ease-out);
	}
	.rubric-comment {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
</style>
