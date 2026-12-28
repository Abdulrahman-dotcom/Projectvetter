<script lang="ts">
	import { page } from '$app/state';
	import { tick } from 'svelte';
	import { api } from '$lib/api/client';
	import { toast } from '$lib/stores/toast.svelte';

	let open = $state(false);
	let message = $state('');
	let sending = $state(false);
	let errorText = $state('');
	let textareaEl: HTMLTextAreaElement | undefined = $state();
	let modalEl: HTMLDivElement | undefined = $state();

	async function openModal() {
		open = true;
		errorText = '';
		await tick();
		textareaEl?.focus();
	}

	function closeModal() {
		if (sending) return;
		open = false;
		errorText = '';
	}

	function handleKeydown(event: KeyboardEvent) {
		if (!open) return;
		if (event.key === 'Escape') {
			event.preventDefault();
			closeModal();
			return;
		}
		if (event.key === 'Tab' && modalEl) {
			const focusables = modalEl.querySelectorAll<HTMLElement>(
				'button:not([disabled]), textarea:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'
			);
			if (focusables.length === 0) return;
			const first = focusables[0];
			const last = focusables[focusables.length - 1];
			if (event.shiftKey && document.activeElement === first) {
				event.preventDefault();
				last.focus();
			} else if (!event.shiftKey && document.activeElement === last) {
				event.preventDefault();
				first.focus();
			}
		}
	}

	async function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		const clean = message.trim();
		if (clean.length < 3) {
			errorText = 'Please write at least a short note (3+ characters).';
			return;
		}
		sending = true;
		errorText = '';
		try {
			await api.submitFeedback(page.url.pathname, clean);
			message = '';
			open = false;
			toast.show('Thank you! Your feedback has been sent.', 'success');
		} catch (err) {
			errorText =
				err instanceof Error ? err.message : 'Could not send feedback right now. Please try again.';
		} finally {
			sending = false;
		}
	}
</script>

<svelte:window onkeydown={handleKeydown} />

<button type="button" class="feedback-trigger" onclick={openModal}>Send feedback</button>

{#if open}
	<div
		class="modal-backdrop"
		role="presentation"
		onclick={(e) => {
			if (e.target === e.currentTarget) closeModal();
		}}
	>
		<div
			class="card modal-box"
			role="dialog"
			aria-modal="true"
			aria-labelledby="feedback-title"
			tabindex="-1"
			bind:this={modalEl}
		>
			<h2 id="feedback-title">Send feedback</h2>
			<p class="modal-sub">
				Spot a bug or have a suggestion? Your note is saved with the current page ({page.url.pathname})
				and is only visible to the ProjectVetter team.
			</p>
			{#if errorText}
				<p class="banner banner-error" role="alert">{errorText}</p>
			{/if}
			<form onsubmit={handleSubmit} novalidate>
				<label for="feedback-msg">Your feedback</label>
				<textarea
					id="feedback-msg"
					bind:this={textareaEl}
					bind:value={message}
					rows="4"
					maxlength="2000"
					placeholder="Tell us what worked well or what felt confusing..."
				></textarea>
				<div class="modal-actions">
					<button type="button" class="btn btn-secondary" onclick={closeModal} disabled={sending}>
						Cancel
					</button>
					<button type="submit" class="btn btn-primary" disabled={sending}>
						{sending ? 'Sending…' : 'Send feedback'}
					</button>
				</div>
			</form>
		</div>
	</div>
{/if}

<style>
	.feedback-trigger {
		min-height: 44px;
		padding: 0 var(--space-2);
		border: 0;
		background: transparent;
		color: var(--color-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
		text-decoration: underline;
		text-underline-offset: 2px;
		cursor: pointer;
	}
	.modal-backdrop {
		position: fixed;
		inset: 0;
		z-index: 90;
		background: var(--color-backdrop);
		display: flex;
		align-items: center;
		justify-content: center;
		padding: var(--space-4);
	}
	.modal-box {
		width: 100%;
		max-width: 30rem;
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	h2 {
		margin: 0;
		font-size: var(--text-lg);
	}
	.modal-sub {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	form {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	label {
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
	}
	textarea {
		width: 100%;
		font-size: 16px;
		padding: var(--space-3);
		border-radius: var(--radius-md);
		border: 1px solid var(--color-border);
		background: var(--color-surface);
		color: var(--color-text);
		font-family: inherit;
		resize: vertical;
	}
	.modal-actions {
		display: flex;
		justify-content: flex-end;
		gap: var(--space-2);
	}
</style>
