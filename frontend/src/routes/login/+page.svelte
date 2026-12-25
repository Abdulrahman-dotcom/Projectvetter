<script lang="ts">
	import { goto } from '$app/navigation';
	import AuthShell from '$lib/components/AuthShell.svelte';
	import PasswordInput from '$lib/components/PasswordInput.svelte';
	import { auth } from '$lib/stores/auth.svelte';

	let mode = $state<'signin' | 'signup'>('signin');
	let username = $state('');
	let password = $state('');
	let confirmPassword = $state('');
	let busy = $state(false);
	let formError = $state('');
	let usernameError = $state('');
	let passwordError = $state('');
	let confirmError = $state('');

	function clearErrors() {
		formError = '';
		usernameError = '';
		passwordError = '';
		confirmError = '';
	}

	function switchMode(next: 'signin' | 'signup') {
		mode = next;
		clearErrors();
		confirmPassword = '';
	}

	function validate(): boolean {
		clearErrors();
		let valid = true;
		const cleanUser = username.trim();
		if (!cleanUser) {
			usernameError = 'Please enter your username or email.';
			valid = false;
		} else if (mode === 'signup' && cleanUser.length < 3) {
			usernameError = 'Username must be at least 3 characters.';
			valid = false;
		}
		if (!password) {
			passwordError = 'Please enter your password.';
			valid = false;
		} else if (password.length < 6) {
			passwordError = 'Password must be at least 6 characters.';
			valid = false;
		}
		if (mode === 'signup') {
			if (!confirmPassword) {
				confirmError = 'Please confirm your password.';
				valid = false;
			} else if (password !== confirmPassword) {
				confirmError = 'Passwords do not match.';
				valid = false;
			}
		}
		return valid;
	}

	async function handleSubmit(event: SubmitEvent) {
		event.preventDefault();
		if (!validate()) return;
		busy = true;
		try {
			if (mode === 'signin') {
				await auth.signInWithPassword(username, password);
			} else {
				await auth.signUpWithPassword(username, password);
			}
			await goto('/');
		} catch (err) {
			formError =
				err instanceof Error
					? err.message
					: mode === 'signin'
						? 'Invalid username or password.'
						: "We couldn't create your account. Please try again.";
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head>
	<title>{mode === 'signin' ? 'Sign in' : 'Create account'} · ProjectVetter AI</title>
</svelte:head>

<div class="auth-wrap">
	<AuthShell
		title={mode === 'signin' ? 'Sign in to ProjectVetter' : 'Create your account'}
		backHref="/"
	>
		<section class="card auth-card">
			<div class="mode-tabs" role="tablist" aria-label="Authentication mode">
				<button
					type="button"
					role="tab"
					aria-selected={mode === 'signin'}
					class={{ active: mode === 'signin' }}
					onclick={() => switchMode('signin')}
				>
					Sign in
				</button>
				<button
					type="button"
					role="tab"
					aria-selected={mode === 'signup'}
					class={{ active: mode === 'signup' }}
					onclick={() => switchMode('signup')}
				>
					Create account
				</button>
			</div>

			{#if auth.mode === 'local'}
				<p class="banner banner-info" role="status">
					Local preview mode: enter any username and password (6+ characters) to continue.
				</p>
			{/if}

			{#if formError}
				<p class="banner banner-error" role="alert">{formError}</p>
			{/if}

			<p class="intro">
				{#if mode === 'signin'}
					Enter your username or email and password to access your project.
				{:else}
					Pick a username or email and password to start getting Dr. AI feedback on your chapters.
				{/if}
			</p>

			<form onsubmit={handleSubmit} novalidate>
				<div class="field">
					<label for="username">Username</label>
					<input
						id="username"
						type="text"
						bind:value={username}
						autocomplete="username"
						placeholder="e.g. ada_unilag or you@email.com"
						aria-invalid={usernameError ? 'true' : undefined}
						aria-describedby={usernameError ? 'username-error' : undefined}
						class={{ 'has-error': Boolean(usernameError) }}
						disabled={busy}
						required
					/>
					{#if usernameError}
						<p id="username-error" class="field-error" role="alert">{usernameError}</p>
					{/if}
				</div>

				<PasswordInput
					id="password"
					label="Password"
					bind:value={password}
					autocomplete={mode === 'signin' ? 'current-password' : 'new-password'}
					placeholder={mode === 'signin' ? 'Enter your password' : 'Create a password'}
					helperText={mode === 'signup' ? 'At least 6 characters' : ''}
					error={passwordError}
					disabled={busy}
				/>

				{#if mode === 'signin'}
					<div class="forgot-row">
						<a href="/forgot-password" class="forgot-link">Forgot password?</a>
					</div>
				{:else}
					<PasswordInput
						id="confirm-password"
						label="Confirm password"
						bind:value={confirmPassword}
						autocomplete="new-password"
						placeholder="Re-enter your password"
						error={confirmError}
						disabled={busy}
					/>
				{/if}

				<button type="submit" class="btn btn-primary full" disabled={busy}>
					{#if busy}
						{mode === 'signin' ? 'Signing in…' : 'Creating account…'}
					{:else}
						{mode === 'signin' ? 'Sign in' : 'Create account'}
					{/if}
				</button>
			</form>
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
	.mode-tabs {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: var(--space-1);
		padding: var(--space-1);
		margin-bottom: var(--space-5);
		background: var(--color-surface-muted);
		border-radius: var(--radius-md);
	}
	.mode-tabs button {
		min-height: 40px;
		padding: var(--space-2) var(--space-3);
		border: none;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--color-text-muted);
		font: inherit;
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
		cursor: pointer;
	}
	.mode-tabs button.active {
		background: var(--color-surface);
		color: var(--color-text);
		font-weight: var(--weight-semibold);
		box-shadow: var(--shadow-sm);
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
	.forgot-row {
		display: flex;
		justify-content: flex-end;
		margin: calc(var(--space-2) * -1) 0 var(--space-5);
	}
	.forgot-link {
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
		text-decoration: none;
		padding: var(--space-1) 0;
	}
	.forgot-link:hover {
		text-decoration: underline;
	}
	.full {
		width: 100%;
	}
</style>
