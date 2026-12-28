<script lang="ts">
	import Icon from './Icon.svelte';

	const STEPS = [
		{
			num: '1',
			title: 'Set up your 5 chapters',
			desc: 'Enter your project topic, school, and department once. ProjectVetter organises Chapters 1 to 5 for you.'
		},
		{
			num: '2',
			title: 'Upload Word (.docx) or PDF',
			desc: 'Drop a chapter draft and get a clear readiness score, prioritised review notes, and rule-based citation checks.'
		},
		{
			num: '3',
			title: 'Fix notes & prepare for defense',
			desc: 'Resolve each note, re-upload improved versions, and export your Defense Prep slides outline, mock questions, and readiness report.'
		}
	];

	const FAQS = [
		{
			q: 'Is my work safe?',
			a: 'Yes. Your uploaded chapters are stored in private per-user storage protected by row-level security. Other students cannot view your drafts, and you can export or permanently delete your account and files anytime from Account.'
		},
		{
			q: 'Does Dr. AI write my project for me?',
			a: 'No. Dr. AI reviews your structure, clarity, methodology alignment, and citations, then explains what to improve in 2–3 sentences. You stay the author of your work.'
		},
		{
			q: 'Does it replace my supervisor?',
			a: 'No. ProjectVetter AI is a pre-supervisor that helps you catch structural gaps, weak objectives, and citation errors before you submit to your real lecturer.'
		},
		{
			q: 'Does it work on mobile?',
			a: 'Yes. It is designed for Nigerian students on phones and laptops, works cleanly on 3G/4G, and can be installed to your Android home screen as a lightweight app.'
		},
		{
			q: 'Which file formats are supported?',
			a: 'Text-based Word (.docx) and PDF (.pdf) files up to 10 MB. Legacy .doc files and scanned image-only PDFs are detected and rejected with a clear message.'
		}
	];
</script>

<div class="landing">
	<section class="hero card" aria-labelledby="landing-hero-title">
		<span class="eyebrow-pill">AI Pre-Supervisor for Nigerian Final-Year Students</span>
		<h1 id="landing-hero-title">
			Review your final-year project before your supervisor sees it
		</h1>
		<p class="hero-sub">
			Upload your Word (<code>.docx</code>) or PDF chapters, get structured Dr. AI feedback and
			citation checks in minutes, and walk into your defense prepared.
		</p>
		<div class="hero-cta">
			<a class="btn btn-primary cta-main" href="/login?mode=signup">
				<span>Create free account</span>
				<Icon name="arrow-right" size={16} />
			</a>
			<a class="btn btn-secondary" href="/login">
				<span>Sign in</span>
			</a>
		</div>
		<p class="hero-note">
			No credit card required · Try with a sample chapter in under a minute after signing up.
		</p>
	</section>

	<section class="section" aria-labelledby="how-title">
		<div class="sec-head">
			<h2 id="how-title">How it works in 3 simple steps</h2>
		</div>
		<ol class="steps-grid">
			{#each STEPS as item (item.num)}
				<li class="card step-card">
					<span class="step-num" aria-hidden="true">{item.num}</span>
					<h3>{item.title}</h3>
					<p>{item.desc}</p>
				</li>
			{/each}
		</ol>
	</section>

	<section class="section split-grid" aria-labelledby="free-title">
		<article class="card info-card">
			<h2 id="free-title">What is free today</h2>
			<p class="muted">Honest free access for final-year students — no hidden charges.</p>
			<ul class="check-list">
				<li><Icon name="check" size={16} /><span>Full 5-chapter project workspace (.docx &amp; .pdf)</span></li>
				<li><Icon name="check" size={16} /><span>Daily Dr. AI chapter reviews &amp; coaching messages</span></li>
				<li><Icon name="check" size={16} /><span>Rule-based citation &amp; reference list checks</span></li>
				<li><Icon name="check" size={16} /><span>Defense Prep exports (PDF, DOCX, PPTX, ZIP)</span></li>
			</ul>
			<p class="future-note">
				Future Pro plan (higher daily limits &amp; extra tools) — coming later. No payments are
				collected today.
			</p>
		</article>

		<article class="card info-card">
			<h2>Our privacy &amp; integrity promise</h2>
			<p class="muted">Built to respect your research and your university's rules.</p>
			<ul class="check-list">
				<li><Icon name="shield" size={16} /><span>Private per-user storage — nobody else can see your chapters</span></li>
				<li><Icon name="shield" size={16} /><span>You keep full ownership of every file you upload</span></li>
				<li><Icon name="shield" size={16} /><span>Export your data or delete your account &amp; files anytime</span></li>
				<li><Icon name="shield" size={16} /><span>Dr. AI reviews your work — it never writes it for you</span></li>
			</ul>
			<p class="future-note">
				Read our plain-English <a href="/privacy">Privacy Policy</a> and
				<a href="/terms">Terms of Use</a>.
			</p>
		</article>
	</section>

	<section class="section" aria-labelledby="faq-title">
		<div class="sec-head">
			<h2 id="faq-title">Frequently asked questions</h2>
		</div>
		<div class="faq-list">
			{#each FAQS as item (item.q)}
				<details class="card faq-item">
					<summary>{item.q}</summary>
					<p>{item.a}</p>
				</details>
			{/each}
		</div>
	</section>

	<section class="bottom-cta card" aria-labelledby="bottom-cta-title">
		<h2 id="bottom-cta-title">Ready to tighten Chapter 1 before your next meeting?</h2>
		<p>Create your free account in 30 seconds — or test Dr. AI with a built-in sample chapter.</p>
		<a class="btn btn-primary cta-main" href="/login?mode=signup">
			<span>Sign up free</span>
			<Icon name="arrow-right" size={16} />
		</a>
	</section>
</div>

<style>
	.landing {
		display: flex;
		flex-direction: column;
		gap: var(--space-8);
		max-width: 64rem;
		margin: 0 auto;
	}
	.hero {
		text-align: center;
		align-items: center;
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
		padding: var(--space-8) var(--space-6);
		background: linear-gradient(180deg, var(--color-primary-soft) 0%, var(--color-surface) 58%);
	}
	.eyebrow-pill {
		display: inline-flex;
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-pill);
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		color: var(--color-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
	}
	.hero h1 {
		margin: 0;
		font-size: clamp(1.75rem, 4vw, 2.5rem);
		line-height: 1.18;
		max-width: 40rem;
		color: var(--color-text);
	}
	.hero-sub {
		margin: 0;
		max-width: 38rem;
		color: var(--color-text-muted);
		font-size: var(--text-base);
		line-height: 1.6;
	}
	.hero-cta {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: var(--space-3);
		margin-top: var(--space-1);
	}
	.cta-main {
		min-height: 48px;
		padding-inline: var(--space-6);
	}
	.hero-note {
		margin: 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.section {
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
	}
	.sec-head h2 {
		margin: 0;
		font-size: var(--text-xl);
		text-align: center;
	}
	.steps-grid {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		grid-template-columns: 1fr;
		gap: var(--space-4);
	}
	@media (min-width: 768px) {
		.steps-grid {
			grid-template-columns: repeat(3, minmax(0, 1fr));
		}
	}
	.step-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.step-num {
		width: 36px;
		height: 36px;
		border-radius: var(--radius-pill);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		display: inline-flex;
		align-items: center;
		justify-content: center;
		font-weight: var(--weight-bold);
	}
	.step-card h3 {
		margin: 0;
		font-size: var(--text-base);
	}
	.step-card p {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
		line-height: 1.55;
	}
	.split-grid {
		display: grid;
		grid-template-columns: 1fr;
		gap: var(--space-4);
	}
	@media (min-width: 768px) {
		.split-grid {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}
	.info-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.info-card h2 {
		margin: 0;
		font-size: var(--text-lg);
	}
	.muted {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.check-list {
		list-style: none;
		margin: 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
		font-size: var(--text-sm);
	}
	.check-list li {
		display: flex;
		align-items: flex-start;
		gap: var(--space-2);
		color: var(--color-text);
	}
	.check-list li :global(svg) {
		color: var(--color-primary);
		flex-shrink: 0;
		margin-top: 2px;
	}
	.future-note {
		margin: auto 0 0;
		padding-top: var(--space-3);
		border-top: 1px solid var(--color-border);
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.faq-list {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		max-width: 48rem;
		width: 100%;
		margin: 0 auto;
	}
	.faq-item {
		padding: var(--space-4);
	}
	.faq-item summary {
		cursor: pointer;
		font-weight: var(--weight-semibold);
		color: var(--color-text);
		min-height: 44px;
		display: flex;
		align-items: center;
	}
	.faq-item p {
		margin: var(--space-2) 0 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
		line-height: 1.6;
	}
	.bottom-cta {
		text-align: center;
		align-items: center;
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		padding: var(--space-6);
	}
	.bottom-cta h2 {
		margin: 0;
		font-size: var(--text-xl);
	}
	.bottom-cta p {
		margin: 0;
		color: var(--color-text-muted);
		font-size: var(--text-sm);
	}
</style>
