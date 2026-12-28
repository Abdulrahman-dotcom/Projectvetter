<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { trackEvent } from '$lib/analytics';
	import AuthShell from '$lib/components/AuthShell.svelte';
	import PasswordInput from '$lib/components/PasswordInput.svelte';
	import { auth, validateEmail, validateUsername } from '$lib/stores/auth.svelte';

	type AvailabilityState = 'idle' | 'checking' | 'available' | 'taken' | 'error';

	let mode = $state<'signin' | 'signup'>(
		page.url.searchParams.get('mode') === 'signup' ? 'signup' : 'signin'
	);
	let identifier = $state('');
	let username = $state('');
	let email = $state('');
	let firstName = $state('');
	let agreedTerms = $state(false);
	let password = $state('');
	let confirmPassword = $state('');
	let busy = $state(false);
	let shakeCard = $state(false);

	let formError = $state('');
	let identifierError = $state('');
	let usernameError = $state('');
	let emailError = $state('');
	let passwordError = $state('');
	let confirmError = $state('');
	let termsError = $state('');

	const sessionExpired = $derived(page.url.searchParams.get('expired') === '1');
	const safeNext = $derived.by(() => {
		const raw = page.url.searchParams.get('next') ?? '';
		return raw.startsWith('/') && !raw.startsWith('//') ? raw : '/';
	});

	let availability = $state<AvailabilityState>('idle');
	let lastCheckedUsername = $state('');
	let checkTimer: ReturnType<typeof setTimeout> | null = null;
	let checkSeq = 0;

	function clearErrors() {
		formError = '';
		identifierError = '';
		usernameError = '';
		emailError = '';
		passwordError = '';
		confirmError = '';
		termsError = '';
	}

	function switchMode(next: 'signin' | 'signup') {
		mode = next;
		clearErrors();
		confirmPassword = '';
		availability = 'idle';
		lastCheckedUsername = '';
		if (checkTimer) {
			clearTimeout(checkTimer);
			checkTimer = null;
		}
	}

	function handleUsernameInput() {
		if (mode !== 'signup') return;
		formError = '';
		const raw = username;
		const trimmed = raw.trim();
		if (checkTimer) {
			clearTimeout(checkTimer);
			checkTimer = null;
		}
		if (!trimmed) {
			usernameError = '';
			availability = 'idle';
			lastCheckedUsername = '';
			return;
		}
		const check = validateUsername(raw);
		if (!check.valid) {
			usernameError = check.error;
			availability = 'idle';
			lastCheckedUsername = '';
			return;
		}
		usernameError = '';
		availability = 'checking';
		const seq = ++checkSeq;
		const candidate = check.normalized;
		checkTimer = setTimeout(async () => {
			try {
				const res = await auth.checkUsernameAvailable(candidate);
				if (seq !== checkSeq) return;
				lastCheckedUsername = candidate;
				if (res.available) {
					availability = 'available';
					usernameError = '';
				} else {
					availability = 'taken';
					usernameError = 'That username is already taken.';
				}
			} catch {
				if (seq !== checkSeq) return;
				availability = 'error';
			}
		}, 350);
	}

	function handleEmailInput() {
		if (!emailError) return;
		const check = validateEmail(email);
		if (check.valid) emailError = '';
	}

	function validate(): boolean {
		clearErrors();
		let valid = true;

		if (mode === 'signin') {
			if (!identifier.trim()) {
				identifierError = 'Please enter your username or email.';
				valid = false;
			}
		} else {
			const uCheck = validateUsername(username);
			if (!uCheck.valid) {
				usernameError = uCheck.error;
				valid = false;
			} else if (availability === 'taken' && lastCheckedUsername === uCheck.normalized) {
				usernameError = 'That username is already taken.';
				valid = false;
			}

			const eCheck = validateEmail(email);
			if (!eCheck.valid) {
				emailError = eCheck.error;
				valid = false;
			}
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
			if (!agreedTerms) {
				termsError = 'Please agree to the Terms of Use and Privacy Policy to continue.';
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
				await auth.signInWithPassword(identifier, password);
				await goto(safeNext);
			} else {
				await auth.signUpWithPassword(username, email, password, firstName);
				trackEvent('sign_up');
				await goto('/setup');
			}
		} catch (err) {
			formError =
				err instanceof Error
					? err.message
					: mode === 'signin'
						? 'Invalid username or password.'
						: "We couldn't create your account. Please try again.";
			if (mode === 'signin') {
				shakeCard = false;
				queueMicrotask(() => {
					shakeCard = true;
				});
			}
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
		<section
			class={['card auth-card', { shake: shakeCard }]}
			onanimationend={() => (shakeCard = false)}
		>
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
					Local preview mode: create an account or sign in with <strong>ada_unilag</strong> /
					<strong>ada@unilag.edu.ng</strong>.
				</p>
			{/if}

			{#if sessionExpired && !formError}
				<p class="banner banner-info" role="status">
					Your session expired. Please sign in again to continue.
				</p>
			{/if}

			{#if formError}
				<p class="banner banner-error" role="alert">{formError}</p>
			{/if}

			<p class="intro">
				{#if mode === 'signin'}
					Enter your username or email and password to access your project.
				{:else}
					Choose a unique username and enter your email to start getting Dr. AI feedback on your
					chapters.
				{/if}
			</p>

			<form onsubmit={handleSubmit} novalidate>
				{#if mode === 'signin'}
					<div class="field">
						<label for="identifier">Username or email</label>
						<input
							id="identifier"
							type="text"
							bind:value={identifier}
							autocomplete="username"
							placeholder="e.g. ada_unilag or you@email.com"
							aria-invalid={identifierError ? 'true' : undefined}
							aria-describedby={identifierError ? 'identifier-error' : undefined}
							class={{ 'has-error': Boolean(identifierError) }}
							disabled={busy}
							required
						/>
						{#if identifierError}
							<p id="identifier-error" class="field-error" role="alert">{identifierError}</p>
						{/if}
					</div>
				{:else}
					<div class="field">
						<label for="signup-username">Username</label>
						<input
							id="signup-username"
							type="text"
							bind:value={username}
							oninput={handleUsernameInput}
							autocomplete="username"
							autocapitalize="none"
							spellcheck="false"
							placeholder="e.g. ada_unilag"
							aria-invalid={usernameError ? 'true' : undefined}
							aria-describedby={usernameError ? 'username-error' : 'username-hint'}
							class={{ 'has-error': Boolean(usernameError) }}
							disabled={busy}
							required
						/>
						{#if usernameError}
							<p id="username-error" class="field-error" role="alert">{usernameError}</p>
						{:else if availability === 'checking'}
							<p id="username-hint" class="field-hint" role="status">Checking availability…</p>
						{:else if availability === 'available'}
							<p id="username-hint" class="field-ok" role="status">Username is available</p>
						{:else}
							<p id="username-hint" class="field-hint">
								3–20 characters: lowercase letters, numbers, and underscores only
							</p>
						{/if}
					</div>

					<div class="field">
						<label for="signup-email">Email</label>
						<input
							id="signup-email"
							type="email"
							bind:value={email}
							oninput={handleEmailInput}
							autocomplete="email"
							placeholder="you@email.com"
							aria-invalid={emailError ? 'true' : undefined}
							aria-describedby={emailError ? 'email-error' : 'email-hint'}
							class={{ 'has-error': Boolean(emailError) }}
							disabled={busy}
							required
						/>
						{#if emailError}
							<p id="email-error" class="field-error" role="alert">{emailError}</p>
						{:else}
							<p id="email-hint" class="field-hint">Used for password reset</p>
						{/if}
					</div>
					<div class="field">
						<label for="signup-first-name">What should we call you? (optional)</label>
						<input
							id="signup-first-name"
							type="text"
							bind:value={firstName}
							autocomplete="given-name"
							placeholder="e.g. Ada"
							maxlength="120"
							disabled={busy}
						/>
						<p class="field-hint">Used for your greeting on the Home screen</p>
					</div>
				{/if}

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

					<div class="terms-block">
						<label class="terms-check" for="agree-terms">
							<input
								id="agree-terms"
								type="checkbox"
								bind:checked={agreedTerms}
								onchange={() => {
									if (agreedTerms) termsError = '';
								}}
								aria-invalid={termsError ? 'true' : undefined}
								aria-describedby={termsError ? 'terms-error' : undefined}
								disabled={busy}
								required
							/>
							<span>
								I agree to the <a href="/terms" target="_blank" rel="noopener">Terms of Use</a> and
								<a href="/privacy" target="_blank" rel="noopener">Privacy Policy</a>
							</span>
						</label>
						{#if termsError}
							<p id="terms-error" class="field-error" role="alert">{termsError}</p>
						{/if}
					</div>
				{/if}

				<button
					type="submit"
					class="btn btn-primary full"
					disabled={busy || (mode === 'signup' && availability === 'checking')}
				>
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
		animation: pv-fade-up var(--duration-base) var(--ease-out) both;
	}
	.auth-card.shake {
		animation: pv-shake 300ms var(--ease-out);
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
	.field-hint {
		margin: 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.field-ok {
		margin: 0;
		font-size: var(--text-xs);
		font-weight: var(--weight-medium);
		color: var(--color-success-700);
	}
	.field-error {
		margin: 0;
		font-size: var(--text-xs);
		font-weight: var(--weight-medium);
		color: var(--color-danger-700);
		animation: pv-fade-in var(--duration-fast) var(--ease-out) both;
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
	.terms-block {
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
		margin-bottom: var(--space-5);
	}
	.terms-check {
		display: flex;
		align-items: center;
		gap: var(--space-3);
		min-height: 44px;
		font-size: var(--text-sm);
		color: var(--color-neutral-700);
		cursor: pointer;
	}
	.terms-check input[type='checkbox'] {
		width: 20px;
		height: 20px;
		flex-shrink: 0;
		accent-color: var(--color-primary);
		cursor: pointer;
	}
</style>
