<script lang="ts">
	import FlowHeader from '$lib/components/FlowHeader.svelte';
</script>

<svelte:head><title>Privacy Policy · ProjectVetter AI</title></svelte:head>

<div class="legal-wrap">
	<FlowHeader title="Privacy Policy" backHref="/" />
	<article class="card legal-card">
		<div class="draft-note" role="note">
			<strong>Draft for pre-launch review:</strong> This Privacy Policy is a plain-English draft for
			Nigerian university students. Before public launch, the operator should have it reviewed by a
			qualified legal or data-protection professional against the
			<strong>Nigeria Data Protection Act (NDPA) 2023</strong>. This draft does not constitute legal
			advice or a claim of formal legal certification.
		</div>

		<p class="updated">Last updated: December 2026</p>

		<section>
			<h2>1. What data we collect</h2>
			<p>We only collect what is needed to run ProjectVetter AI for your account:</p>
			<ul>
				<li>
					<strong>Account details:</strong> your email address, unique username, and optional first
					name, university/school, department, and phone number if you choose to add them.
				</li>
				<li>
					<strong>Project &amp; chapter files:</strong> your project title, setup answers, and the
					<code>.docx</code> or <code>.pdf</code> chapter drafts you upload.
				</li>
				<li>
					<strong>Review &amp; coaching records:</strong> Dr. AI review notes, chapter scores,
					defense preparation outputs, and your Dr. AI chat messages.
				</li>
				<li>
					<strong>Usage counts:</strong> daily counts of chapter reviews and Dr. AI messages so we
					can enforce fair daily limits and show your usage meter.
				</li>
			</ul>
		</section>

		<section>
			<h2>2. Why we collect it</h2>
			<p>
				We use your data strictly to sign you in, reset your password if requested, review your
				uploaded chapters, generate your Defense Prep exports, and keep your workspace private and
				reliable. We do not sell your personal information or your academic work.
			</p>
		</section>

		<section>
			<h2>3. How your chapters are stored &amp; AI processing</h2>
			<ul>
				<li>
					<strong>Private storage:</strong> Uploaded chapters are stored in a private per-user
					storage bucket protected by row-level security. Other students cannot view or download
					your files.
				</li>
				<li>
					<strong>AI review processing:</strong> When you request a chapter review or ask Dr. AI a
					question, the relevant chapter text is sent to our AI provider (Google Gemini API) solely
					to generate your feedback. ProjectVetter AI does not train its own AI models on your
					chapters. Under Google's Gemini API terms, prompts sent through a paid Gemini API billing
					account are not used to train Google's models; if the operator runs on a free-tier API
					key, Google's unpaid-service terms may allow Google to review inputs to improve its
					products.
				</li>
				<li>
					<strong>Guidance only:</strong> Dr. AI provides structured pre-supervision guidance — it
					does not write your project for you and is not a grade or a guarantee of supervisor
					approval.
				</li>
			</ul>
		</section>

		<section>
			<h2>4. Who processes your data</h2>
			<p>To run ProjectVetter AI, your data is processed by these infrastructure providers:</p>
			<ul>
				<li>
					<strong>Supabase</strong> — authentication, Postgres database, and private file storage.
				</li>
				<li><strong>Vercel</strong> — web application hosting.</li>
				<li><strong>Render</strong> — backend API and document compilation hosting.</li>
				<li>
					<strong>Google (Gemini API)</strong> — AI chapter review and Dr. AI coaching responses
					(when live AI is enabled).
				</li>
			</ul>
		</section>

		<section>
			<h2>5. How long we keep your data</h2>
			<p>
				We keep your account, project, uploaded chapter versions, and review notes while your
				account remains active so you can track revisions from Chapter 1 through Defense Prep. You
				can delete your account at any time; when you do, we permanently remove your profile,
				project, review notes, and uploaded chapter files from private storage.
			</p>
		</section>

		<section>
			<h2>6. Your control: export, delete &amp; support</h2>
			<ul>
				<li>
					<strong>Export your data:</strong> Go to <a href="/account">Account</a> and click
					<strong>Export my data</strong> to download a JSON copy of your profile, project, and
					latest chapter reviews.
				</li>
				<li>
					<strong>Delete your account:</strong> Go to <a href="/account">Account</a> →
					<strong>Danger zone</strong> → <strong>Delete account</strong> and type
					<code>DELETE</code> to permanently erase your account, notes, and uploaded files.
				</li>
				<li>
					<strong>Contact support:</strong> For privacy questions or manual deletion help, contact
					<code>support@projectvetter.com</code> (replace with the operator's active support email
					before launch).
				</li>
			</ul>
		</section>

		<p class="cross-link">
			Also read our <a href="/terms">Terms of Use</a>.
		</p>
	</article>
</div>

<style>
	.legal-wrap {
		max-width: 48rem;
		margin: 0 auto;
	}
	.legal-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-5);
		line-height: 1.65;
	}
	.draft-note {
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font-size: var(--text-sm);
	}
	.updated {
		margin: 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	section {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	h2 {
		margin: 0;
		font-size: var(--text-lg);
		color: var(--color-text);
	}
	p {
		margin: 0;
		color: var(--color-text-muted);
	}
	ul {
		margin: 0;
		padding-left: var(--space-5);
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
		color: var(--color-text-muted);
	}
	.cross-link {
		padding-top: var(--space-3);
		border-top: 1px solid var(--color-border);
		font-size: var(--text-sm);
	}
</style>
