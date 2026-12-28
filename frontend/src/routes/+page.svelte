<script lang="ts">
	import { api } from '$lib/api/client';
	import type { Chapter, Profile, Project, VettingReport } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import { auth } from '$lib/stores/auth.svelte';

	const PREVIEW_CHAPTERS = [
		{ number: 1, title: 'Introduction' },
		{ number: 2, title: 'Literature Review' },
		{ number: 3, title: 'Methodology' },
		{ number: 4, title: 'Data & Results' },
		{ number: 5, title: 'Conclusion' }
	] as const;

	let status = $state<AsyncStatus>('loading');
	let project = $state<Project | null>(null);
	let profile = $state<Profile | null>(null);
	let activeReport = $state<VettingReport | null>(null);
	let tipDismissed = $state(false);
	let tipStriking = $state(false);
	let errorMessage = $state('');
	let displayReadinessPct = $state(0);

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

	const readyCount = $derived(
		project ? project.chapters.filter((c) => c.status === 'ready').length : 0
	);

	const totalChapters = $derived(project?.chapters.length ?? 5);
	const allReady = $derived(project !== null && totalChapters > 0 && readyCount === totalChapters);

	const readinessPct = $derived.by(() => {
		if (!project || project.chapters.length === 0) return 0;
		const sum = project.chapters.reduce((acc, ch) => acc + chapterProgress(ch), 0);
		return Math.round(sum / project.chapters.length);
	});

	$effect(() => {
		const target = readinessPct;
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

	const nextChapter = $derived<Chapter | null>(
		project ? (project.chapters.find((c) => c.status !== 'ready') ?? null) : null
	);

	const dynamicSubtitle = $derived.by(() => {
		if (!project) return "Let's set up your project";
		if (allReady) return "You're ready for your defense";
		if (nextChapter) {
			if (nextChapter.status === 'needs_fixes') {
				const count =
					activeReport && activeReport.chapter_id === nextChapter.id
						? activeReport.issues.length
						: 0;
				if (count > 0) {
					return `Chapter ${nextChapter.number} has ${count} ${count === 1 ? 'note' : 'notes'} waiting`;
				}
				return `Chapter ${nextChapter.number} has notes waiting`;
			}
			if (nextChapter.status === 'vetting') {
				return `Dr. AI is reviewing Chapter ${nextChapter.number}`;
			}
			if (nextChapter.status === 'uploaded') {
				return `Chapter ${nextChapter.number} is uploaded and ready for review`;
			}
			if (readyCount > 0) {
				return `${readyCount} of ${totalChapters} chapters ready — up next: Chapter ${nextChapter.number}`;
			}
			return `Start by uploading Chapter ${nextChapter.number}: ${nextChapter.title}`;
		}
		return project.topic;
	});

	function handleMarkTipDone() {
		if (tipStriking || tipDismissed) return;
		tipStriking = true;
		window.setTimeout(() => {
			tipDismissed = true;
			tipStriking = false;
		}, 240);
	}

	function chapterProgress(ch: Chapter): number {
		if (ch.status === 'ready') return 100;
		if (ch.status === 'needs_fixes') {
			if (activeReport && activeReport.chapter_id === ch.id) {
				return Math.max(15, Math.min(95, activeReport.overall_score));
			}
			return 55;
		}
		if (ch.status === 'vetting') return 40;
		if (ch.status === 'uploaded') return 30;
		return 0;
	}

	function chapterShortStatus(ch: Chapter): string {
		if (ch.status === 'ready') return 'Ready';
		if (ch.status === 'needs_fixes') {
			if (activeReport && activeReport.chapter_id === ch.id && activeReport.issues.length > 0) {
				return `Needs ${activeReport.issues.length} ${activeReport.issues.length === 1 ? 'Fix' : 'Fixes'}`;
			}
			return 'Needs fixes';
		}
		if (ch.status === 'vetting') return 'Reviewing…';
		if (ch.status === 'uploaded') return 'Pending Review';
		if (nextChapter && ch.id === nextChapter.id) return 'Ready to upload';
		return 'Up Next';
	}

	function chapterHref(ch: Chapter): string {
		if (ch.status === 'needs_fixes' || ch.status === 'ready') {
			return `/chapters/${ch.id}/results`;
		}
		return `/chapters/${ch.id}/upload`;
	}

	async function load() {
		if (!auth.ready) return;
		if (!auth.isSignedIn) {
			project = null;
			profile = null;
			activeReport = null;
			status = 'empty';
			return;
		}
		status = 'loading';
		errorMessage = '';
		try {
			const [proj, prof] = await Promise.all([
				api.getCurrentProject(),
				api.getProfile().catch(() => null)
			]);
			project = proj;
			profile = prof;
			activeReport = null;
			tipDismissed = false;

			const focus = proj?.chapters.find((c) => c.status !== 'ready') ?? proj?.chapters[0] ?? null;
			if (focus && (focus.status === 'needs_fixes' || focus.status === 'ready')) {
				activeReport = await api.getLatestReport(focus.id).catch(() => null);
			}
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

	const coachTip = $derived.by(() => {
		if (activeReport && activeReport.issues.length > 0) {
			const top = activeReport.issues[0];
			return `Hey! One quick thing to strengthen in Chapter ${nextChapter?.number ?? 1} — ${top.suggested_fix}`;
		}
		if (nextChapter) {
			return `Ready when you are! Upload your Chapter ${nextChapter.number} (.docx or .pdf) draft and I'll check it against your department's academic standards before your supervisor sees it.`;
		}
		return 'All five chapters are marked ready! Head to Defense Prep to review your Final Submission checklist.';
	});
</script>

<svelte:head><title>Overview · ProjectVetter AI</title></svelte:head>

<div class="home-container">
	{#if !auth.ready}
		<AsyncState status="loading" />
	{:else if !auth.isSignedIn}
		<div class="greeting-block fade-item" style="--stagger: 0">
			<h1>{timeGreeting()}</h1>
			<p class="subtitle">
				Get each chapter of your final-year project reviewed by Dr. AI before it reaches your
				supervisor.
			</p>
		</div>

		<section class="hero-card fade-item" style="--stagger: 1" aria-labelledby="next-step-title">
			<span class="chapter-pill">YOUR NEXT STEP</span>
			<h2 id="next-step-title">Sign in to start your project</h2>
			<p class="hero-desc">
				Upload a chapter (.docx or .pdf), receive a clear score and concrete fixes, and polish your
				draft with confidence before submitting to your lecturer.
			</p>
			<div class="hero-actions">
				<a class="btn btn-primary" href="/login">
					<span>Sign in to get started</span>
					<Icon name="arrow-right" size={16} />
				</a>
			</div>
		</section>

		<section aria-labelledby="chapters-preview-title" class="chapters-section">
			<div class="section-head">
				<h2 id="chapters-preview-title">Your Chapters</h2>
				<span class="section-meta">0 of 5 Ready</span>
			</div>
			<ol class="chapters-grid">
				{#each PREVIEW_CHAPTERS as ch (ch.number)}
					<li>
						<a class="chapter-tile locked" href="/login">
							<div class="tile-left">
								<span class="status-dot not_started" aria-hidden="true"></span>
								<div class="tile-text">
									<span class="tile-num">Ch {ch.number}</span>
									<strong class="tile-title">{ch.title}</strong>
									<span class="tile-status-inline not_started">Sign in to start</span>
								</div>
							</div>
							<div class="tile-right">
								<div class="tile-meta-row">
									<span class="tile-status-pill not_started">Up next</span>
								</div>
								<div class="tile-bar" aria-hidden="true">
									<span class="tile-bar-fill" style="width: 0%"></span>
								</div>
							</div>
						</a>
					</li>
				{/each}
			</ol>
		</section>
	{:else}
		<AsyncState {status} {errorMessage} onretry={load}>
			<div class="greeting-block fade-item" style="--stagger: 0">
				<h1>{greetingHeading}</h1>
				<p class="subtitle">{dynamicSubtitle}</p>
			</div>

			{#if !project}
				<section class="hero-card fade-item" style="--stagger: 1" aria-labelledby="next-step-title">
					<span class="chapter-pill">YOUR NEXT STEP</span>
					<h2 id="next-step-title">Set up your project</h2>
					<p class="hero-desc">
						Tell us your project topic, school, and department so Dr. AI can tailor its feedback to
						your academic requirements. It takes about two minutes.
					</p>
					<div class="hero-actions">
						<a class="btn btn-primary" href="/setup">
							<span>Set up project</span>
							<Icon name="arrow-right" size={16} />
						</a>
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
								<a class="chapter-tile locked" href="/setup">
									<div class="tile-left">
										<span class="status-dot not_started" aria-hidden="true"></span>
										<div class="tile-text">
											<span class="tile-num">Ch {ch.number}</span>
											<strong class="tile-title">{ch.title}</strong>
											<span class="tile-status-inline not_started">Up next</span>
										</div>
									</div>
									<div class="tile-right">
										<div class="tile-meta-row">
											<span class="tile-status-pill not_started">Up next</span>
										</div>
										<div class="tile-bar" aria-hidden="true">
											<span class="tile-bar-fill" style="width: 0%"></span>
										</div>
									</div>
								</a>
							</li>
						{/each}
					</ol>
				</section>
			{:else}
				<div class="dashboard-grid">
					<div class="hero-area fade-item" style="--stagger: 1">
						<p class="col-label">Your Next Step</p>
						<section class={['hero-card', { 'hero-celebrate': allReady }]} aria-labelledby="next-step-title">
							{#if nextChapter}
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
										it's ready for your supervisor. You're doing great — almost there.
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
								</div>
								<p class="hero-footnote">
									Recommended ready score: 75% · Stored privately under your account
								</p>
							{:else}
								<div class="celebration-burst" aria-hidden="true">
									<span class="spark s1"></span>
									<span class="spark s2"></span>
									<span class="spark s3"></span>
									<span class="spark s4"></span>
									<span class="spark s5"></span>
									<span class="spark s6"></span>
								</div>
								<span class="chapter-pill pill-ready">ALL 5 CHAPTERS READY</span>
								<h2 id="next-step-title">Your project is ready for Defense Prep</h2>
								<p class="hero-desc">
									Every chapter is marked ready. Open Defense Prep to review your final readiness
									checklist.
								</p>
								<div class="hero-actions">
									<a class="btn btn-primary" href="/defense-prep">
										<span>Open Defense Prep</span>
										<Icon name="arrow-right" size={16} />
									</a>
								</div>
							{/if}
						</section>
					</div>

					<aside class="coach-col fade-item" style="--stagger: 2" aria-label="Dr. AI Coach spotlight">
						<section class="card coach-card">
							<div class="coach-head">
								<span class="coach-icon"><Icon name="coach" size={20} /></span>
								<strong>AI Coach · Dr. AI</strong>
								<span class="coach-mode">
									<Icon name="sparkle" size={12} />
									<span>Academic Coach</span>
								</span>
							</div>

							{#if tipDismissed}
								<div class="coach-bubble coach-note-in">
									<p>Nice work! Open Dr. AI anytime you want step-by-step help on a section.</p>
								</div>
							{:else}
								<div class={['coach-bubble', 'coach-note-in', { 'tip-striking': tipStriking }]}>
									<p>{coachTip}</p>
								</div>
							{/if}

							<div class="coach-actions">
								<a
									class="btn btn-primary coach-btn"
									href={nextChapter ? `/coach?chapter=${nextChapter.id}` : '/coach'}
								>
									<span>Show me how</span>
									<Icon name="arrow-right" size={16} />
								</a>
								{#if !tipDismissed}
									<button
										type="button"
										class="btn btn-ghost coach-btn"
										disabled={tipStriking}
										onclick={handleMarkTipDone}
									>
										Mark done
									</button>
								{/if}
							</div>
						</section>
					</aside>

					<section class="chapters-section" aria-labelledby="chapters-title">
						<div class="section-head">
							<h2 id="chapters-title">Your Chapters</h2>
							<span class="section-meta">
								{readyCount} of {project.chapters.length} Ready · {displayReadinessPct}%
							</span>
						</div>

						<ol class="chapters-grid">
							{#each project.chapters as ch, idx (ch.id)}
								<li class="fade-item" style={`--stagger: ${idx + 2}`}>
									<a class="chapter-tile" href={chapterHref(ch)}>
										<div class="tile-left">
											<span class={['status-dot', ch.status]} aria-hidden="true">
												{#if ch.status === 'ready'}
													<Icon name="check" size={13} />
												{/if}
											</span>
											<div class="tile-text">
												<span class="tile-num">Ch {ch.number}</span>
												<strong class="tile-title">{ch.title}</strong>
												<span class={['tile-status-inline', ch.status]}>
													{chapterShortStatus(ch)}
												</span>
											</div>
										</div>
										<div class="tile-right">
											<div class="tile-meta-row">
												<span class={['tile-status-pill', ch.status]}>
													{chapterShortStatus(ch)}
												</span>
												{#if chapterProgress(ch) > 0}
													<span class="tile-pct">{chapterProgress(ch)}%</span>
												{/if}
											</div>
											<div class="tile-bar" aria-hidden="true">
												<span
													class={['tile-bar-fill', ch.status]}
													style={`width: ${chapterProgress(ch)}%`}
												></span>
											</div>
										</div>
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
		display: flex;
		flex-direction: column;
		gap: var(--space-5);
	}
	.fade-item {
		animation: pv-fade-up 260ms var(--ease-out) both;
		animation-delay: calc(var(--stagger, 0) * 60ms);
	}
	.hero-celebrate {
		position: relative;
		overflow: hidden;
	}
	.celebration-burst {
		position: absolute;
		top: 22px;
		left: 92px;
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
		background: var(--color-primary-500);
		--tx: -28px;
		--ty: -22px;
		--rot: -40deg;
	}
	.spark.s2 {
		background: var(--color-success-600);
		--tx: 26px;
		--ty: -26px;
		--rot: 55deg;
		animation-delay: 40ms;
	}
	.spark.s3 {
		background: var(--color-warning-500);
		--tx: -14px;
		--ty: -32px;
		--rot: 80deg;
		animation-delay: 60ms;
	}
	.spark.s4 {
		background: var(--color-primary-300);
		--tx: 34px;
		--ty: -8px;
		--rot: -65deg;
		animation-delay: 80ms;
	}
	.spark.s5 {
		background: var(--color-success-600);
		--tx: -34px;
		--ty: -4px;
		--rot: 35deg;
		animation-delay: 50ms;
	}
	.spark.s6 {
		background: var(--color-warning-500);
		--tx: 12px;
		--ty: -34px;
		--rot: -30deg;
		animation-delay: 90ms;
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
		display: none;
		margin: 0 0 var(--space-2);
		font-size: var(--text-sm);
		font-weight: var(--weight-semibold);
		color: var(--color-text);
	}
	.dashboard-grid {
		display: grid;
		grid-template-columns: 1fr;
		grid-template-areas:
			'hero'
			'coach'
			'chapters';
		gap: var(--space-5);
		align-items: start;
	}
	.hero-area {
		grid-area: hero;
		min-width: 0;
	}
	.coach-col {
		grid-area: coach;
		min-width: 0;
	}
	.chapters-section {
		grid-area: chapters;
		min-width: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.hero-card {
		width: 100%;
		background: var(--gradient-hero);
		border: 1px solid var(--color-pill-border);
		border-radius: var(--radius-xl);
		padding: var(--space-6);
		box-shadow: var(--shadow-hero);
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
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
	.pill-ready {
		background: var(--color-success-50);
		border-color: var(--color-success-50);
		color: var(--color-success-700);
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
	.coach-bubble p {
		margin: 0;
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
	.chapters-grid {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		grid-template-columns: 1fr;
		gap: var(--space-3);
	}
	.chapters-grid li {
		display: flex;
	}
	.chapter-tile {
		flex: 1;
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-3);
		padding: var(--space-4);
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-lg);
		box-shadow: var(--shadow-sm);
		text-decoration: none;
		color: var(--color-text);
		transition:
			border-color var(--duration-fast),
			box-shadow var(--duration-fast),
			transform var(--duration-fast);
	}
	.chapter-tile.locked {
		border-style: dashed;
		background: var(--color-surface);
	}
	.chapter-tile:hover {
		border-style: solid;
		border-color: var(--color-primary-300);
		box-shadow: var(--shadow-md);
		transform: translateY(-1px);
	}
	.tile-left {
		display: flex;
		align-items: center;
		gap: var(--space-3);
		min-width: 0;
	}
	.status-dot {
		flex-shrink: 0;
		display: grid;
		place-items: center;
		width: 24px;
		height: 24px;
		border-radius: var(--radius-full);
		background: var(--color-surface-muted);
		border: 2px solid var(--color-border);
	}
	.status-dot.ready {
		background: var(--color-primary);
		border-color: var(--color-primary);
		color: var(--color-text-on-primary);
	}
	.status-dot.needs_fixes {
		background: var(--color-warning-500);
		border-color: var(--color-warning-200);
	}
	.status-dot.uploaded,
	.status-dot.vetting {
		background: var(--color-primary-200);
		border-color: var(--color-primary-50);
	}
	.tile-text {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.tile-num {
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.tile-title {
		font-size: var(--text-sm);
		font-weight: var(--weight-semibold);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.tile-status-inline {
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.tile-status-inline.needs_fixes {
		color: var(--color-warning-700);
		font-weight: var(--weight-medium);
	}
	.tile-right {
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		gap: 6px;
		min-width: 96px;
		flex-shrink: 0;
	}
	.tile-meta-row {
		display: flex;
		align-items: center;
		gap: var(--space-2);
	}
	.tile-status-pill {
		display: none;
		padding: 3px 8px;
		border-radius: var(--radius-full);
		font-size: 0.7rem;
		font-weight: var(--weight-semibold);
		white-space: nowrap;
	}
	.tile-status-pill.ready {
		background: var(--color-primary-soft);
		color: var(--color-primary);
	}
	.tile-status-pill.needs_fixes {
		background: var(--color-warning-50);
		color: var(--color-warning-700);
	}
	.tile-status-pill.not_started,
	.tile-status-pill.uploaded,
	.tile-status-pill.vetting {
		background: var(--color-surface-muted);
		color: var(--color-neutral-700);
	}
	.tile-pct {
		font-size: var(--text-xs);
		font-weight: var(--weight-bold);
		color: var(--color-primary);
	}
	.tile-bar {
		width: 96px;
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
	@media (min-width: 640px) {
		.hero-actions {
			flex-direction: row;
			flex-wrap: wrap;
		}
		.hero-footnote {
			text-align: left;
		}
		.chapters-grid {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}
	@media (min-width: 1024px) {
		.greeting-block h1 {
			font-size: var(--text-3xl);
		}
		.col-label {
			display: block;
		}
		.dashboard-grid {
			grid-template-columns: minmax(0, 1.65fr) minmax(290px, 1fr);
			grid-template-areas:
				'hero coach'
				'chapters coach';
			gap: var(--space-5);
		}
		.coach-col {
			padding-top: calc(var(--text-sm) + var(--space-3));
		}
		.chapters-grid {
			grid-template-columns: repeat(5, minmax(0, 1fr));
			gap: var(--space-3);
			align-items: stretch;
		}
		.chapter-tile {
			height: 100%;
			flex-direction: column;
			align-items: stretch;
			justify-content: space-between;
			min-height: 128px;
			padding: var(--space-4) var(--space-3);
		}
		.tile-left {
			flex-direction: column;
			align-items: flex-start;
			gap: var(--space-1);
		}
		.status-dot,
		.tile-status-inline,
		.tile-pct {
			display: none;
		}
		.tile-title {
			white-space: normal;
			display: -webkit-box;
			line-clamp: 2;
			-webkit-line-clamp: 2;
			-webkit-box-orient: vertical;
		}
		.tile-right {
			align-items: stretch;
			min-width: 0;
			width: 100%;
			margin-top: var(--space-3);
		}
		.tile-status-pill {
			display: inline-flex;
			align-self: flex-start;
		}
		.tile-bar {
			width: 100%;
		}
	}
</style>
