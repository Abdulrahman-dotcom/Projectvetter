<script lang="ts">
	import { goto } from '$app/navigation';
	import FlowHeader from '$lib/components/FlowHeader.svelte';
	import { auth } from '$lib/stores/auth.svelte';

	let step = $state<1 | 2>(1);
	let email = $state('');
	let code = $state('');
	let busy = $state(false);
	let error = $state('');
	let info = $state('');

	async function handleSendCode(event: SubmitEvent) {
		event.preventDefault();
		error = '';
		info = '';
		busy = true;
		try {
			await auth.sendEmailOtp(email);
			step = 2;
			info =
				auth.mode === 'supabase'
					? `We sent a 6-digit sign-in code to ${email.trim()}.`
					: 'Local preview mode: enter 123456 to continue.';
		} catch (err) {
			error = err instanceof Error ? err.message : 'Could not send code. Please try again.';
		} finally {
			busy = false;
		}
	}

	async function handleVerify(event: SubmitEvent) {
		event.preventDefault();
		error = '';
		busy = true;
		try {
			await auth.verifyEmailOtp(email, code);
			await goto('/');
		} catch (err) {
			error = err instanceof Error ? err.message : 'Invalid code. Please try again.';
		} finally {
			busy = false;
		}
	}
</script>

<svelte:head><title>Sign in · ProjectVetter AI</title></svelte:head>

<FlowHeader title="Sign in to ProjectVetter" step={step} totalSteps={2} backHref="/" />

<section class="card auth-card">
	{#if auth.mode === 'local'}
		<p class="banner banner-info" role="status">
			Local preview mode: Supabase keys are not set yet, so any email with code <strong>123456</strong> works.
		</p>
	{/if}

	{#if error}
		<p class="banner banner-error" role="alert">{error}</p>
	{/if}

	{#if info}
		<p class="banner banner-success" role="status">{info}</p>
	{/if}

	{#if step === 1}
		<p class="intro">
			Enter your email address and we'll send you a quick 6-digit code. No password to remember.
		</p>
		<form onsubmit={handleSendCode}>
			<div class="field">
				<label for="email">Email address</label>
				<input
					id="email"
					type="email"
					bind:value={email}
					autocomplete="email"
					placeholder="you@university.edu.ng"
					required
				/>
			</div>
			<button type="submit" class="btn btn-primary full" disabled={busy}>
				{busy ? 'Sending code…' : 'Send sign-in code'}
			</button>
		</form>
	{:else}
		<p class="intro">Check your inbox (and spam folder) for the 6-digit code sent to <strong>{email}</strong>.</p>
		<form onsubmit={handleVerify}>
			<div class="field">
				<label for="otp">6-digit code</label>
				<input
					id="otp"
					type="text"
					inputmode="numeric"
					autocomplete="one-time-code"
					maxlength="6"
					bind:value={code}
					placeholder="123456"
					required
				/>
			</div>
			<div class="actions">
				<button type="submit" class="btn btn-primary full" disabled={busy}>
					{busy ? 'Signing in…' : 'Verify and continue'}
				</button>
				<button
					type="button"
					class="btn btn-secondary full"
					onclick={() => {
						step = 1;
						code = '';
						error = '';
					}}
				>
					Use a different email
				</button>
			</div>
		</form>
	{/if}
</section>

<style>
	.auth-card {
		max-width: 460px;
	}
	.intro {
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
