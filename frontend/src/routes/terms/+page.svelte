<script lang="ts">
	import FlowHeader from '$lib/components/FlowHeader.svelte';
</script>

<svelte:head><title>Terms of Use · ProjectVetter AI</title></svelte:head>

<div class="legal-wrap">
	<FlowHeader title="Terms of Use" backHref="/" />
	<article class="card legal-card">
		<div class="draft-note" role="note">
			<strong>Draft for pre-launch review:</strong> These Terms of Use are a plain-English draft for
			Nigerian university students. Before public launch, the operator should have them reviewed by a
			qualified legal professional in Nigeria (including alignment with the
			<strong>Nigeria Data Protection Act (NDPA) 2023</strong>).
		</div>

		<p class="updated">Last updated: December 2026</p>

		<section>
			<h2>1. What ProjectVetter AI is</h2>
			<p>
				ProjectVetter AI is an AI pre-supervision and defense-preparation assistant designed to help
				final-year students review their project chapters before submitting to a human supervisor.
			</p>
			<ul>
				<li>
					<strong>Guidance, not a guarantee:</strong> Scores, review notes, and mock panel questions
					are study guidance only. They are not an official grade and do not guarantee supervisor or
					examination panel approval.
				</li>
				<li>
					<strong>We do not write your project:</strong> Dr. AI critiques structure, clarity,
					alignment, and citations so you can revise your own work. You remain solely responsible
					for your research, writing, references, and your university's academic integrity rules.
				</li>
			</ul>
		</section>

		<section>
			<h2>2. Your account &amp; fair use</h2>
			<ul>
				<li>Keep your login credentials private and provide a valid email for password resets.</li>
				<li>
					Daily limits apply to chapter reviews and Dr. AI messages so the service stays fast and
					accessible for all students.
				</li>
				<li>
					Do not upload malicious files, attempt to access other users' data, or abuse automated
					requests against the platform.
				</li>
			</ul>
		</section>

		<section>
			<h2>3. Your content &amp; ownership</h2>
			<p>
				You keep full ownership of every chapter and document you upload. By uploading a file, you
				confirm you have permission to use it and grant ProjectVetter AI permission solely to store,
				extract text from, and review that file for your account.
			</p>
		</section>

		<section>
			<h2>4. Privacy, data export &amp; deletion</h2>
			<p>
				How we handle your personal data and uploaded chapters is explained in our
				<a href="/privacy">Privacy Policy</a>. You can export your data or permanently delete your
				account and uploaded files at any time from the <a href="/account">Account</a> page.
			</p>
		</section>

		<section>
			<h2>5. Service availability &amp; contact</h2>
			<p>
				ProjectVetter AI is provided "as is" and may occasionally pause for maintenance or updates.
				Always keep your own backup copies of your project chapters. For support or questions about
				these terms, contact <code>support@projectvetter.com</code> (replace with the operator's
				active support email before launch).
			</p>
		</section>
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
</style>
