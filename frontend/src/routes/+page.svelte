<script lang="ts">
	import { goto } from '$app/navigation';
	import { trackEvent } from '$lib/analytics';
	import { api } from '$lib/api/client';
	import type { Chapter, VettingReport } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import LandingPage from '$lib/components/LandingPage.svelte';
	import OnboardingTour from '$lib/components/OnboardingTour.svelte';
	import StatusBadge from '$lib/components/StatusBadge.svelte';
	import {
		chapterProgressValue,
		computeReadiness,
		isChapterInProgress
	} from '$lib/readiness';
	import { auth } from '$lib/stores/auth.svelte';
	import { toast } from '$lib/stores/toast.svelte';
	import { workspace } from '$lib/stores/workspace.svelte';

	const PREVIEW_CHAPTERS = [
		{ number: 1, title: 'Introduction' },
		{ number: 2, title: 'Literature Review' },
		{ number: 3, title: 'Methodology' },
		{ number: 4, title: 'Data & Results' },
		{ number: 5, title: 'Conclusion' }
	] as const;

	const project = $derived(workspace.project);
	const readiness = $derived(workspace.readiness);
	const profile = $derived(workspace.profile);
	const status = $derived<AsyncStatus>(
		!auth.ready
			? 'loading'
			: !auth.isSignedIn
				? 'empty'
				: workspace.loading && !workspace.hasLoaded
					? 'loading'
					: workspace.error && !workspace.hasLoaded
						? 'error'
						: 'ready'
	);
	const errorMessage = $derived(workspace.error);
	let activeReport = $state<VettingReport | null>(null);
	let lastReportChapterId = '';
	let tipDismissed = $state(false);
	let tipStriking = $state(false);
	let displayReadinessPct = $state(0);
	let downloadingPack = $state(false);
	let downloadingReport = $state(false);
	let tryingSample = $state(false);

	async function handleTrySampleChapter() {
		if (tryingSample) return;
		tryingSample = true;
		try {
			const res = await api.trySampleChapter();
			await workspace.refresh();
			trackEvent('chapter_uploaded', { chapter_number: 1, file_type: 'docx' });
			toast.show('Sample Chapter 1 reviewed by Dr. AI!', 'success');
			await goto(`/chapters/${res.chapter_id}/results`);
		} catch (err) {
			toast.show(
				err instanceof Error ? err.message : 'Could not load the sample chapter right now.',
				'error'
			);
		} finally {
			tryingSample = false;
		}
	}
	let showConfetti = $state(false);

	function timeGreeting(): string {
		const hour = new Date().getHours();
		if (hour < 12) return 'Good morning';
		if (hour < 17) return 'Good afternoon';
		return 'Good evening';
	}

	const greetingName = $derived.by(() => {
		const full = profile?.full_name?.trim();
		if (full) {
			const first = full.split(/\s+/)[0] ?? '';
			if (first && first.toLowerCase() !== 'admin') return first;
		}
		const uname = (profile?.username ?? auth.session?.username ?? '').trim();
		if (uname && uname.length <= 14 && uname.toLowerCase() !== 'admin') return uname;
		return '';
	});

	const greetingHeading = $derived(
		greetingName ? `${timeGreeting()}, ${greetingName}` : timeGreeting()
	);

	const summary = $derived(computeReadiness(readiness, project?.chapters));
	const nextChapter = $derived<Chapter | null>(
		project
			? (project.chapters.find((c) => c.id === summary.nextChapter?.id) ??
					project.chapters.find((c) => c.status !== 'ready') ??
					null)
			: null
	);

	$effect(() => {
		const target = summary.readinessPct;
		if (typeof window === 'undefined') {
			displayReadinessPct = target;
			return;
		}
		const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
		if (reduced) {
			displayReadinessPct = target;
			return;
		}
		const start = displayReadinessPct;
		if (start === target) return;
		const duration = 300;
		const t0 = performance.now();
		let raf = 0;
		const tick = (now: number) => {
			const elapsed = Math.min(1, (now - t0) / duration);
			const eased = 1 - Math.pow(1 - elapsed, 3);
			displayReadinessPct = Math.round(start + (target - start) * eased);
			if (elapsed < 1) {
				raf = requestAnimationFrame(tick);
			}
		};
		raf = requestAnimationFrame(tick);
		return () => cancelAnimationFrame(raf);
	});

	// One-time lightweight confetti the first time defense-ready state appears for this project.
	$effect(() => {
		if (!summary.isDefenseReady || !project || typeof window === 'undefined') {
			showConfetti = false;
			return;
		}
		const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
		const key = `pv_celebrated_${project.id}`;
		if (reduced || window.sessionStorage.getItem(key)) {
			showConfetti = false;
			return;
		}
		window.sessionStorage.setItem(key, '1');
		showConfetti = true;
		const t = window.setTimeout(() => {
			showConfetti = false;
		}, 450);
		return () => window.clearTimeout(t);
	});

	function handleMarkTipDone() {
		if (tipStriking || tipDismissed) return;
		tipStriking = true;
		trackEvent('note_resolved', {
			chapter_number: nextChapter?.number
		});
		window.setTimeout(() => {
			tipDismissed = true;
			tipStriking = false;
		}, 240);
	}

	function chapterProgress(ch: Chapter): number {
		const readinessItem = readiness?.chapters.find((item) => item.id === ch.id);
		const reportScore = activeReport && activeReport.chapter_id === ch.id ? activeReport.overall_score : null;
		return chapterProgressValue(
			{ status: ch.status, latest_score: readinessItem?.latest_score ?? null },
			reportScore
		);
	}

	function chapterHref(ch: Chapter): string {
		if (ch.status === 'needs_fixes' || ch.status === 'ready') {
			return `/chapters/${ch.id}/results`;
		}
		return `/chapters/${ch.id}/upload`;
	}

	async function load() {
		if (!auth.ready || !auth.isSignedIn || !auth.session) return;
		await workspace.ensureLoaded(auth.session.userId, { force: true });
	}

	$effect(() => {
		if (auth.ready && auth.isSignedIn && auth.session) {
			void workspace.ensureLoaded(auth.session.userId);
		}
	});

	$effect(() => {
		const proj = project;
		if (!proj) {
			activeReport = null;
			lastReportChapterId = '';
			return;
		}
		const focus = proj.chapters.find((c) => c.status !== 'ready') ?? proj.chapters[0] ?? null;
		if (!focus || (focus.status !== 'needs_fixes' && focus.status !== 'ready')) {
			activeReport = null;
			lastReportChapterId = '';
			return;
		}
		if (focus.id === lastReportChapterId) return;
		lastReportChapterId = focus.id;
		void api
			.getLatestReport(focus.id)
			.then((rep) => {
				if (lastReportChapterId === focus.id) activeReport = rep;
			})
			.catch(() => {
				if (lastReportChapterId === focus.id) activeReport = null;
			});
	});

	const coachNote = $derived.by(() => {
		if (summary.isDefenseReady) {
			return null; // Explicit "No open notes" state
		}
		if (summary.nextOpenNote) {
			return {
				chapterId: summary.nextOpenNote.chapterId,
				text: `Chapter ${summary.nextOpenNote.chapterNumber}: ${summary.nextOpenNote.note}`
			};
		}
		if (activeReport && activeReport.issues.length > 0 && nextChapter) {
			return {
				chapterId: nextChapter.id,
				text: `Chapter ${nextChapter.number}: ${activeReport.issues[0].suggested_fix}`
			};
		}
		if (nextChapter) {
			return {
				chapterId: nextChapter.id,
				text: `Ready when you are! Upload your Chapter ${nextChapter.number} (.docx or .pdf) draft and I'll review it against academic standards.`
			};
		}
		return null;
	});

	async function handleBuildDefensePack() {
		if (!project || downloadingPack) return;
		downloadingPack = true;
		try {
			const file = await api.downloadExport(
				`/projects/${project.id}/export/all.zip`,
				`ProjectVetter_${profile?.username || 'student'}_DefensePack.zip`
			);
			trackEvent('defense_pack_built', { export_format: 'zip' });
			toast.show(`Defense pack ready: ${file}`, 'success');
		} catch (err) {
			toast.show(
				err instanceof Error ? err.message : 'Could not build your defense pack right now.',
				'error'
			);
		} finally {
			downloadingPack = false;
		}
	}

	async function handleDownloadReadinessReport() {
		if (!project || downloadingReport) return;
		downloadingReport = true;
		try {
			const file = await api.downloadExport(
				`/projects/${project.id}/export/readiness.pdf`,
				`ProjectVetter_${profile?.username || 'student'}_ReadinessReport.pdf`
			);
			trackEvent('export_downloaded', { export_format: 'readiness-pdf' });
			toast.show(`Downloaded ${file}`, 'success');
		} catch (err) {
			toast.show(
				err instanceof Error ? err.message : 'Could not download readiness report right now.',
				'error'
			);
		} finally {
			downloadingReport = false;
		}
	}
</script>

<svelte:head><title>Overview · ProjectVetter AI</title></svelte:head>

<div class="home-container">
	{#if !auth.ready}
		<AsyncState status="loading" />
	{:else if !auth.isSignedIn}
		<LandingPage />
	{:else}
		<AsyncState {status} {errorMessage} onretry={load}>
			<div class="greeting-block fade-item" style="--stagger: 0">
				<h1>{greetingHeading}</h1>
				<p class="subtitle">{summary.homeSubtitle}</p>
			</div>

			<OnboardingTour />

			{#if !project}
				<section class="hero-card fade-item" style="--stagger: 1" aria-labelledby="next-step-title">
					<span class="chapter-pill">YOUR NEXT STEP</span>
					<h2 id="next-step-title">Set up your project</h2>
					<p class="hero-desc">
						Tell us your project topic, school, and department so Dr. AI can tailor its feedback to
						your academic requirements. It takes about two minutes — or explore right away with a
						built-in sample chapter.
					</p>
					<div class="hero-actions">
						<a class="btn btn-primary" href="/setup">
							<span>Set up project</span>
							<Icon name="arrow-right" size={16} />
						</a>
						<button
							type="button"
							class="btn btn-secondary"
							disabled={tryingSample}
							onclick={handleTrySampleChapter}
						>
							<span>{tryingSample ? 'Preparing sample…' : 'Try with a sample chapter'}</span>
						</button>
					</div>
				</section>

				<section aria-labelledby="chapters-locked-title" class="chapters-section">
					<div class="section-head">
						<h2 id="chapters-locked-title">Your Chapters</h2>
						<span class="section-meta">0 of 5 Ready</span>
					</div>
					<ol class="chapters-grid">
						{#each PREVIEW_CHAPTERS as ch (ch.number)}
							<li>
								<a class="chapter-tile locked" href="/setup" title={ch.title}>
									<div class="tile-top">
										<span class="tile-num">Ch {ch.number}</span>
										<StatusBadge status="not_started" />
									</div>
									<strong class="tile-title" title={ch.title}>{ch.title}</strong>
								</a>
							</li>
						{/each}
					</ol>
				</section>
			{:else}
				<div class="dashboard-stack">
					<div class="home-top-row">
						<div class="hero-area fade-item" style="--stagger: 1">
						<p class="col-label">Your Next Step</p>

						{#if summary.isDefenseReady}
							<section
								class="hero-card hero-defense-ready"
								aria-labelledby="next-step-title"
							>
								{#if showConfetti}
									<div class="celebration-burst" aria-hidden="true">
										<span class="spark s1"></span>
										<span class="spark s2"></span>
										<span class="spark s3"></span>
										<span class="spark s4"></span>
										<span class="spark s5"></span>
										<span class="spark s6"></span>
									</div>
								{/if}

								<div class="defense-head">
									<span class="defense-icon" aria-hidden="true">
										<Icon name="cap" size={22} />
									</span>
									<span class="defense-pill">ALL 5 CHAPTERS APPROVED</span>
								</div>

								<h2 id="next-step-title">You're ready for your defense</h2>
								<p class="defense-desc">
									Every chapter is approved with zero open review notes. Build your complete defense
									pack in one click:
								</p>

								<ul class="defense-includes">
									<li>Defense slides outline (.pptx)</li>
									<li>15 mock panel questions (.pdf &amp; .docx)</li>
									<li>Final readiness checklist (.pdf)</li>
								</ul>

								<div class="hero-actions">
									<button
										type="button"
										class="btn btn-defense-primary"
										disabled={downloadingPack}
										onclick={handleBuildDefensePack}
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
										onclick={handleDownloadReadinessReport}
									>
										<span>{downloadingReport ? 'Downloading…' : 'Download readiness report'}</span>
									</button>
								</div>
							</section>
						{:else if summary.allChaptersApproved && summary.openNotesCount > 0}
							<section class="hero-card" aria-labelledby="next-step-title">
								<span class="chapter-pill">ALMOST THERE</span>
								<h2 id="next-step-title">
									Almost there: {summary.openNotesCount} open
									{summary.openNotesCount === 1 ? 'note' : 'notes'}
								</h2>
								<p class="hero-desc">
									All five chapters are marked ready, but there are still unresolved review notes to
									clear before you are fully defense-ready.
								</p>
								<div class="hero-actions">
									<a
										class="btn btn-primary"
										href={summary.nextOpenNote
											? `/chapters/${summary.nextOpenNote.chapterId}/results`
											: '/defense-prep'}
									>
										<span>Review open notes</span>
										<Icon name="arrow-right" size={16} />
									</a>
									<a class="btn btn-secondary" href="/defense-prep">
										<span>Open Defense Prep</span>
									</a>
									<a class="btn btn-secondary" href="/compile">
										<Icon name="download" size={16} />
										<span>Download full project</span>
									</a>
								</div>
							</section>
						{:else if nextChapter}
							<section class="hero-card" aria-labelledby="next-step-title">
								<span class="chapter-pill">
									CHAPTER {nextChapter.number}: {nextChapter.title.toUpperCase()}
								</span>
								<h2 id="next-step-title">
									{#if nextChapter.status === 'needs_fixes'}
										Let's polish Chapter {nextChapter.number}
									{:else if nextChapter.status === 'not_started'}
										Start Chapter {nextChapter.number}
									{:else}
										Continue Chapter {nextChapter.number}
									{/if}
								</h2>
								<p class="hero-desc">
									{#if nextChapter.status === 'needs_fixes' && activeReport}
										Your draft has {activeReport.issues.length}
										{activeReport.issues.length === 1 ? 'note' : 'quick notes'} from Dr. AI before
										it's ready for your supervisor.
									{:else if nextChapter.status === 'not_started'}
										Upload your Word (.docx) or PDF draft so Dr. AI can score it against academic
										standards and highlight concrete improvements.
									{:else}
										Your latest draft is saved. Review feedback or upload an updated version
										anytime.
									{/if}
								</p>
								<div class="hero-actions">
									{#if nextChapter.status === 'needs_fixes'}
										<a class="btn btn-primary" href={`/chapters/${nextChapter.id}/results`}>
											<span>
												Review {activeReport ? activeReport.issues.length : ''} Quick Notes
											</span>
											<Icon name="arrow-right" size={16} />
										</a>
										<a class="btn btn-secondary" href={`/chapters/${nextChapter.id}/upload`}>
											<Icon name="paperclip" size={16} />
											<span>Upload New Draft (.docx / .pdf)</span>
										</a>
									{:else}
										<a class="btn btn-primary" href={`/chapters/${nextChapter.id}/upload`}>
											<Icon name="paperclip" size={16} />
											<span>Upload Chapter {nextChapter.number} (.docx / .pdf)</span>
										</a>
									{/if}
									<a class="btn btn-secondary" href="/compile">
										<Icon name="download" size={16} />
										<span>Download full project</span>
									</a>
								</div>
								<p class="hero-footnote">
									Recommended ready score: 75% · Stored privately under your account
								</p>
							</section>
						{/if}
					</div>

					<aside class="coach-col fade-item" style="--stagger: 2" aria-label="Dr. AI Coach spotlight">
						<p class="col-label">AI Coach</p>
						<section class="card coach-card">
							<div class="coach-head">
								<span class="coach-icon"><Icon name="coach" size={20} /></span>
								<strong>Dr. AI</strong>
								<span class="coach-mode">
									<Icon name="sparkle" size={12} />
									<span>Academic Coach</span>
								</span>
							</div>

							{#if summary.isDefenseReady || coachNote === null}
								<div class="coach-bubble coach-clear coach-note-in">
									<strong>No open notes</strong>
									<p>
										All chapters are approved and every review note is cleared. Ask Dr. AI to
										rehearse defense questions anytime.
									</p>
								</div>
								<div class="coach-actions">
									<a class="btn btn-primary coach-btn" href="/defense-prep">
										<span>Open Defense Prep</span>
										<Icon name="arrow-right" size={16} />
									</a>
								</div>
							{:else if tipDismissed}
								<div class="coach-bubble coach-note-in">
									<p>Nice work! Open Dr. AI anytime you want step-by-step help on a section.</p>
								</div>
								<div class="coach-actions">
									<a class="btn btn-primary coach-btn" href={`/coach?chapter=${coachNote.chapterId}`}>
										<span>Open Dr. AI</span>
										<Icon name="arrow-right" size={16} />
									</a>
								</div>
							{:else}
								<div class={['coach-bubble', 'coach-note-in', { 'tip-striking': tipStriking }]}>
									<p>{coachNote.text}</p>
								</div>
								<div class="coach-actions">
									<a class="btn btn-primary coach-btn" href={`/coach?chapter=${coachNote.chapterId}`}>
										<span>Show me how</span>
										<Icon name="arrow-right" size={16} />
									</a>
									<button
										type="button"
										class="btn btn-ghost coach-btn"
										disabled={tipStriking}
										onclick={handleMarkTipDone}
									>
										Mark done
									</button>
								</div>
							{/if}
						</section>
					</aside>
					</div>

					<section class="chapters-section" aria-labelledby="chapters-title">
						<div class="section-head">
							<h2 id="chapters-title">Your Chapters</h2>
							<span class="section-meta">
								{summary.readyCount} of {summary.totalChapters} Ready · {displayReadinessPct}%
							</span>
						</div>

						<ol class="chapters-grid">
							{#each project.chapters as ch, idx (ch.id)}
								<li class="fade-item" style={`--stagger: ${idx + 2}`}>
									<a class="chapter-tile" href={chapterHref(ch)} title={ch.title}>
										<div class="tile-top">
											<span class="tile-num">Ch {ch.number}</span>
											<StatusBadge status={ch.status} />
										</div>
										<strong class="tile-title" title={ch.title}>{ch.title}</strong>
										{#if isChapterInProgress(ch.status)}
											<div class="tile-progress">
												<div class="tile-bar" aria-hidden="true">
													<span class="tile-bar-fill" style={`width: ${chapterProgress(ch)}%`}></span>
												</div>
												<span class="tile-pct">{chapterProgress(ch)}%</span>
											</div>
										{/if}
									</a>
								</li>
							{/each}
						</ol>
					</section>
				</div>
			{/if}
		</AsyncState>
	{/if}
</div>

<style>
	.home-container {
		width: 100%;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-5);
	}
	.fade-item {
		animation: pv-fade-up 260ms var(--ease-out) both;
		animation-delay: calc(var(--stagger, 0) * 60ms);
	}
	.greeting-block {
		text-align: center;
		max-width: var(--prose-max);
		margin: 0 auto;
	}
	.greeting-block h1 {
		font-size: var(--text-2xl);
		margin-bottom: var(--space-2);
	}
	.subtitle {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.col-label {
		margin: 0 0 var(--space-2);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--color-text-muted);
	}
	/* Row 1: Next Step (left) + Dr. AI Coach (right, fixed 360px on >= 1024px); stacked below 1024px.
	   Row 2: Your Chapters as its own full-width section OUTSIDE Row 1. */
	.dashboard-stack {
		width: 100%;
		min-width: 0;
		display: block;
	}
	.home-top-row {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--space-6);
		align-items: start;
		width: 100%;
		min-width: 0;
	}
	.hero-area {
		min-width: 0;
	}
	.coach-col {
		min-width: 0;
	}
	.chapters-section {
		margin-top: var(--space-6);
		min-width: 0;
		width: 100%;
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
	}
	.hero-card {
		width: 100%;
		min-width: 0;
		background: var(--gradient-hero);
		border: 1px solid var(--color-pill-border);
		border-radius: var(--radius-xl);
		padding: var(--space-6);
		box-shadow: var(--shadow-hero);
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.hero-defense-ready {
		position: relative;
		overflow: hidden;
		background: var(--gradient-defense-ready);
		border-color: var(--color-primary-700);
		color: var(--color-text-on-primary);
		box-shadow: var(--shadow-lg);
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
		width: 36px;
		height: 36px;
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
		color: var(--color-text-on-primary);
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
	.celebration-burst {
		position: absolute;
		top: 24px;
		left: 40px;
		pointer-events: none;
	}
	.spark {
		position: absolute;
		width: 7px;
		height: 7px;
		border-radius: 2px;
		animation: pv-confetti-burst 380ms var(--ease-out) both;
	}
	.spark.s1 {
		background: var(--color-surface);
		--tx: -28px;
		--ty: -22px;
		--rot: -40deg;
	}
	.spark.s2 {
		background: var(--color-success-50);
		--tx: 26px;
		--ty: -26px;
		--rot: 55deg;
		animation-delay: 40ms;
	}
	.spark.s3 {
		background: var(--color-warning-200);
		--tx: -14px;
		--ty: -32px;
		--rot: 80deg;
		animation-delay: 60ms;
	}
	.spark.s4 {
		background: var(--color-primary-200);
		--tx: 34px;
		--ty: -8px;
		--rot: -65deg;
		animation-delay: 80ms;
	}
	.spark.s5 {
		background: var(--color-surface);
		--tx: -34px;
		--ty: -4px;
		--rot: 35deg;
		animation-delay: 50ms;
	}
	.spark.s6 {
		background: var(--color-warning-200);
		--tx: 12px;
		--ty: -34px;
		--rot: -30deg;
		animation-delay: 90ms;
	}
	.chapter-pill {
		align-self: flex-start;
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		background: var(--color-pill-bg);
		border: 1px solid var(--color-pill-border);
		color: var(--color-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		letter-spacing: 0.04em;
	}
	.hero-card h2 {
		font-size: var(--text-xl);
		margin: 0;
	}
	.hero-desc {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-neutral-700);
		max-width: var(--prose-max);
	}
	.hero-actions {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		margin-top: var(--space-1);
	}
	.hero-footnote {
		margin: 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
		text-align: center;
	}
	.coach-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
		border-radius: var(--radius-xl);
		box-shadow: var(--shadow-md);
		min-width: 0;
	}
	.coach-head {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		flex-wrap: wrap;
		font-size: var(--text-sm);
	}
	.coach-icon {
		display: grid;
		place-items: center;
		color: var(--color-primary);
	}
	.coach-mode {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		margin-left: auto;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.coach-bubble {
		padding: var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-coach-bubble);
		font-size: var(--text-sm);
		color: var(--color-text);
		line-height: var(--leading-normal);
	}
	.coach-clear {
		background: var(--color-success-50);
		color: var(--color-success-700);
	}
	.coach-clear strong {
		display: block;
		margin-bottom: var(--space-1);
	}
	.coach-bubble p {
		margin: 0;
	}
	.coach-note-in {
		animation: pv-fade-up var(--duration-base) var(--ease-out) both;
		transition:
			opacity var(--duration-base) var(--ease-out),
			transform var(--duration-base) var(--ease-out);
	}
	.tip-striking {
		opacity: 0.45;
		text-decoration: line-through;
		transform: translateX(4px);
	}
	.coach-actions {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.coach-btn {
		width: 100%;
	}
	.section-head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: var(--space-3);
	}
	.section-head h2 {
		font-size: var(--text-base);
		font-weight: var(--weight-bold);
		margin: 0;
	}
	.section-meta {
		font-size: var(--text-xs);
		font-weight: var(--weight-medium);
		color: var(--color-text-muted);
	}
	/* Equal-width wrapping grid with 16px gaps and min-width: 0 on all children. */
	.chapters-grid {
		list-style: none;
		margin: 0;
		padding: 0;
		width: 100%;
		max-width: 100%;
		min-width: 0;
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(100%, 190px), 1fr));
		gap: var(--space-4);
	}
	.chapters-grid li {
		display: flex;
		width: 100%;
		max-width: 100%;
		min-width: 0;
	}
	.chapter-tile {
		flex: 1;
		width: 100%;
		max-width: 100%;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		min-height: 120px;
		padding: var(--space-4);
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-lg);
		box-shadow: var(--shadow-sm);
		text-decoration: none;
		color: var(--color-text);
		transition:
			border-color var(--duration-fast) var(--ease-out),
			box-shadow var(--duration-fast) var(--ease-out),
			transform var(--duration-fast) var(--ease-out);
	}
	.chapter-tile.locked {
		border-style: dashed;
	}
	.chapter-tile:hover {
		border-style: solid;
		border-color: var(--color-primary-300);
		box-shadow: var(--shadow-md);
		transform: translateY(-1px);
	}
	.tile-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-2);
	}
	.tile-num {
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		color: var(--color-text-muted);
		white-space: nowrap;
	}
	/* Titles wrap cleanly onto two or more lines with no clipping. */
	.tile-title {
		font-size: var(--text-sm);
		font-weight: var(--weight-semibold);
		line-height: 1.35;
		white-space: normal;
		overflow-wrap: anywhere;
		word-break: break-word;
		max-width: 100%;
	}
	.tile-progress {
		margin-top: auto;
		display: flex;
		align-items: center;
		gap: var(--space-2);
	}
	.tile-bar {
		flex: 1;
		height: 6px;
		border-radius: var(--radius-full);
		background: var(--color-surface-muted);
		overflow: hidden;
	}
	.tile-bar-fill {
		display: block;
		height: 100%;
		border-radius: var(--radius-full);
		background: var(--color-primary);
		transition: width var(--duration-slow) var(--ease-out);
	}
	.tile-pct {
		font-size: var(--text-xs);
		font-weight: var(--weight-bold);
		color: var(--color-primary);
		white-space: nowrap;
	}
	@media (min-width: 640px) {
		.hero-actions {
			flex-direction: row;
			flex-wrap: wrap;
		}
		.hero-footnote {
			text-align: left;
		}
	}
	@media (min-width: 1024px) {
		.greeting-block h1 {
			font-size: var(--text-3xl);
		}
		.home-top-row {
			grid-template-columns: minmax(0, 1fr) 360px;
			gap: var(--space-6);
			align-items: start;
		}
		.chapters-section {
			margin-top: var(--space-8);
		}
	}
</style>
