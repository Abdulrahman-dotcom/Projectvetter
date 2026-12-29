<script lang="ts">
	import { trackEvent } from '$lib/analytics';
	import { api } from '$lib/api/client';
	import type {
		CompilePreview,
		CompileTemplateId,
		Project,
		SignatoryItem
	} from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import FlowHeader from '$lib/components/FlowHeader.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { toast } from '$lib/stores/toast.svelte';
	import { workspace } from '$lib/stores/workspace.svelte';

	let status = $state<AsyncStatus>('loading');
	let errorMessage = $state('');
	let project = $state<Project | null>(null);
	let preview = $state<CompilePreview | null>(null);

	// Editable Project Details form
	let topic = $state('');
	let studentFullName = $state('');
	let matricNumber = $state('');
	let department = $state('');
	let faculty = $state('');
	let school = $state('');
	let degree = $state('B.Sc.');
	let supervisorName = $state('');
	let submissionMonth = $state('');
	let submissionYear = $state('');
	let dedication = $state('');
	let acknowledgements = $state('');
	let abstractText = $state('');
	let signatories = $state<SignatoryItem[]>([]);
	let selectedTemplate = $state<CompileTemplateId>('academic_1_5');

	let savingDetails = $state(false);
	let saveError = $state('');
	let compilingFormat = $state<'docx' | 'pdf' | null>(null);
	let compileError = $state('');

	function hydrateForm(p: Project, fallbackName: string) {
		topic = p.topic ?? '';
		studentFullName = p.student_full_name || fallbackName || '';
		matricNumber = p.matric_number ?? '';
		department = p.department ?? '';
		faculty = p.faculty ?? '';
		school = p.school ?? '';
		degree = p.degree || 'B.Sc.';
		supervisorName = p.supervisor_name ?? '';
		submissionMonth = p.submission_month ?? '';
		submissionYear = p.submission_year ?? String(new Date().getFullYear());
		dedication = p.dedication ?? '';
		acknowledgements = p.acknowledgements ?? '';
		abstractText = p.abstract ?? '';
		selectedTemplate = p.compile_template ?? 'academic_1_5';
		signatories =
			p.signatories && p.signatories.length > 0
				? p.signatories.map((s) => ({ name: s.name, role: s.role }))
				: [
						{ name: p.supervisor_name || '', role: 'Project Supervisor' },
						{ name: '', role: 'Head of Department' }
					];
	}

	async function load() {
		if (!auth.ready) return;
		if (!auth.isSignedIn) {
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
			if (!proj) {
				preview = null;
				status = 'empty';
				return;
			}
			const prev = await api.getCompilePreview(proj.id);
			preview = prev;
			hydrateForm(prev.project, prof?.full_name ?? '');
			status = 'ready';
		} catch (err) {
			errorMessage =
				err instanceof Error ? err.message : 'Could not load project compilation settings.';
			status = 'error';
		}
	}

	$effect(() => {
		if (auth.ready) {
			void auth.session;
			void load();
		}
	});

	function addSignatory() {
		if (signatories.length >= 6) return;
		signatories = [...signatories, { name: '', role: '' }];
	}

	function removeSignatory(index: number) {
		signatories = signatories.filter((_, idx) => idx !== index);
	}

	async function handleSaveDetails(event: SubmitEvent) {
		event.preventDefault();
		if (!project) return;
		savingDetails = true;
		saveError = '';
		try {
			const cleanSigs = signatories
				.map((s) => ({ name: s.name.trim(), role: s.role.trim() }))
				.filter((s) => s.name || s.role);
			const updated = await api.updateProject(project.id, {
				topic: topic.trim(),
				student_full_name: studentFullName.trim(),
				matric_number: matricNumber.trim(),
				department: department.trim(),
				faculty: faculty.trim(),
				school: school.trim(),
				degree: degree.trim() || 'B.Sc.',
				supervisor_name: supervisorName.trim(),
				submission_month: submissionMonth.trim(),
				submission_year: submissionYear.trim(),
				dedication: dedication.trim(),
				acknowledgements: acknowledgements.trim(),
				abstract: abstractText.trim(),
				signatories: cleanSigs,
				compile_template: selectedTemplate
			});
			project = updated;
			workspace.setProject(updated);
			preview = await api.getCompilePreview(updated.id);
			toast.show('Project details saved.', 'success');
		} catch (err) {
			saveError = err instanceof Error ? err.message : 'Could not save your project details.';
		} finally {
			savingDetails = false;
		}
	}

	async function handleCompile(format: 'docx' | 'pdf') {
		if (!project || !preview || compilingFormat) return;
		compilingFormat = format;
		compileError = '';
		try {
			const userPart = auth.session?.username || 'student';
			const filename = await api.downloadCompiledProject(
				project.id,
				format,
				selectedTemplate,
				`ProjectVetter_${userPart}_FullProject.${format}`
			);
			trackEvent('export_downloaded', { export_format: `compile-${format}` });
			toast.show(`Downloaded ${filename}`, 'success');
		} catch (err) {
			compileError =
				err instanceof Error ? err.message : 'Could not compile your project right now.';
			toast.show(compileError, 'error');
		} finally {
			compilingFormat = null;
		}
	}
</script>

<svelte:head><title>Compile Full Project · ProjectVetter AI</title></svelte:head>

<div class="compile-page">
	<FlowHeader title="Compile Full Project" backHref="/defense-prep" />

	{#if !auth.ready}
		<AsyncState status="loading" />
	{:else if !auth.isSignedIn}
		<AsyncState
			status="empty"
			emptyTitle="Sign in to compile your full project"
			emptyMessage="Merge your five uploaded chapters and front matter into one clean Word or PDF report."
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
			emptyTitle="Set up your project first"
			emptyMessage="Create your project and upload all five chapters before compiling the full write-up."
		>
			{#snippet emptyAction()}
				<a class="btn btn-primary" href="/setup">Set up project</a>
			{/snippet}

			{#if preview && project}
				<div class="compile-layout">
					<!-- Preview & Checklist Card -->
					<section class="card preview-card" aria-labelledby="preview-heading">
						<div class="card-head">
							<div>
								<h2 id="preview-heading">Compilation Checklist</h2>
								<p class="muted">
									Estimated length: <strong>~{preview.estimated_pages} pages</strong>
								</p>
							</div>
							{#if preview.is_draft}
								<span class="draft-badge">DRAFT</span>
							{:else if preview.has_all_five_chapters}
								<span class="ready-badge">READY TO COMPILE</span>
							{/if}
						</div>

						{#if preview.warnings.length > 0}
							<div class="warnings-box" role="alert">
								{#each preview.warnings as warn (warn)}
									<p class="warn-line">
										<Icon name="alert" size={16} />
										<span>{warn}</span>
									</p>
								{/each}
							</div>
						{/if}

						<ul class="sections-list">
							{#each preview.sections as sec (sec.key)}
								<li class="sec-row">
									<span class={['sec-dot', { included: sec.included }]} aria-hidden="true">
										{sec.included ? '✓' : '○'}
									</span>
									<div class="sec-copy">
										<strong>{sec.label}</strong>
										{#if !sec.included && sec.optional}
											<span class="sec-hint">
												{sec.missing_hint} — <a href="#optional-pages">Add text</a>
											</span>
										{:else if !sec.included && sec.key === 'chapters'}
											<span class="sec-hint">
												<a href="/chapters">Upload remaining chapters</a>
											</span>
										{/if}
									</div>
								</li>
							{/each}
						</ul>

						{#if compileError}
							<p class="banner banner-error" role="alert">{compileError}</p>
						{/if}

						<div class="download-actions">
							<button
								type="button"
								class="btn btn-primary"
								disabled={!preview.can_compile_docx || compilingFormat !== null}
								onclick={() => handleCompile('docx')}
							>
								<Icon name="download" size={16} />
								<span>
									{compilingFormat === 'docx' ? 'Compiling Word…' : 'Download Word (.docx)'}
								</span>
							</button>

							<button
								type="button"
								class="btn btn-secondary"
								disabled={!preview.can_compile_pdf || compilingFormat !== null}
								onclick={() => handleCompile('pdf')}
							>
								<Icon name="download" size={16} />
								<span>
									{compilingFormat === 'pdf' ? 'Compiling PDF…' : 'Download PDF (.pdf)'}
								</span>
							</button>
						</div>

						{#if !preview.can_compile_docx && preview.docx_disabled_reason}
							<p class="disabled-note">{preview.docx_disabled_reason}</p>
						{/if}
						{#if !preview.can_compile_pdf && preview.pdf_disabled_reason && preview.pdf_disabled_reason !== preview.docx_disabled_reason}
							<p class="disabled-note">{preview.pdf_disabled_reason}</p>
						{/if}
						<p class="guideline-note">
							Your chapter wording is preserved word-for-word. Check your department's guideline
							before final binding.
						</p>
					</section>

					<!-- Project Details Form -->
					<section class="card details-card" aria-labelledby="details-heading">
						<h2 id="details-heading">Project Details &amp; Formatting</h2>
						<p class="muted">
							Prefilled from your setup. Save any changes to update your cover, declaration,
							certification, and optional front-matter pages.
						</p>

						{#if saveError}
							<p class="banner banner-error" role="alert">{saveError}</p>
						{/if}

						<form onsubmit={handleSaveDetails} novalidate>
							<div class="fields-grid">
								<div class="field full">
									<label for="c-topic">Project title</label>
									<input id="c-topic" type="text" bind:value={topic} required />
								</div>

								<div class="field">
									<label for="c-student">Student full name</label>
									<input
										id="c-student"
										type="text"
										bind:value={studentFullName}
										placeholder="e.g. Adaeze Okafor"
									/>
								</div>

								<div class="field">
									<label for="c-matric">Matric / Registration number</label>
									<input
										id="c-matric"
										type="text"
										bind:value={matricNumber}
										placeholder="e.g. 190405012"
									/>
								</div>

								<div class="field">
									<label for="c-dept">Department</label>
									<input id="c-dept" type="text" bind:value={department} />
								</div>

								<div class="field">
									<label for="c-faculty">Faculty</label>
									<input
										id="c-faculty"
										type="text"
										bind:value={faculty}
										placeholder="e.g. Engineering / Science"
									/>
								</div>

								<div class="field">
									<label for="c-school">Institution</label>
									<input id="c-school" type="text" bind:value={school} />
								</div>

								<div class="field">
									<label for="c-degree">Degree</label>
									<input
										id="c-degree"
										type="text"
										bind:value={degree}
										placeholder="B.Sc., HND, B.Tech, B.Eng."
									/>
								</div>

								<div class="field">
									<label for="c-supervisor">Supervisor name</label>
									<input id="c-supervisor" type="text" bind:value={supervisorName} />
								</div>

								<div class="field-pair">
									<div class="field">
										<label for="c-month">Submission month</label>
										<input
											id="c-month"
											type="text"
											bind:value={submissionMonth}
											placeholder="e.g. October"
										/>
									</div>
									<div class="field">
										<label for="c-year">Year</label>
										<input
											id="c-year"
											type="text"
											bind:value={submissionYear}
											placeholder="e.g. 2026"
										/>
									</div>
								</div>
							</div>

							<fieldset class="template-group">
								<legend>Formatting template (check your department's guideline)</legend>
								{#each preview.templates as tpl (tpl.id)}
									<label class="tpl-option">
										<input
											type="radio"
											name="compile_template"
											value={tpl.id}
											bind:group={selectedTemplate}
										/>
										<div>
											<strong>{tpl.label}</strong>
											<span>{tpl.description}</span>
										</div>
									</label>
								{/each}
							</fieldset>

							<div class="sub-section">
								<div class="sub-head">
									<h3>Certification Signatories</h3>
									{#if signatories.length < 6}
										<button type="button" class="btn btn-secondary btn-sm" onclick={addSignatory}>
											Add signatory
										</button>
									{/if}
								</div>
								{#each signatories as sig, idx (idx)}
									<div class="sig-row">
										<input
											type="text"
											bind:value={sig.name}
											placeholder="Name (e.g. Dr. A. Bello)"
											aria-label={`Signatory ${idx + 1} name`}
										/>
										<input
											type="text"
											bind:value={sig.role}
											placeholder="Role (e.g. Project Supervisor)"
											aria-label={`Signatory ${idx + 1} role`}
										/>
										<button
											type="button"
											class="btn btn-ghost btn-sm"
											onclick={() => removeSignatory(idx)}
											aria-label={`Remove signatory ${idx + 1}`}
										>
											Remove
										</button>
									</div>
								{/each}
							</div>

							<div id="optional-pages" class="sub-section">
								<h3>Optional Front-Matter Pages (your own text — never AI-generated)</h3>
								<p class="muted">Leave any box empty to skip that page cleanly (no blank pages).</p>

								<div class="field">
									<label for="c-dedication">Dedication (optional)</label>
									<textarea
										id="c-dedication"
										rows="3"
										bind:value={dedication}
										placeholder="Optional dedication written by you..."
									></textarea>
								</div>

								<div class="field">
									<label for="c-ack">Acknowledgements (optional)</label>
									<textarea
										id="c-ack"
										rows="4"
										bind:value={acknowledgements}
										placeholder="Optional acknowledgements written by you..."
									></textarea>
								</div>

								<div class="field">
									<label for="c-abstract">Abstract (optional)</label>
									<textarea
										id="c-abstract"
										rows="5"
										bind:value={abstractText}
										placeholder="Optional abstract written by you..."
									></textarea>
								</div>
							</div>

							<div class="form-actions">
								<button type="submit" class="btn btn-primary" disabled={savingDetails}>
									{savingDetails ? 'Saving details…' : 'Save project details'}
								</button>
							</div>
						</form>
					</section>
				</div>
			{/if}
		</AsyncState>
	{/if}
</div>

<style>
	.compile-page {
		max-width: 56rem;
		margin: 0 auto;
		width: 100%;
		min-width: 0;
	}
	.compile-layout {
		display: flex;
		flex-direction: column;
		gap: var(--space-6);
		width: 100%;
		min-width: 0;
	}
	.preview-card,
	.details-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
		min-width: 0;
	}
	.card-head {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-start;
		justify-content: space-between;
		gap: var(--space-3);
	}
	.card-head h2,
	.details-card h2 {
		margin: 0;
		font-size: var(--text-lg);
	}
	.muted {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.draft-badge {
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		background: var(--color-warning-50);
		color: var(--color-warning-700);
		font-size: var(--text-xs);
		font-weight: var(--weight-bold);
	}
	.ready-badge {
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		background: var(--color-success-50);
		color: var(--color-success-700);
		font-size: var(--text-xs);
		font-weight: var(--weight-bold);
	}
	.warnings-box {
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-warning-50);
		color: var(--color-warning-700);
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.warn-line {
		margin: 0;
		display: flex;
		align-items: flex-start;
		gap: var(--space-2);
		font-size: var(--text-sm);
	}
	.sections-list {
		list-style: none;
		margin: 0;
		padding: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.sec-row {
		display: flex;
		align-items: flex-start;
		gap: var(--space-2);
		font-size: var(--text-sm);
	}
	.sec-dot {
		width: 22px;
		height: 22px;
		border-radius: var(--radius-full);
		display: inline-grid;
		place-items: center;
		font-size: var(--text-xs);
		font-weight: var(--weight-bold);
		background: var(--color-surface-muted);
		color: var(--color-text-muted);
		flex-shrink: 0;
	}
	.sec-dot.included {
		background: var(--color-success-50);
		color: var(--color-success-700);
	}
	.sec-copy {
		display: flex;
		flex-direction: column;
		gap: 2px;
		min-width: 0;
	}
	.sec-hint {
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.download-actions {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	@media (min-width: 640px) {
		.download-actions {
			flex-direction: row;
			flex-wrap: wrap;
		}
	}
	.disabled-note {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-warning-700);
	}
	.guideline-note {
		margin: 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	form {
		display: flex;
		flex-direction: column;
		gap: var(--space-5);
	}
	.fields-grid {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--space-4);
	}
	@media (min-width: 768px) {
		.fields-grid {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
		.field.full {
			grid-column: 1 / -1;
		}
	}
	.field-pair {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
		gap: var(--space-3);
	}
	.field {
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
		min-width: 0;
	}
	.field label {
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
	}
	.field input,
	.field textarea,
	.sig-row input {
		width: 100%;
		font-size: 16px;
		padding: var(--space-2) var(--space-3);
		min-height: 44px;
		border-radius: var(--radius-md);
		border: 1px solid var(--color-border);
		background: var(--color-surface);
		color: var(--color-text);
		font-family: inherit;
	}
	.template-group {
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		padding: var(--space-4);
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		margin: 0;
	}
	.template-group legend {
		font-size: var(--text-sm);
		font-weight: var(--weight-semibold);
		padding: 0 var(--space-2);
	}
	.tpl-option {
		display: flex;
		align-items: flex-start;
		gap: var(--space-3);
		cursor: pointer;
	}
	.tpl-option input {
		margin-top: 4px;
		width: 18px;
		height: 18px;
		flex-shrink: 0;
	}
	.tpl-option div {
		display: flex;
		flex-direction: column;
		gap: 2px;
	}
	.tpl-option span {
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.sub-section {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.sub-section h3 {
		margin: 0;
		font-size: var(--text-base);
	}
	.sub-head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-3);
		flex-wrap: wrap;
	}
	.sig-row {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: var(--space-2);
	}
	@media (min-width: 640px) {
		.sig-row {
			grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) auto;
			align-items: center;
		}
	}
	.btn-sm {
		min-height: 44px;
		padding: 0 var(--space-3);
	}
	.form-actions {
		display: flex;
		justify-content: flex-start;
	}
</style>
