<script lang="ts">
	import { goto } from '$app/navigation';
	import { onMount } from 'svelte';
	import { api } from '$lib/api/client';
	import FlowHeader from '$lib/components/FlowHeader.svelte';
	import { auth } from '$lib/stores/auth.svelte';

	let step = $state<1 | 2>(1);
	let topic = $state('');
	let school = $state('');
	let department = $state('');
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
			const cfg = await api.getPublicConfig();
			if (cfg.default_chapter_titles.length === 5) {
				chapterTitles = cfg.default_chapter_titles.map((c) => c.title);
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
		step = 2;
	}

	async function submitProject(event: SubmitEvent) {
		event.preventDefault();
		error = '';
		busy = true;
		try {
			await api.createProject({
				topic: topic.trim(),
				school: school.trim(),
				department: department.trim(),
				supervisor_name: supervisorName.trim(),
				chapter_titles: chapterTitles.map((t) => t.trim())
			});
			await goto('/chapters');
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not save your project. Please try again.';
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Project setup · ProjectVetter AI</title></svelte:head>

<FlowHeader title="Set up your project" step={step} totalSteps={2} backHref="/" />

{#if auth.ready && !auth.isSignedIn}
	<section class="card">
		<p>Please sign in first before setting up your project.</p>
		<a class="btn btn-primary" href="/login">Sign in</a>
	</section>
{:else}
	<section class="card setup-card">
		{#if error}
			<p class="banner banner-error" role="alert">{error}</p>
		{/if}

		{#if step === 1}
			<form onsubmit={nextStep}>
				<div class="field">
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
					<label for="supervisor">Supervisor name (optional)</label>
					<input
						id="supervisor"
						type="text"
						bind:value={supervisorName}
						placeholder="e.g. Dr. Amina Bello"
					/>
				</div>

				<button type="submit" class="btn btn-primary full">Continue to chapters</button>
			</form>
		{:else}
			<p class="step-note">
				These are the standard five chapters. Rename any of them if your department uses different titles.
			</p>
			<form onsubmit={submitProject}>
				{#each [0, 1, 2, 3, 4] as i (i)}
					<div class="field">
						<label for={`ch-${i + 1}`}>Chapter {i + 1}</label>
						<input id={`ch-${i + 1}`} type="text" bind:value={chapterTitles[i]} required minlength="2" />
					</div>
				{/each}
				<div class="actions">
					<button type="submit" class="btn btn-primary full" disabled={busy}>
						{busy ? 'Creating project…' : 'Save project'}
					</button>
					<button type="button" class="btn btn-secondary full" onclick={() => (step = 1)}>
						Back to project details
					</button>
				</div>
			</form>
		{/if}
	</section>
{/if}

<style>
	.setup-card {
		max-width: 560px;
	}
	.step-note {
		color: var(--color-text-muted);
		margin-bottom: var(--space-5);
	}
	.full {
		width: 100%;
	}
	.actions {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
</style>
