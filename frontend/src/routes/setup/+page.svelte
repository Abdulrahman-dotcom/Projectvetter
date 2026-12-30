<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { trackEvent } from '$lib/analytics';
	import { api } from '$lib/api/client';
	import FormShell from '$lib/components/FormShell.svelte';
	import WizardActions from '$lib/components/WizardActions.svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { toast } from '$lib/stores/toast.svelte';
	import { workspace } from '$lib/stores/workspace.svelte';

	const CITATION_STYLES = ['APA 7th', 'Harvard', 'IEEE', 'MLA', 'Chicago'] as const;

	let step = $state<1 | 2>(1);
	let preferredName = $state('');
	let topic = $state('');
	let school = $state('');
	let department = $state('');
	let citationStyle = $state<string>('APA 7th');
	let supervisorName = $state('');
	let chapterTitles = $state<string[]>([
		'Introduction',
		'Literature Review',
		'Methodology',
		'Results and Discussion',
		'Summary, Conclusion and Recommendations'
	]);
	let busy = $state(false);
	let error = $state('');

	onMount(async () => {
		try {
			const [cfg, prof] = await Promise.all([
				api.getPublicConfig().catch(() => null),
				auth.isSignedIn ? api.getProfile().catch(() => null) : Promise.resolve(null)
			]);
			if (cfg && cfg.default_chapter_titles.length === 5) {
				chapterTitles = cfg.default_chapter_titles.map((c) => c.title);
			}
			if (prof?.full_name?.trim()) {
				preferredName = prof.full_name.trim();
			}
		} catch {
			// Keep sensible defaults if config fetch fails.
		}
	});

	function nextStep(event: SubmitEvent) {
		event.preventDefault();
		error = '';
		if (topic.trim().length < 5) {
			error = 'Please enter your full project topic.';
			return;
		}
		if (school.trim().length < 2 || department.trim().length < 2) {
			error = 'Please enter your institution and department.';
			return;
		}
		step = 2;
	}

	async function submitProject(event: SubmitEvent) {
		event.preventDefault();
		error = '';
		busy = true;
		try {
			const cleanName = preferredName.trim();
			if (cleanName) {
				await api.updateProfile({ full_name: cleanName }).catch(() => null);
			}
			await api.createProject({
				topic: topic.trim(),
				school: school.trim(),
				department: department.trim(),
				supervisor_name: supervisorName.trim(),
				chapter_titles: chapterTitles.map((t) => t.trim())
			});
			await workspace.refresh();
			trackEvent('project_created');
			toast.show('Project saved! Upload your first chapter to get started.');
			await goto('/chapters');
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not save your project. Please try again.';
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Project setup · ProjectVetter AI</title></svelte:head>

<FormShell title="Set up your project" {step} totalSteps={2} backHref="/">
	{#if auth.ready && !auth.isSignedIn}
		<section class="card setup-card">
			<p>Please sign in first before setting up your project.</p>
			<div class="actions-row">
				<a class="btn btn-primary action-primary" href="/login">Sign in</a>
			</div>
		</section>
	{:else}
		<section class="card setup-card">
			{#if error}
				<p class="banner banner-error" role="alert">{error}</p>
			{/if}

			{#if step === 1}
				<div class="section-intro">
					<h2>Project details</h2>
					<p class="step-note">
						Tell Dr. AI about your research so feedback matches your department's expectations.
					</p>
				</div>

				<form onsubmit={nextStep}>
					<div class="form-grid">
						<div class="field span-2">
							<label for="preferred-name">What should we call you? (optional)</label>
							<input
								id="preferred-name"
								type="text"
								bind:value={preferredName}
								autocomplete="name"
								placeholder="e.g. Ada"
								maxlength="120"
							/>
							<p class="help">Used for your personal greeting on the Home screen.</p>
						</div>

						<div class="field span-2">
							<label for="topic">Project topic</label>
							<input
								id="topic"
								type="text"
								bind:value={topic}
								placeholder="e.g. Solar Microgrids for Small Businesses in Kano"
								required
								minlength="5"
							/>
							<p class="help">You can update this later if your supervisor adjusts the wording.</p>
						</div>

						<div class="field">
							<label for="school">University / Polytechnic</label>
							<input
								id="school"
								type="text"
								bind:value={school}
								placeholder="e.g. University of Lagos"
								required
								minlength="2"
							/>
						</div>

						<div class="field">
							<label for="department">Department</label>
							<input
								id="department"
								type="text"
								bind:value={department}
								placeholder="e.g. Computer Science"
								required
								minlength="2"
							/>
						</div>

						<div class="field">
							<label for="citation-style">Citation style</label>
							<select id="citation-style" bind:value={citationStyle}>
								{#each CITATION_STYLES as style (style)}
									<option value={style}>{style}</option>
								{/each}
							</select>
						</div>

						<div class="field">
							<label for="supervisor">Supervisor name (optional)</label>
							<input
								id="supervisor"
								type="text"
								bind:value={supervisorName}
								placeholder="e.g. Dr. Amina Bello"
							/>
						</div>
					</div>

					<WizardActions
						backLabel="Back"
						backHref="/"
						primaryLabel="Continue to chapters"
					/>
				</form>
			{:else}
				<div class="section-intro">
					<h2>Chapter titles</h2>
					<p class="step-note">
						These are the standard five chapters. Rename any of them if your department uses
						different titles.
					</p>
				</div>

				<form onsubmit={submitProject}>
					<div class="form-grid">
						{#each [0, 1, 2, 3, 4] as i (i)}
							<div class={['field', { 'span-2': i === 4 }]}>
								<label for={`ch-${i + 1}`}>Chapter {i + 1}</label>
								<input
									id={`ch-${i + 1}`}
									type="text"
									bind:value={chapterTitles[i]}
									required
									minlength="2"
								/>
							</div>
						{/each}
					</div>

					<WizardActions
						backLabel="Back to project details"
						onback={() => (step = 1)}
						primaryLabel={busy ? 'Creating project…' : 'Save project'}
						primaryDisabled={busy}
					/>
				</form>
			{/if}
		</section>
	{/if}
</FormShell>

<style>
	.setup-card {
		width: 100%;
		border-radius: var(--radius-xl);
		box-shadow: var(--shadow-md);
		padding: var(--space-5);
	}
	.section-intro {
		margin-bottom: var(--space-5);
	}
	.section-intro h2 {
		font-size: var(--text-lg);
		margin: 0 0 var(--space-1);
	}
	.step-note {
		color: var(--color-text-muted);
		font-size: var(--text-sm);
		margin: 0;
	}
	.form-grid {
		display: grid;
		grid-template-columns: 1fr;
		row-gap: var(--space-5);
		column-gap: var(--space-6);
		margin-bottom: var(--space-6);
	}
	.form-grid .field {
		margin-bottom: 0;
	}
	/* Mobile: stacked vertically with primary action on top, both full width. */
	.actions-row {
		display: flex;
		flex-direction: column-reverse;
		gap: var(--space-3);
		padding-top: var(--space-4);
		border-top: 1px solid var(--color-border);
	}
	.actions-row .btn {
		width: 100%;
	}
	@media (min-width: 768px) {
		.setup-card {
			padding: var(--space-6);
		}
		.form-grid {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
		.span-2 {
			grid-column: 1 / -1;
		}
		.actions-row {
			flex-direction: row;
			justify-content: flex-end;
			align-items: center;
		}
		.actions-row .btn {
			width: auto;
			min-width: 140px;
		}
	}
</style>
