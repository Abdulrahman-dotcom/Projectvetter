<script lang="ts">
	import { trackEvent } from '$lib/analytics';
	import { api } from '$lib/api/client';
	import type {
		CompilePreview,
		PanelQuestionItem,
		PanelQuestionsResponse
	} from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import StatusBadge from '$lib/components/StatusBadge.svelte';
	import { computeReadiness } from '$lib/readiness';
	import { auth } from '$lib/stores/auth.svelte';
	import { toast } from '$lib/stores/toast.svelte';
	import { workspace } from '$lib/stores/workspace.svelte';

	let compilePreview = $state<CompilePreview | null>(null);
	let panelData = $state<PanelQuestionsResponse | null>(null);
	let panelLoading = $state(false);
	let panelGenerating = $state(false);
	let panelError = $state('');
	let downloadingKey = $state<string | null>(null);
	let exportError = $state('');

	// Practice / flashcard mode state
	let viewMode = $state<'grouped' | 'flashcards'>('grouped');
	let deckOrder = $state<number[]>([]);
	let cardIndex = $state(0);
	let revealHint = $state(false);
	let loadedProjectId = '';

	const project = $derived(workspace.project);
	const readiness = $derived(workspace.readiness);
	const summary = $derived(computeReadiness(readiness, project?.chapters));

	const pageStatus = $derived<AsyncStatus>(
		!auth.ready
			? 'loading'
			: !auth.isSignedIn
				? 'empty'
				: workspace.loading && !workspace.hasLoaded
					? 'loading'
					: workspace.error && !workspace.hasLoaded
						? 'error'
						: !project
							? 'empty'
							: 'ready'
	);

	const hasAnyUploadedChapter = $derived(
		Boolean(project?.chapters.some((c) => Boolean(c.current_version_id)))
	);

	const groupedQuestions = $derived.by(() => {
		const list = panelData?.questions ?? [];
		const map = new Map<number, { chapterNumber: number; chapterTitle: string; items: PanelQuestionItem[] }>();
		for (const q of list) {
			const existing = map.get(q.chapter_number);
			if (existing) {
				existing.items.push(q);
			} else {
				map.set(q.chapter_number, {
					chapterNumber: q.chapter_number,
					chapterTitle: q.chapter_title,
					items: [q]
				});
			}
		}
		return Array.from(map.values()).sort((a, b) => a.chapterNumber - b.chapterNumber);
	});

	const activeFlashcard = $derived.by<PanelQuestionItem | null>(() => {
		const list = panelData?.questions ?? [];
		if (list.length === 0) return null;
		const idx = deckOrder[cardIndex] ?? cardIndex;
		return list[idx] ?? list[0] ?? null;
	});

	function resetDeck(count: number) {
		deckOrder = Array.from({ length: count }, (_, i) => i);
		cardIndex = 0;
		revealHint = false;
	}

	async function loadSecondaryData(projectId: string) {
		panelLoading = true;
		panelError = '';
		try {
			const [prev, pq] = await Promise.all([
				api.getCompilePreview(projectId).catch(() => null),
				api.getPanelQuestions(projectId).catch(() => null)
			]);
			compilePreview = prev;
			panelData = pq;
			resetDeck(pq?.questions.length ?? 0);
		} finally {
			panelLoading = false;
		}
	}

	$effect(() => {
		if (!auth.ready || !auth.isSignedIn || !auth.session) {
			loadedProjectId = '';
			compilePreview = null;
			panelData = null;
			return;
		}
		void workspace.ensureLoaded(auth.session.userId);
	});

	$effect(() => {
		const pid = project?.id ?? '';
		if (!pid) {
			loadedProjectId = '';
			compilePreview = null;
			panelData = null;
			return;
		}
		if (pid !== loadedProjectId) {
			loadedProjectId = pid;
			void loadSecondaryData(pid);
		}
	});

	async function handleRetry() {
		if (auth.session) {
			await workspace.ensureLoaded(auth.session.userId, { force: true });
		}
		if (project) {
			await loadSecondaryData(project.id);
		}
	}

	async function handleGenerateQuestions() {
		if (!project || panelGenerating) return;
		panelGenerating = true;
		panelError = '';
		try {
			const res = await api.generatePanelQuestions(project.id);
			panelData = res;
			resetDeck(res.questions.length);
			toast.show(
				res.cached
					? 'Loaded your saved likely panel questions.'
					: `Generated ${res.questions.length} likely panel questions from your chapters.`,
				'success'
			);
		} catch (err) {
			panelError =
				err instanceof Error
					? err.message
					: 'Could not generate panel questions right now. Please try again.';
			toast.show(panelError, 'error');
		} finally {
			panelGenerating = false;
		}
	}

	async function handleCompileDownload(format: 'docx' | 'pdf') {
		if (!project || !compilePreview || downloadingKey) return;
		const key = `compile-${format}`;
		downloadingKey = key;
		exportError = '';
		try {
			const userPart = auth.session?.username || 'student';
			const template = project.compile_template ?? 'academic_1_5';
			const file = await api.downloadCompiledProject(
				project.id,
				format,
				template,
				`ProjectVetter_${userPart}_FullProject.${format}`
			);
			trackEvent('export_downloaded', { export_format: key });
			toast.show(`Downloaded ${file}`, 'success');
		} catch (err) {
			exportError =
				err instanceof Error ? err.message : 'Could not compile your full project right now.';
			toast.show(exportError, 'error');
		} finally {
			downloadingKey = null;
		}
	}

	async function handleDownload(key: string, path: string, fallback: string) {
		if (downloadingKey) return;
		downloadingKey = key;
		exportError = '';
		try {
			const filename = await api.downloadExport(path, fallback);
			if (key === 'zip') {
				trackEvent('defense_pack_built', { export_format: 'zip' });
			} else {
				trackEvent('export_downloaded', { export_format: key });
			}
			toast.show(`Downloaded ${filename}`, 'success');
		} catch (err) {
			exportError =
				err instanceof Error ? err.message : 'Could not generate that file right now.';
			toast.show(exportError, 'error');
		} finally {
			downloadingKey = null;
		}
	}

	function chapterScore(chapterId: string): number | null {
		return readiness?.chapters.find((c) => c.id === chapterId)?.latest_score ?? null;
	}

	function prevCard() {
		const total = panelData?.questions.length ?? 0;
		if (total === 0) return;
		cardIndex = (cardIndex - 1 + total) % total;
		revealHint = false;
	}

	function nextCard() {
		const total = panelData?.questions.length ?? 0;
		if (total === 0) return;
		cardIndex = (cardIndex + 1) % total;
		revealHint = false;
	}

	function shuffleDeck() {
		const next = [...deckOrder];
		for (let i = next.length - 1; i > 0; i--) {
			const j = Math.floor(Math.random() * (i + 1));
			[next[i], next[j]] = [next[j], next[i]];
		}
		deckOrder = next;
		cardIndex = 0;
		revealHint = false;
	}
</script>

<svelte:head><title>Defense Prep · ProjectVetter AI</title></svelte:head>

<div class="defense-page">
	<h1>Defense Prep</h1>
	<p class="lead">
		Compile your full project, rehearse likely panel questions grounded in your chapters, and
		download your defense slides outline.
	</p>

	{#if !auth.ready}
		<AsyncState status="loading" />
	{:else if !auth.isSignedIn}
		<AsyncState
			status="empty"
			boxed={true}
			emptyIcon="submit"
			emptyTitle="Sign in to open Defense Prep"
			emptyMessage="Compile your full project, generate chapter-based panel questions, and download your slides outline once you sign in."
		>
			{#snippet emptyAction()}
				<a class="btn btn-primary" href="/login">Sign in</a>
			{/snippet}
		</AsyncState>
	{:else}
		<AsyncState
			status={pageStatus}
			errorMessage={workspace.error}
			onretry={handleRetry}
			boxed={true}
			emptyIcon="submit"
			emptyTitle="Set up your project first"
			emptyMessage="Once your project is set up and chapters are uploaded, your full compile, panel questions, and slides outline will appear here."
		>
			{#snippet emptyAction()}
				<a class="btn btn-primary" href="/setup">Set up project</a>
			{/snippet}

			{#if project}
				<!-- Readiness Summary -->
				<section class="card summary-card" aria-labelledby="readiness-heading">
					<div class="summary-top">
						<div class="summary-copy">
							<p class="eyebrow">
								{summary.readyCount} of {summary.totalChapters} chapters ready · {summary.readinessPct}%
							</p>
							<h2 id="readiness-heading">{project.topic}</h2>
						</div>
						<span class={['pill', { ready: summary.isDefenseReady }]}>
							{summary.isDefenseReady
								? 'Defense ready'
								: summary.allChaptersApproved && summary.openNotesCount > 0
									? `${summary.openNotesCount} open ${summary.openNotesCount === 1 ? 'note' : 'notes'}`
									: 'In progress'}
						</span>
					</div>

					{#if !summary.isDefenseReady && readiness?.next_unfinished_chapter}
						<div class="next-banner">
							<span>
								Next step: <strong>
									Chapter {readiness.next_unfinished_chapter.number}:
									{readiness.next_unfinished_chapter.title}
								</strong>
							</span>
							<a
								class="btn btn-primary btn-sm"
								href={readiness.next_unfinished_chapter.status === 'not_started'
									? `/chapters/${readiness.next_unfinished_chapter.id}/upload`
									: `/chapters/${readiness.next_unfinished_chapter.id}/results`}
							>
								Continue chapter
							</a>
						</div>
					{/if}
				</section>

				{#if exportError}
					<p class="banner banner-error" role="alert">{exportError}</p>
				{/if}

				<!-- Action (a): Download Full Project (Word & PDF) -->
				<section class="card action-card" aria-labelledby="compile-heading">
					<div class="card-head">
						<div class="head-copy">
							<h2 id="compile-heading">Download full project</h2>
							<p class="muted">
								Merge your cover page, declaration, certification, table of contents, and all 5
								chapters into one clean submission file.
							</p>
						</div>
						{#if compilePreview?.is_draft}
							<span class="status-chip warn">DRAFT</span>
						{:else if compilePreview?.has_all_five_chapters}
							<span class="status-chip ok">Ready</span>
						{/if}
					</div>

					<div class="action-row">
						<button
							type="button"
							class="btn btn-primary"
							disabled={!compilePreview?.can_compile_docx || downloadingKey !== null}
							onclick={() => handleCompileDownload('docx')}
						>
							<Icon name="download" size={16} />
							<span>
								{downloadingKey === 'compile-docx' ? 'Compiling Word…' : 'Download Word (.docx)'}
							</span>
						</button>

						<button
							type="button"
							class="btn btn-secondary"
							disabled={!compilePreview?.can_compile_pdf || downloadingKey !== null}
							onclick={() => handleCompileDownload('pdf')}
						>
							<Icon name="download" size={16} />
							<span>
								{downloadingKey === 'compile-pdf' ? 'Compiling PDF…' : 'Download PDF (.pdf)'}
							</span>
						</button>

						<a class="btn btn-ghost" href="/compile">
							<span>Customize cover &amp; front matter</span>
							<Icon name="arrow-right" size={16} />
						</a>
					</div>

					{#if compilePreview && !compilePreview.has_all_five_chapters}
						<p class="helper-note">
							Upload all 5 chapters to compile your full project (missing:
							{compilePreview.missing_chapters.map((n) => `Chapter ${n}`).join(', ')}).
						</p>
					{/if}
					{#if compilePreview && !compilePreview.can_compile_docx && compilePreview.docx_disabled_reason && compilePreview.has_all_five_chapters}
						<p class="helper-note warn-text">{compilePreview.docx_disabled_reason}</p>
					{/if}
					{#if compilePreview && !compilePreview.can_compile_pdf && compilePreview.pdf_disabled_reason && compilePreview.has_all_five_chapters}
						<p class="helper-note warn-text">{compilePreview.pdf_disabled_reason}</p>
					{/if}
				</section>

				<!-- Action (b) & (d): Likely Panel Questions + Flashcard Practice + PDF/Word Export -->
				<section class="card action-card" aria-labelledby="questions-heading">
					<div class="card-head">
						<div class="head-copy">
							<h2 id="questions-heading">Likely panel questions</h2>
							<p class="muted">
								Generated from your actual uploaded chapter text, grouped by chapter, with a
								one-line hint on what a strong answer covers.
							</p>
						</div>
						{#if panelData && panelData.status === 'ready'}
							<div class="mode-switch" role="tablist" aria-label="Question view mode">
								<button
									type="button"
									role="tab"
									aria-selected={viewMode === 'grouped'}
									class={['mode-btn', { active: viewMode === 'grouped' }]}
									onclick={() => (viewMode = 'grouped')}
								>
									By chapter
								</button>
								<button
									type="button"
									role="tab"
									aria-selected={viewMode === 'flashcards'}
									class={['mode-btn', { active: viewMode === 'flashcards' }]}
									onclick={() => {
										viewMode = 'flashcards';
										revealHint = false;
									}}
								>
									Flashcard practice
								</button>
							</div>
						{/if}
					</div>

					<p class="disclaimer-note">
						Practice questions, not a prediction of what your panel will ask.
					</p>

					{#if panelError}
						<p class="banner banner-error" role="alert">{panelError}</p>
					{/if}

					{#if panelLoading}
						<div class="questions-skeleton" aria-busy="true" aria-label="Loading panel questions">
							<div class="skel-bar"></div>
							<div class="skel-bar short"></div>
						</div>
					{:else if !panelData || panelData.status !== 'ready' || panelData.questions.length === 0}
						<div class="empty-questions">
							<p class="muted">
								{#if hasAnyUploadedChapter}
									Generate ~15 defense questions directly from your uploaded chapters. Questions are
									saved for your current chapter versions so revisiting this page is instant.
								{:else}
									Upload at least one chapter draft first so Dr. AI can generate questions from your
									actual work.
								{/if}
							</p>
							<div class="action-row">
								<button
									type="button"
									class="btn btn-primary"
									disabled={!hasAnyUploadedChapter || panelGenerating}
									onclick={handleGenerateQuestions}
								>
									<Icon name="sparkle" size={16} />
									<span>
										{panelGenerating
											? 'Reading your chapters & generating…'
											: 'Generate likely panel questions'}
									</span>
								</button>
								{#if !hasAnyUploadedChapter}
									<a class="btn btn-secondary" href="/chapters">Go to Chapters</a>
								{/if}
							</div>
							{#if panelData}
								<p class="helper-note">
									Daily limit: {panelData.generations_used_today} / {panelData.daily_limit}
									generations used today.
								</p>
							{/if}
						</div>
					{:else}
						<!-- Export buttons for questions (Action d) -->
						<div class="action-row">
							<button
								type="button"
								class="btn btn-secondary"
								disabled={downloadingKey !== null}
								onclick={() =>
									handleDownload(
										'q-pdf',
										`/projects/${project.id}/export/questions.pdf`,
										'ProjectVetter_LikelyPanelQuestions.pdf'
									)}
							>
								<Icon name="download" size={16} />
								<span>
									{downloadingKey === 'q-pdf' ? 'Preparing PDF…' : 'Export questions (PDF)'}
								</span>
							</button>

							<button
								type="button"
								class="btn btn-secondary"
								disabled={downloadingKey !== null}
								onclick={() =>
									handleDownload(
										'q-docx',
										`/projects/${project.id}/export/questions.docx`,
										'ProjectVetter_LikelyPanelQuestions.docx'
									)}
							>
								<Icon name="download" size={16} />
								<span>
									{downloadingKey === 'q-docx' ? 'Preparing Word…' : 'Export questions (Word)'}
								</span>
							</button>
						</div>

						{#if viewMode === 'flashcards' && activeFlashcard}
							<div class="flashcard-stage">
								<div class="flashcard-meta">
									<span class="fc-counter">
										Question {cardIndex + 1} of {panelData.questions.length}
									</span>
									<span class="fc-chapter">
										Chapter {activeFlashcard.chapter_number}: {activeFlashcard.chapter_title}
									</span>
								</div>

								<div class="flashcard">
									<span class="theme-tag">{activeFlashcard.theme}</span>
									<p class="fc-question">{activeFlashcard.question}</p>

									{#if revealHint}
										<div class="fc-hint">
											<strong>What a good answer covers:</strong>
											<span>{activeFlashcard.answer_hint}</span>
										</div>
									{/if}

									<div class="fc-reveal-row">
										<button
											type="button"
											class="btn btn-secondary"
											onclick={() => (revealHint = !revealHint)}
										>
											{revealHint ? 'Hide answer hint' : 'Show answer hint'}
										</button>
									</div>
								</div>

								<div class="fc-controls">
									<button type="button" class="btn btn-ghost" onclick={prevCard}>Previous</button>
									<button type="button" class="btn btn-ghost" onclick={shuffleDeck}>Shuffle</button>
									<button type="button" class="btn btn-primary" onclick={nextCard}>Next</button>
								</div>
							</div>
						{:else}
							<div class="chapter-groups">
								{#each groupedQuestions as group (group.chapterNumber)}
									<div class="q-group">
										<h3 class="q-group-title">
											Chapter {group.chapterNumber}: {group.chapterTitle}
										</h3>
										<ol class="q-list">
											{#each group.items as item, idx (`${group.chapterNumber}-${idx}`)}
												<li class="q-item">
													<span class="theme-tag">{item.theme}</span>
													<p class="q-text">{item.question}</p>
													<p class="q-hint">
														<strong>What a good answer covers:</strong>
														{item.answer_hint}
													</p>
												</li>
											{/each}
										</ol>
									</div>
								{/each}
							</div>
						{/if}

						<p class="helper-note">
							Saved for your current chapter versions ({panelData.questions.length} questions).
							Upload a revised chapter to generate a fresh set.
						</p>
					{/if}
				</section>

				<!-- Action (c): Slides Outline & Complete Defense Pack -->
				<section class="card action-card" aria-labelledby="slides-heading">
					<div class="card-head">
						<div class="head-copy">
							<h2 id="slides-heading">Slides outline &amp; defense pack</h2>
							<p class="muted">
								Download an editable 11-slide PowerPoint outline tailored to your project, your
								final readiness checklist, or everything bundled in one ZIP.
							</p>
						</div>
					</div>

					<div class="action-row">
						<button
							type="button"
							class="btn btn-primary"
							disabled={downloadingKey !== null}
							onclick={() =>
								handleDownload(
									'slides',
									`/projects/${project.id}/export/slides.pptx`,
									'ProjectVetter_DefenseSlides.pptx'
								)}
						>
							<Icon name="download" size={16} />
							<span>
								{downloadingKey === 'slides' ? 'Building slides…' : 'Download slides outline (.pptx)'}
							</span>
						</button>

						<button
							type="button"
							class="btn btn-secondary"
							disabled={downloadingKey !== null}
							onclick={() =>
								handleDownload(
									'readiness',
									`/projects/${project.id}/export/readiness.pdf`,
									'ProjectVetter_ReadinessReport.pdf'
								)}
						>
							<Icon name="download" size={16} />
							<span>
								{downloadingKey === 'readiness' ? 'Preparing PDF…' : 'Readiness report (.pdf)'}
							</span>
						</button>

						<button
							type="button"
							class="btn btn-secondary"
							disabled={downloadingKey !== null}
							onclick={() =>
								handleDownload(
									'zip',
									`/projects/${project.id}/export/all.zip`,
									'ProjectVetter_DefensePack.zip'
								)}
						>
							<Icon name="download" size={16} />
							<span>
								{downloadingKey === 'zip' ? 'Building ZIP…' : 'Download all (.zip)'}
							</span>
						</button>
					</div>
				</section>

				<!-- Chapter Readiness Checklist -->
				<section class="card action-card" aria-labelledby="checklist-heading">
					<h2 id="checklist-heading">Chapter readiness</h2>
					<ol class="checklist">
						{#each project.chapters as ch (ch.id)}
							<li class="check-row">
								<div class="row-copy">
									<strong>Chapter {ch.number}: {ch.title}</strong>
									<span class="meta">
										{#if chapterScore(ch.id) !== null}
											Latest score: {chapterScore(ch.id)}%
										{:else}
											Not reviewed yet
										{/if}
									</span>
								</div>
								<div class="row-actions">
									<StatusBadge status={ch.status} />
									<a
										class="btn btn-ghost btn-sm"
										href={ch.status === 'not_started'
											? `/chapters/${ch.id}/upload`
											: `/chapters/${ch.id}/results`}
									>
										{ch.status === 'not_started' ? 'Upload' : 'Open'}
									</a>
								</div>
							</li>
						{/each}
					</ol>
				</section>
			{/if}
		</AsyncState>
	{/if}
</div>

<style>
	.defense-page {
		width: 100%;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-5);
	}
	.lead {
		color: var(--color-text-muted);
		margin: 0;
	}
	.summary-card,
	.action-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
		min-width: 0;
	}
	.summary-top,
	.card-head {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: flex-start;
		gap: var(--space-3);
	}
	.summary-copy,
	.head-copy {
		min-width: 0;
		flex: 1 1 240px;
	}
	.eyebrow {
		margin: 0 0 var(--space-1);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--color-primary);
	}
	.summary-card h2,
	.action-card h2 {
		margin: 0 0 var(--space-1);
		font-size: var(--text-lg);
		overflow-wrap: anywhere;
	}
	.muted {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.pill,
	.status-chip {
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		background: var(--color-surface-muted);
		color: var(--color-neutral-700);
		white-space: nowrap;
	}
	.pill.ready,
	.status-chip.ok {
		background: var(--color-success-50);
		color: var(--color-success-700);
	}
	.status-chip.warn {
		background: var(--color-warning-50);
		color: var(--color-warning-700);
	}
	.next-banner {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-3);
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-primary-soft);
		color: var(--color-text);
		font-size: var(--text-sm);
	}
	.action-row {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.action-row .btn {
		width: 100%;
	}
	.disclaimer-note {
		margin: 0;
		padding: var(--space-2) var(--space-3);
		border-radius: var(--radius-md);
		background: var(--color-surface-muted);
		color: var(--color-neutral-700);
		font-size: var(--text-xs);
		font-weight: var(--weight-medium);
	}
	.helper-note {
		margin: 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.warn-text {
		color: var(--color-warning-700);
	}
	.empty-questions {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.questions-skeleton {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.skel-bar {
		height: 18px;
		width: 100%;
		border-radius: var(--radius-sm);
		background: var(--color-surface-muted);
	}
	.skel-bar.short {
		width: 68%;
	}
	.mode-switch {
		display: inline-flex;
		padding: 3px;
		border-radius: var(--radius-md);
		background: var(--color-surface-muted);
		border: 1px solid var(--color-border);
		gap: 2px;
	}
	.mode-btn {
		min-height: 40px;
		padding: 0 var(--space-3);
		border: 0;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--color-text-muted);
		font: inherit;
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		cursor: pointer;
	}
	.mode-btn.active {
		background: var(--color-surface);
		color: var(--color-primary);
		box-shadow: var(--shadow-sm);
	}
	.chapter-groups {
		display: flex;
		flex-direction: column;
		gap: var(--space-5);
	}
	.q-group {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.q-group-title {
		margin: 0;
		font-size: var(--text-base);
		font-weight: var(--weight-semibold);
		color: var(--color-primary);
		padding-bottom: var(--space-1);
		border-bottom: 1px solid var(--color-border);
	}
	.q-list {
		list-style: none;
		margin: 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.q-item {
		padding: var(--space-4);
		border-radius: var(--radius-md);
		border: 1px solid var(--color-border);
		background: var(--color-bg);
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.theme-tag {
		align-self: flex-start;
		padding: 2px var(--space-2);
		border-radius: var(--radius-full);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
	}
	.q-text {
		margin: 0;
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
		color: var(--color-text);
		max-width: none;
		overflow-wrap: anywhere;
	}
	.q-hint {
		margin: 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
		max-width: none;
		overflow-wrap: anywhere;
	}
	.flashcard-stage {
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
	}
	.flashcard-meta {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: var(--space-2);
		font-size: var(--text-xs);
		color: var(--color-text-muted);
		font-weight: var(--weight-semibold);
	}
	.flashcard {
		padding: var(--space-6);
		border-radius: var(--radius-lg);
		border: 1px solid var(--color-pill-border);
		background: var(--gradient-hero);
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
	}
	.fc-question {
		margin: 0;
		font-size: var(--text-base);
		font-weight: var(--weight-semibold);
		color: var(--color-text);
		line-height: 1.5;
		max-width: none;
		overflow-wrap: anywhere;
	}
	.fc-hint {
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		font-size: var(--text-sm);
		color: var(--color-text);
		display: flex;
		flex-direction: column;
		gap: 4px;
	}
	.fc-reveal-row {
		display: flex;
	}
	.fc-controls {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: var(--space-2);
	}
	.checklist {
		list-style: none;
		margin: 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.check-row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-3);
		padding: var(--space-3);
		border-radius: var(--radius-md);
		border: 1px solid var(--color-border);
	}
	.row-copy {
		display: flex;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
		flex: 1 1 200px;
	}
	.row-copy strong {
		font-size: var(--text-sm);
		overflow-wrap: anywhere;
	}
	.meta {
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.row-actions {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		flex-shrink: 0;
	}
	.btn-sm {
		min-height: 44px;
		padding: 0 var(--space-3);
	}
	@media (min-width: 640px) {
		.action-row {
			flex-direction: row;
			flex-wrap: wrap;
		}
		.action-row .btn {
			width: auto;
		}
	}
</style>
