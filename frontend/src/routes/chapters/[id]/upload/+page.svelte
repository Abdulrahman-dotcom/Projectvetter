<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { trackEvent } from '$lib/analytics';
	import { api, ApiError } from '$lib/api/client';
	import type { Chapter, ChapterVersion } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import FormShell from '$lib/components/FormShell.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import StatusBadge from '$lib/components/StatusBadge.svelte';
	import { formatBytes, formatShortDate } from '$lib/copy';
	import { auth } from '$lib/stores/auth.svelte';
	import { toast } from '$lib/stores/toast.svelte';

	const chapterId = $derived(page.params.id ?? '');

	let status = $state<AsyncStatus>('loading');
	let chapter = $state<Chapter | null>(null);
	let versions = $state<ChapterVersion[]>([]);
	let maxUploadMb = $state(10);
	let errorMessage = $state('');

	let dragActive = $state(false);
	let selectedFile = $state<File | null>(null);
	let uploadAttemptKey = $state('');
	let uploadError = $state('');
	let uploadSuccess = $state('');
	let uploading = $state(false);
	let vetting = $state(false);
	let progress = $state(0);

	function newAttemptKey(): string {
		if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
			return crypto.randomUUID();
		}
		return `up-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
	}

	async function load() {
		if (!auth.ready || !chapterId) return;
		if (!auth.isSignedIn) {
			status = 'empty';
			return;
		}
		status = 'loading';
		errorMessage = '';
		try {
			const [ch, vers, cfg] = await Promise.all([
				api.getChapter(chapterId),
				api.listChapterVersions(chapterId),
				api.getPublicConfig().catch(() => null)
			]);
			chapter = ch;
			versions = vers;
			if (cfg) maxUploadMb = cfg.max_upload_mb;
			status = 'ready';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Could not load this chapter.';
			status = 'error';
		}
	}

	$effect(() => {
		if (auth.ready && chapterId) {
			void auth.session;
			// Clear any stale upload/error/progress state when switching chapters.
			selectedFile = null;
			uploadAttemptKey = '';
			uploadError = '';
			uploadSuccess = '';
			progress = 0;
			uploading = false;
			vetting = false;
			void load();
		}
	});

	function pickFile(file: File | null) {
		uploadError = '';
		uploadSuccess = '';
		if (!file) {
			selectedFile = null;
			uploadAttemptKey = '';
			return;
		}
		const lower = file.name.toLowerCase();
		if (lower.endsWith('.doc') || file.type === 'application/msword') {
			uploadError =
				'Older .doc files are not supported. Please save your file as Word (.docx) or PDF (.pdf) and try again.';
			selectedFile = null;
			uploadAttemptKey = '';
			return;
		}
		const isPdf = lower.endsWith('.pdf') || file.type === 'application/pdf';
		const isDocx =
			lower.endsWith('.docx') ||
			file.type === 'application/vnd.openxmlformats-officedocument.wordprocessingml.document';
		if (!isDocx && !isPdf) {
			uploadError = 'Please choose a Word (.docx) or PDF (.pdf) file.';
			selectedFile = null;
			uploadAttemptKey = '';
			return;
		}
		if (file.size === 0) {
			uploadError = 'That file is empty. Please check the file and try again.';
			selectedFile = null;
			uploadAttemptKey = '';
			return;
		}
		if (file.size > maxUploadMb * 1024 * 1024) {
			uploadError = `This file is larger than the ${maxUploadMb} MB limit.`;
			selectedFile = null;
			uploadAttemptKey = '';
			return;
		}
		selectedFile = file;
		uploadAttemptKey = newAttemptKey();
	}

	function handleFileInput(event: Event) {
		const input = event.currentTarget as HTMLInputElement;
		pickFile(input.files?.[0] ?? null);
		// Reset input value so selecting a new or same-named file always triggers onchange.
		input.value = '';
	}

	function handleDrop(event: DragEvent) {
		event.preventDefault();
		dragActive = false;
		if (uploading || vetting) return;
		pickFile(event.dataTransfer?.files?.[0] ?? null);
	}

	async function pollJob(jobId: string, targetChapterId: string, versionId: string) {
		vetting = true;
		for (let attempt = 0; attempt < 40; attempt += 1) {
			try {
				const job = await api.getJobStatus(jobId);
				if (job.status === 'completed') {
					vetting = false;
					await goto(`/chapters/${targetChapterId}/results`);
					return;
				}
				if (job.status === 'failed') {
					vetting = false;
					uploadError =
						job.last_error || 'Dr. AI could not finish reviewing this file. Please try uploading again.';
					return;
				}
			} catch (err) {
				// On serverless deployments, job polling may hit a different instance where the
				// in-memory job isn't present; fall back to checking the persisted version report.
				if (err instanceof ApiError && err.status === 404) {
					try {
						await api.getVersionReport(versionId);
						vetting = false;
						await goto(`/chapters/${targetChapterId}/results`);
						return;
					} catch (reportErr) {
						if (!(reportErr instanceof ApiError && reportErr.status === 404)) {
							throw reportErr;
						}
					}
				} else {
					throw err;
				}
			}
			await new Promise((r) => setTimeout(r, 1000));
		}
		vetting = false;
		uploadSuccess = 'Your file is uploaded and still being reviewed. Check the Results screen shortly.';
	}

	async function handleUpload() {
		if (!selectedFile || !chapter || uploading || vetting) return;
		uploading = true;
		progress = 0;
		uploadError = '';
		uploadSuccess = '';
		try {
			const uploadedFileType = selectedFile.name.toLowerCase().endsWith('.pdf') ? 'pdf' : 'docx';
			const attemptKey = uploadAttemptKey || newAttemptKey();
			const created = await api.uploadChapterVersion(
				chapter.id,
				selectedFile,
				(pct) => {
					progress = pct;
				},
				attemptKey
			);
			trackEvent('chapter_uploaded', {
				chapter_number: chapter.number,
				file_type: uploadedFileType
			});
			versions = [created, ...versions.filter((v) => v.id !== created.id)];
			chapter = { ...chapter, status: created.job_id ? 'vetting' : 'uploaded', current_version_id: created.id };
			selectedFile = null;
			uploadAttemptKey = '';
			uploading = false;
			if (created.job_id) {
				toast.show(`Version ${created.version_no} uploaded — Dr. AI is reviewing it.`);
				await pollJob(created.job_id, chapter.id, created.id);
			} else {
				uploadSuccess = `Version ${created.version_no} uploaded safely.`;
				toast.show(uploadSuccess);
			}
		} catch (err) {
			uploadError = err instanceof Error ? err.message : 'Upload failed. Please try again.';
			uploading = false;
			vetting = false;
		}
	}
</script>

<svelte:head><title>Upload chapter · ProjectVetter AI</title></svelte:head>

<FormShell
	title={chapter ? `Chapter ${chapter.number}: ${chapter.title}` : 'Upload chapter'}
	backHref="/chapters"
>

{#if !auth.ready}
	<AsyncState status="loading" />
{:else if !auth.isSignedIn}
	<AsyncState
		status="empty"
		emptyTitle="Sign in to upload a chapter"
		emptyMessage="Your documents are stored privately under your account."
	>
		{#snippet emptyAction()}
			<a class="btn btn-primary" href="/login">Sign in</a>
		{/snippet}
	</AsyncState>
{:else}
	<AsyncState {status} {errorMessage} onretry={load}>
		{#if chapter}
			<section class="card upload-card">
				<div class="status-row">
					<span>Current status</span>
					<StatusBadge status={chapter.status} />
				</div>

				{#if uploadError}
					<p class="banner banner-error" role="alert">{uploadError}</p>
				{/if}
				{#if uploadSuccess}
					<p class="banner banner-success success-row" role="status">
						<span class="success-tick" aria-hidden="true"><Icon name="check" size={16} /></span>
						<span>{uploadSuccess}</span>
					</p>
				{/if}

				<div
					class={['dropzone', { active: dragActive }]}
					role="region"
					aria-label="Chapter file drop zone"
					ondragover={(e) => {
						e.preventDefault();
						dragActive = true;
					}}
					ondragleave={() => (dragActive = false)}
					ondrop={handleDrop}
				>
					<p class="drop-title">Drop your .docx or .pdf chapter here</p>
					<p class="drop-hint">Up to {maxUploadMb} MB. Your original file is kept private and never altered.</p>
					<label class="btn btn-secondary file-label">
						<span>{versions.length > 0 ? 'Choose new file' : 'Choose file'}</span>
						<input
							type="file"
							accept=".docx,.pdf,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
							onchange={handleFileInput}
							disabled={uploading || vetting}
							class="visually-hidden"
						/>
					</label>
				</div>

				{#if selectedFile}
					<div class="selected">
						<div>
							<strong>{selectedFile.name}</strong>
							<span class="size">{formatBytes(selectedFile.size)}</span>
						</div>
						<div class="selected-actions">
							<button
								type="button"
								class="btn btn-secondary"
								disabled={uploading || vetting}
								onclick={() => {
									selectedFile = null;
									uploadError = '';
								}}
							>
								Remove
							</button>
							<button
								type="button"
								class="btn btn-primary"
								disabled={uploading || vetting}
								onclick={handleUpload}
							>
								{uploading ? `Uploading ${progress}%…` : 'Upload chapter'}
							</button>
						</div>
					</div>
				{/if}

				{#if uploading}
					<div
						class="progress-bar"
						role="progressbar"
						aria-label="Upload progress"
						aria-valuemin={0}
						aria-valuemax={100}
						aria-valuenow={progress}
					>
						<span style={`width: ${progress}%`}></span>
					</div>
				{/if}

				{#if vetting}
					<p class="banner banner-info vetting-row" role="status">
						<span class="typing-dots" aria-hidden="true">
							<span></span><span></span><span></span>
						</span>
						<span>Dr. AI is reading and reviewing your chapter… This usually takes a few seconds.</span>
					</p>
				{/if}
			</section>

			<section class="history" aria-labelledby="history-heading">
				<h2 id="history-heading">Uploaded versions</h2>
				{#if versions.length === 0}
					<p class="empty-note">No versions uploaded yet for this chapter.</p>
				{:else}
					<ul class="version-list">
						{#each versions as v (v.id)}
							<li class="card version-row">
								<div>
									<strong>Version {v.version_no}</strong> · {v.original_filename}
									<p class="v-meta">
										{v.file_type.toUpperCase()} · {formatBytes(v.size_bytes)} · {formatShortDate(v.uploaded_at)}
									</p>
								</div>
							</li>
						{/each}
					</ul>
				{/if}
			</section>
		{/if}
	</AsyncState>
{/if}
</FormShell>

<style>
	.upload-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
		margin-bottom: var(--space-8);
	}
	.status-row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.dropzone {
		border: 2px dashed var(--color-border);
		border-radius: var(--radius-lg);
		padding: var(--space-8) var(--space-4);
		text-align: center;
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: var(--space-2);
		background: var(--color-bg);
		transition:
			border-color var(--duration-base) var(--ease-out),
			background-color var(--duration-base) var(--ease-out),
			transform var(--duration-base) var(--ease-out),
			box-shadow var(--duration-base) var(--ease-out);
	}
	.dropzone.active {
		border-color: var(--color-primary);
		background: var(--color-primary-soft);
		transform: scale(1.01);
		box-shadow: var(--shadow-md);
	}
	.success-row,
	.vetting-row {
		display: flex;
		align-items: center;
		gap: var(--space-2);
	}
	.success-tick {
		display: inline-grid;
		place-items: center;
		width: 24px;
		height: 24px;
		border-radius: var(--radius-full);
		background: var(--color-success-600);
		color: var(--color-text-on-primary);
		flex-shrink: 0;
		animation: pv-tick-pop 280ms var(--ease-out) both;
	}
	.typing-dots {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		flex-shrink: 0;
	}
	.typing-dots span {
		width: 6px;
		height: 6px;
		border-radius: var(--radius-full);
		background: var(--color-primary);
		animation: pv-typing-dot 900ms var(--ease-out) infinite;
	}
	.typing-dots span:nth-child(2) {
		animation-delay: 140ms;
	}
	.typing-dots span:nth-child(3) {
		animation-delay: 280ms;
	}
	.drop-title {
		font-weight: var(--weight-semibold);
		margin: 0;
	}
	.drop-hint {
		font-size: var(--text-sm);
		color: var(--color-text-muted);
		max-width: 40ch;
	}
	.file-label {
		position: relative;
	}
	.selected {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-3);
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-surface-muted);
	}
	.selected-actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--space-2);
	}
	.size {
		display: block;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.progress-bar {
		height: 8px;
		background: var(--color-surface-muted);
		border-radius: var(--radius-full);
		overflow: hidden;
	}
	.progress-bar span {
		display: block;
		height: 100%;
		background: var(--color-primary);
		transition: width var(--duration-base) var(--ease-out);
	}
	.history h2 {
		font-size: var(--text-lg);
	}
	.empty-note {
		color: var(--color-text-muted);
	}
	.version-list {
		list-style: none;
		padding: 0;
		margin: 0;
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.version-row {
		padding: var(--space-4);
	}
	.v-meta {
		margin: var(--space-1) 0 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
</style>
