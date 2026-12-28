<script lang="ts">
	import { trackEvent } from '$lib/analytics';
	import { api } from '$lib/api/client';
	import type { ChapterReadinessItem, ProjectReadiness } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import ExportMenu, { type ExportOption } from '$lib/components/ExportMenu.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import StatusBadge from '$lib/components/StatusBadge.svelte';
	import { formatShortDate } from '$lib/copy';
	import { computeReadiness } from '$lib/readiness';
	import { auth } from '$lib/stores/auth.svelte';
	import { toast } from '$lib/stores/toast.svelte';

	let status = $state<AsyncStatus>('loading');
	let readiness = $state<ProjectReadiness | null>(null);
	let errorMessage = $state('');

	let exporting = $state(false);
	let downloadingPack = $state(false);
	let downloadingReport = $state(false);
	let exportError = $state('');
	let exportSuccess = $state('');

	const summary = $derived(computeReadiness(readiness));

	const exportOptions = $derived.by<ExportOption[]>(() => {
		if (!readiness) return [];
		const id = readiness.project_id;
		const user = auth.session?.username || 'student';
		return [
			{
				id: 'readiness-pdf',
				label: 'Readiness report & checklist',
				hint: 'PDF (.pdf)',
				path: `/projects/${id}/export/readiness.pdf`,
				fallbackFilename: `ProjectVetter_${user}_ReadinessReport.pdf`
			},
			{
				id: 'slides-pptx',
				label: 'Defense slides outline',
				hint: 'PowerPoint (.pptx)',
				path: `/projects/${id}/export/slides.pptx`,
				fallbackFilename: `ProjectVetter_${user}_DefenseSlides.pptx`
			},
			{
				id: 'questions-pdf',
				label: '15 Mock panel questions',
				hint: 'PDF (.pdf)',
				path: `/projects/${id}/export/questions.pdf`,
				fallbackFilename: `ProjectVetter_${user}_MockPanelQuestions.pdf`
			},
			{
				id: 'questions-docx',
				label: '15 Mock panel questions',
				hint: 'Word (.docx)',
				path: `/projects/${id}/export/questions.docx`,
				fallbackFilename: `ProjectVetter_${user}_MockPanelQuestions.docx`
			},
			{
				id: 'all-zip',
				label: 'Download all (Defense Pack)',
				hint: 'ZIP archive (.zip)',
				path: `/projects/${id}/export/all.zip`,
				fallbackFilename: `ProjectVetter_${user}_DefensePack.zip`
			},
			{
				id: 'print',
				label: 'Print this page',
				hint: 'Clean print layout',
				action: 'print'
			}
		];
	});

	async function handleDownloadPack() {
		if (!readiness || downloadingPack) return;
		downloadingPack = true;
		try {
			const file = await api.downloadExport(
				`/projects/${readiness.project_id}/export/all.zip`,
				`ProjectVetter_${auth.session?.username || 'student'}_DefensePack.zip`
			);
			trackEvent('defense_pack_built', { export_format: 'zip' });
			toast.show(`Defense pack ready: ${file}`, 'success');
		} catch (err) {
			toast.show(err instanceof Error ? err.message : 'Could not build defense pack.', 'error');
		} finally {
			downloadingPack = false;
		}
	}

	async function handleDownloadReadinessPdf() {
		if (!readiness || downloadingReport) return;
		downloadingReport = true;
		try {
			const file = await api.downloadExport(
				`/projects/${readiness.project_id}/export/readiness.pdf`,
				`ProjectVetter_${auth.session?.username || 'student'}_ReadinessReport.pdf`
			);
			toast.show(`Downloaded ${file}`, 'success');
		} catch (err) {
			toast.show(err instanceof Error ? err.message : 'Could not download report.', 'error');
		} finally {
			downloadingReport = false;
		}
	}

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

<div class="page-header">
	<div>
		<h1>Defense Prep</h1>
		<p class="lead">
			Track chapter readiness, download your defense pack (slides outline, 15 mock panel questions,
			and readiness checklist), and prepare for your panel.
		</p>
	</div>
	{#if readiness}
		<ExportMenu options={exportOptions} label="Export" />
	{/if}
</div>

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
			{#if !summary.isDefenseReady && summary.allChaptersApproved && summary.openNotesCount > 0}
				<section class="card lock-card" aria-labelledby="lock-heading">
					<p class="eyebrow">
						Almost there · {summary.openNotesCount} open
						{summary.openNotesCount === 1 ? 'note' : 'notes'}
					</p>
					<h2 id="lock-heading">Clear your remaining review notes to be defense-ready</h2>
					<p>
						All five chapters are marked ready, but {summary.openNotesCount} open review
						{summary.openNotesCount === 1 ? 'note remains' : 'notes remain'}. Resolve them before
						facing your panel, or export a draft readiness report anytime.
					</p>
					{#if summary.nextOpenNote}
						<a class="btn btn-primary" href={`/chapters/${summary.nextOpenNote.chapterId}/results`}>
							Review Chapter {summary.nextOpenNote.chapterNumber} notes
						</a>
					{/if}
				</section>
			{:else if !summary.isDefenseReady}
				<section class="card lock-card" aria-labelledby="lock-heading">
					<p class="eyebrow">In progress · {summary.readyCount} of {summary.totalChapters} ready</p>
					<h2 id="lock-heading">Finish your remaining chapters to become defense-ready</h2>
					<p>
						Defense readiness unlocks once all five chapters are approved (recommended score
						{readiness.ready_score_threshold}%) with zero open review notes.
					</p>
					{#if readiness.next_unfinished_chapter}
						<div class="in-progress-actions">
							<a
								class="btn btn-primary"
								href={chapterHref(readiness.next_unfinished_chapter)}
							>
								Continue Chapter {readiness.next_unfinished_chapter.number}: {readiness.next_unfinished_chapter.title}
							</a>
							<a class="btn btn-secondary" href="/compile">
								<Icon name="download" size={16} />
								<span>Download full project</span>
							</a>
						</div>
					{:else}
						<a class="btn btn-secondary" href="/compile">
							<Icon name="download" size={16} />
							<span>Download full project</span>
						</a>
					{/if}
				</section>
			{:else}
				<section class="card defense-ready-card" aria-labelledby="unlock-heading">
					<div class="defense-head">
						<span class="defense-icon" aria-hidden="true"><Icon name="cap" size={20} /></span>
						<span class="defense-pill">DEFENSE READY · ALL 5 CHAPTERS APPROVED</span>
					</div>
					<h2 id="unlock-heading">You're ready for your defense</h2>
					<p class="defense-desc">
						Every chapter is approved with zero open review notes. Download your tailored defense
						materials below:
					</p>
					<ul class="defense-includes">
						<li>Defense slides outline (.pptx)</li>
						<li>15 mock panel questions (.pdf &amp; .docx)</li>
						<li>Final readiness checklist (.pdf)</li>
					</ul>
					<div class="defense-actions">
						<button
							type="button"
							class="btn btn-defense-primary"
							disabled={downloadingPack}
							onclick={handleDownloadPack}
						>
							<Icon name="download" size={16} />
							<span>{downloadingPack ? 'Building defense pack…' : 'Build my defense pack'}</span>
						</button>
						<a class="btn btn-defense-secondary" href="/compile">
							<Icon name="download" size={16} />
							<span>Download full project</span>
						</a>
						<button
							type="button"
							class="btn btn-defense-secondary"
							disabled={downloadingReport}
							onclick={handleDownloadReadinessPdf}
						>
							<span>{downloadingReport ? 'Downloading…' : 'Download readiness report'}</span>
						</button>
					</div>

					{#if exportError}
						<p class="banner banner-error" role="alert">{exportError}</p>
					{/if}
					{#if exportSuccess}
						<p class="banner banner-success" role="status">{exportSuccess}</p>
					{/if}

					{#if readiness.formatting_enabled}
						<button
							type="button"
							class="btn btn-defense-secondary"
							disabled={exporting}
							onclick={handleExport}
						>
							{exporting ? 'Preparing formatted document…' : 'Generate formatted Word document'}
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

			<section class="card golden-thread" aria-labelledby="golden-thread-heading">
				<div class="gt-head">
					<h2 id="golden-thread-heading">Golden Thread Alignment Check</h2>
					<span class="gt-pill">Coming soon</span>
				</div>
				<p class="gt-copy">
					Cross-chapter consistency checking (Chapter 1 objectives ↔ Methodology ↔ Results &amp;
					Conclusion) is in development and will appear here once ready.
				</p>
			</section>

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
	.page-header {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-start;
		justify-content: space-between;
		gap: var(--space-4);
		margin-bottom: var(--space-6);
	}
	.page-header .lead {
		margin-bottom: 0;
	}
	.lead {
		color: var(--color-text-muted);
		margin-bottom: var(--space-6);
	}
	.lock-card {
		border-left: 4px solid var(--color-primary);
		margin-bottom: var(--space-8);
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: var(--space-3);
	}
	.defense-ready-card {
		background: var(--gradient-defense-ready);
		border-color: var(--color-primary-700);
		color: var(--color-text-on-primary);
		box-shadow: var(--shadow-lg);
		margin-bottom: var(--space-8);
		display: flex;
		flex-direction: column;
		align-items: flex-start;
		gap: var(--space-3);
	}
	.defense-head {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		flex-wrap: wrap;
	}
	.defense-icon {
		display: inline-grid;
		place-items: center;
		width: 34px;
		height: 34px;
		border-radius: var(--radius-full);
		background: var(--color-primary-800);
		color: var(--color-text-on-primary);
	}
	.defense-pill {
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		background: var(--color-primary-800);
		color: var(--color-text-on-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		letter-spacing: 0.04em;
	}
	.defense-desc {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-primary-50);
	}
	.defense-includes {
		margin: 0;
		padding-left: var(--space-5);
		display: flex;
		flex-direction: column;
		gap: 4px;
		font-size: var(--text-sm);
	}
	.defense-actions {
		display: flex;
		flex-wrap: wrap;
		gap: var(--space-3);
		margin-top: var(--space-1);
	}
	.btn-defense-primary {
		background: var(--color-surface);
		color: var(--color-primary-700);
		border-color: var(--color-surface);
		box-shadow: var(--shadow-md);
	}
	.btn-defense-primary:hover:not(:disabled) {
		background: var(--color-primary-50);
		box-shadow: var(--shadow-glow-primary);
		transform: translateY(-2px);
	}
	.btn-defense-secondary {
		background: var(--color-primary-800);
		color: var(--color-text-on-primary);
		border-color: var(--color-primary-400);
	}
	.btn-defense-secondary:hover:not(:disabled) {
		background: var(--color-primary-900);
	}
	.eyebrow {
		margin: 0;
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--color-primary);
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
	.golden-thread {
		margin-bottom: var(--space-8);
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.gt-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-2);
	}
	.gt-head h2 {
		font-size: var(--text-base);
		margin: 0;
	}
	.gt-pill {
		padding: 3px 10px;
		border-radius: var(--radius-full);
		background: var(--color-surface-muted);
		color: var(--color-neutral-700);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
	}
	.gt-copy {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.in-progress-actions {
		display: flex;
		flex-wrap: wrap;
		gap: var(--space-3);
	}
</style>
