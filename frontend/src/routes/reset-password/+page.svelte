<script lang="ts">
	import AuthShell from '$lib/components/AuthShell.svelte';
	import PasswordInput from '$lib/components/PasswordInput.svelte';
	import { auth } from '$lib/stores/auth.svelte';

	let password = $state('');
	let confirmPassword = $state('');
	let busy = $state(false);
	let formError = $state('');
	let passwordError = $state('');
	let confirmError = $state('');
	let done = $state(false);

	function validate(): boolean {
		formError = '';
		passwordError = '';
		confirmError = '';
		let ok = true;
		if (password.length < 6) {
			passwordError = 'Password must be at least 6 characters.';
			ok = false;
		}
		if (password !== confirmPassword) {
			confirmError = 'Passwords do not match.';
			ok = false;
		}
		return ok;
	}

	async function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		if (!validate()) return;
		busy = true;
		try {
			await auth.updatePassword(password);
			done = true;
		} catch (err) {
			formError =
				err instanceof Error
					? err.message
					: 'This reset link may have expired. Please request a new one.';
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Choose a new password · ProjectVetter AI</title></svelte:head>

<div class="auth-wrap">
	<AuthShell title="Choose a new password" backHref="/login">
		<section class="card auth-card">
			{#if done}
				<p class="banner banner-success" role="status">
					Your password has been updated. You can now sign in with your new password.
				</p>
				<a class="btn btn-primary full" href="/login">Continue to sign in</a>
			{:else}
				{#if formError}
					<p class="banner banner-error" role="alert">{formError}</p>
				{/if}
				<p class="intro">Pick a new password for your ProjectVetter AI account.</p>
				<form onsubmit={handleSubmit} novalidate>
					<PasswordInput
						id="new-password"
						label="New password"
						bind:value={password}
						autocomplete="new-password"
						placeholder="Create a new password"
						helperText="At least 6 characters"
						error={passwordError}
						disabled={busy}
					/>
					<PasswordInput
						id="confirm-new-password"
						label="Confirm new password"
						bind:value={confirmPassword}
						autocomplete="new-password"
						placeholder="Re-enter your new password"
						error={confirmError}
						disabled={busy}
					/>
					<button type="submit" class="btn btn-primary full" disabled={busy}>
						{busy ? 'Updating password…' : 'Update password'}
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
	.full {
		width: 100%;
	}
</style>
