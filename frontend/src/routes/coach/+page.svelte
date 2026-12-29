<script lang="ts">
	import { page } from '$app/state';
	import { api } from '$lib/api/client';
	import type { CoachThread } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import { auth } from '$lib/stores/auth.svelte';
	import { workspace } from '$lib/stores/workspace.svelte';

	// In-memory SWR thread cache across route switches.
	const threadCache = new Map<string, CoachThread>();

	let selectedChapterId = $state('');
	let thread = $state<CoachThread | null>(null);
	let threadLoading = $state(false);
	let lastInitializedProjectId = '';

	let draft = $state('');
	let sending = $state(false);
	let sendError = $state('');

	const project = $derived(workspace.project);
	const status = $derived<AsyncStatus>(
		!auth.ready
			? 'loading'
			: !auth.isSignedIn
				? 'empty'
				: workspace.loading && !workspace.hasLoaded
					? 'loading'
					: workspace.error && !workspace.hasLoaded
						? 'error'
						: project
							? 'ready'
							: 'empty'
	);
	const errorMessage = $derived(workspace.error);

	async function loadThread(chapterId: string) {
		if (!chapterId) return;
		const cached = threadCache.get(chapterId);
		if (cached) {
			thread = cached;
			threadLoading = false;
		} else {
			threadLoading = true;
		}
		sendError = '';
		try {
			const fresh = await api.getCoachThread(chapterId);
			threadCache.set(chapterId, fresh);
			if (selectedChapterId === chapterId) {
				thread = fresh;
			}
		} catch (err) {
			if (!cached) {
				sendError = err instanceof Error ? err.message : 'Could not load Dr. AI chat.';
			}
		} finally {
			threadLoading = false;
		}
	}

	async function loadProject() {
		if (!auth.ready || !auth.isSignedIn || !auth.session) return;
		await workspace.ensureLoaded(auth.session.userId, { force: true });
	}

	$effect(() => {
		if (auth.ready && auth.isSignedIn && auth.session) {
			void workspace.ensureLoaded(auth.session.userId);
		} else if (auth.ready && !auth.isSignedIn) {
			lastInitializedProjectId = '';
			selectedChapterId = '';
			thread = null;
		}
	});

	$effect(() => {
		const proj = project;
		if (!proj) {
			lastInitializedProjectId = '';
			selectedChapterId = '';
			thread = null;
			return;
		}
		const queryChapter = page.url.searchParams.get('chapter');
		const match = proj.chapters.find((c) => c.id === queryChapter);
		if (match && match.id !== selectedChapterId) {
			selectedChapterId = match.id;
			lastInitializedProjectId = proj.id;
			void loadThread(match.id);
			return;
		}
		if (proj.id !== lastInitializedProjectId) {
			lastInitializedProjectId = proj.id;
			const preferred =
				match ?? proj.chapters.find((c) => c.status !== 'not_started') ?? proj.chapters[0];
			selectedChapterId = preferred?.id ?? '';
			if (selectedChapterId) {
				void loadThread(selectedChapterId);
			}
		}
	});

	async function handleSelectChapter(event: Event) {
		const id = (event.currentTarget as HTMLSelectElement).value;
		selectedChapterId = id;
		await loadThread(id);
	}

	async function sendText(text: string) {
		const clean = text.trim();
		if (!clean || !selectedChapterId || sending) return;
		sending = true;
		sendError = '';
		try {
			const reply = await api.sendCoachMessage(selectedChapterId, clean);
			if (thread) {
				thread = {
					...thread,
					messages: [...thread.messages, reply.user_message, reply.assistant_message]
				};
			}
			draft = '';
		} catch (err) {
			sendError = err instanceof Error ? err.message : 'Could not send message. Please try again.';
		} finally {
			sending = false;
		}
	}

	async function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		await sendText(draft);
	}
</script>

<svelte:head><title>Dr. AI · ProjectVetter AI</title></svelte:head>

<h1>Dr. AI Coach</h1>
<p class="lead">
	Dr. AI reviews your work — it does not write it for you. Ask questions about your chapter
	feedback for step-by-step academic guidance (not a grade or a guarantee of supervisor approval).
</p>

{#if !auth.ready}
	<AsyncState status="loading" />
{:else if !auth.isSignedIn}
	<AsyncState
		status="empty"
		emptyIcon="coach"
		boxed={true}
		emptyTitle="Sign in to chat with Dr. AI"
		emptyMessage="Dr. AI uses your chapter and latest report to give specific, practical advice."
	>
		{#snippet emptyAction()}
			<a class="btn btn-primary" href="/login">Sign in</a>
		{/snippet}
	</AsyncState>
{:else}
	<AsyncState
		{status}
		{errorMessage}
		onretry={loadProject}
		emptyIcon="coach"
		boxed={true}
		emptyTitle="Set up your project first"
		emptyMessage="Once your project is set up, you can chat with Dr. AI about any chapter."
	>
		{#snippet emptyAction()}
			<a class="btn btn-primary" href="/setup">Set up project</a>
		{/snippet}

		{#if project}
			<section class="card context-bar">
				<div class="picker">
					<label for="coach-chapter">Chapter</label>
					<select id="coach-chapter" value={selectedChapterId} onchange={handleSelectChapter}>
						{#each project.chapters as ch (ch.id)}
							<option value={ch.id}>Chapter {ch.number}: {ch.title}</option>
						{/each}
					</select>
				</div>
				{#if thread && thread.latest_score !== null}
					<div class="ctx-meta">
						<span>Latest score: <strong>{thread.latest_score}%</strong> · {thread.open_issues_count} open issues</span>
						<a href={`/chapters/${thread.chapter_id}/results`}>View report</a>
					</div>
				{/if}
			</section>

			{#if sendError}
				<p class="banner banner-error" role="alert">{sendError}</p>
			{/if}

			{#if threadLoading}
				<AsyncState status="loading" />
			{:else if thread}
				{#if thread.suggested_prompts.length > 0 && thread.messages.length === 0}
					<div class="suggestions" aria-label="Suggested questions">
						{#each thread.suggested_prompts as prompt (prompt)}
							<button
								type="button"
								class="suggestion-chip"
								disabled={sending}
								onclick={() => sendText(prompt)}
							>
								{prompt}
							</button>
						{/each}
					</div>
				{/if}

				<div class="chat-log" role="log" aria-live="polite" aria-label="Conversation with Dr. AI">
					{#if thread.messages.length === 0}
						<p class="empty-chat">
							Ask Dr. AI to explain any issue in your Chapter {thread.chapter_number} report, or pick a
							question above to get started.
						</p>
					{:else}
						{#each thread.messages as msg (msg.id)}
							<div class={['bubble', msg.role]}>
								<span class="role-label">{msg.role === 'user' ? 'You' : 'Dr. AI'}</span>
								<p>{msg.content}</p>
							</div>
						{/each}
					{/if}
					{#if sending}
						<div class="bubble assistant typing-bubble" role="status" aria-label="Dr. AI is typing">
							<span class="role-label">Dr. AI</span>
							<span class="typing-dots" aria-hidden="true">
								<span></span><span></span><span></span>
							</span>
						</div>
					{/if}
				</div>

				<form class="composer" onsubmit={handleSubmit}>
					<label for="coach-input" class="visually-hidden">Ask Dr. AI a question</label>
					<input
						id="coach-input"
						type="text"
						bind:value={draft}
						placeholder="Ask how to fix an issue or structure a section…"
						maxlength="2000"
						disabled={sending}
						required
					/>
					<button type="submit" class="btn btn-primary" disabled={sending || !draft.trim()}>
						{sending ? 'Sending…' : 'Send'}
					</button>
				</form>
			{/if}
		{/if}
	</AsyncState>
{/if}

<style>
	.lead {
		color: var(--color-text-muted);
		margin-bottom: var(--space-5);
	}
	.context-bar {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		margin-bottom: var(--space-5);
		padding: var(--space-4);
	}
	.picker {
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
	}
	.picker label {
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-transform: uppercase;
		letter-spacing: 0.05em;
		color: var(--color-text-muted);
	}
	.picker select {
		min-height: 44px;
		padding: var(--space-2) var(--space-3);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		font: inherit;
		background: var(--color-surface);
		color: var(--color-text);
	}
	.ctx-meta {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: var(--space-2);
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.suggestions {
		display: flex;
		flex-wrap: wrap;
		gap: var(--space-2);
		margin-bottom: var(--space-4);
	}
	.suggestion-chip {
		min-height: 40px;
		padding: var(--space-2) var(--space-3);
		border: 1px solid var(--color-primary-200);
		border-radius: var(--radius-full);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font: inherit;
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
		cursor: pointer;
		text-align: left;
	}
	.chat-log {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
		min-height: 200px;
		margin-bottom: var(--space-5);
	}
	.empty-chat {
		color: var(--color-text-muted);
		text-align: center;
		padding: var(--space-6) var(--space-4);
	}
	.bubble {
		max-width: 85%;
		padding: var(--space-3) var(--space-4);
		border-radius: var(--radius-lg);
		white-space: pre-line;
		overflow-wrap: anywhere;
		animation: pv-fade-up var(--duration-base) var(--ease-out) both;
	}
	.typing-bubble {
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
	}
	.typing-dots {
		display: inline-flex;
		align-items: center;
		gap: 5px;
		padding: var(--space-1) 0;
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
	.bubble p {
		margin: 0;
	}
	.role-label {
		display: block;
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		margin-bottom: var(--space-1);
	}
	.bubble.user {
		align-self: flex-end;
		background: var(--color-primary);
		color: var(--color-text-on-primary);
	}
	.bubble.assistant {
		align-self: flex-start;
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		color: var(--color-text);
	}
	.bubble.assistant .role-label {
		color: var(--color-primary);
	}
	.composer {
		display: flex;
		align-items: stretch;
		gap: var(--space-2);
	}
	.composer input {
		flex: 1;
		min-width: 0;
		min-height: 48px;
		padding: var(--space-2) var(--space-3);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		font: inherit;
		font-size: 1rem;
		background: var(--color-surface);
		color: var(--color-text);
	}
</style>
