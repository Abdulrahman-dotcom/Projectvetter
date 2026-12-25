<script lang="ts">
	import AuthShell from '$lib/components/AuthShell.svelte';
	import { auth } from '$lib/stores/auth.svelte';

	const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

	let email = $state('');
	let busy = $state(false);
	let emailError = $state('');
	let sent = $state(false);

	async function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		emailError = '';
		const clean = email.trim().toLowerCase();
		if (!EMAIL_RE.test(clean)) {
			emailError = 'Please enter a valid email address.';
			return;
		}
		busy = true;
		try {
			await auth.requestPasswordReset(clean);
			sent = true;
		} catch (err) {
			emailError =
				err instanceof Error ? err.message : 'Could not send reset link. Please try again.';
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Forgot password · ProjectVetter AI</title></svelte:head>

<div class="auth-wrap">
	<AuthShell title="Reset your password" backHref="/login">
		<section class="card auth-card">
			{#if sent}
				<p class="banner banner-success" role="status">
					If an account exists for <strong>{email.trim()}</strong>, we've sent a password reset
					link. Check your inbox and spam folder.
				</p>
				<a class="btn btn-primary full" href="/login">Back to sign in</a>
			{:else}
				<p class="intro">
					Enter the email address on your account and we'll send you a link to choose a new
					password.
				</p>
				<form onsubmit={handleSubmit} novalidate>
					<div class="field">
						<label for="reset-email">Email address</label>
						<input
							id="reset-email"
							type="email"
							bind:value={email}
							autocomplete="email"
							placeholder="you@email.com"
							aria-invalid={emailError ? 'true' : undefined}
							aria-describedby={emailError ? 'reset-email-error' : undefined}
							class={{ 'has-error': Boolean(emailError) }}
							disabled={busy}
							required
						/>
						{#if emailError}
							<p id="reset-email-error" class="field-error" role="alert">{emailError}</p>
						{/if}
					</div>
					<button type="submit" class="btn btn-primary full" disabled={busy}>
						{busy ? 'Sending link…' : 'Send reset link'}
					</button>
				</form>
			{/if}
		</section>
	</AuthShell>
</div>

<style>
	.auth-wrap {
		padding: var(--space-4) 0 var(--space-8);
	}
	.auth-card {
		width: 100%;
		border-radius: var(--radius-xl);
		box-shadow: var(--shadow-md);
	}
	.intro {
		color: var(--color-text-muted);
		font-size: var(--text-sm);
		margin-bottom: var(--space-5);
	}
	.has-error {
		border-color: var(--color-danger-700);
	}
	.field-error {
		margin: 0;
		font-size: var(--text-xs);
		font-weight: var(--weight-medium);
		color: var(--color-danger-700);
	}
	.full {
		width: 100%;
	}
</style>
