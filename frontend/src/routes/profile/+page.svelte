<script lang="ts">
	import { goto } from '$app/navigation';
	import { api } from '$lib/api/client';
	import type { Profile } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import { auth } from '$lib/stores/auth.svelte';

	let status = $state<AsyncStatus>('loading');
	let profile = $state<Profile | null>(null);
	let paymentsEnabled = $state(false);
	let errorMessage = $state('');

	let fullName = $state('');
	let school = $state('');
	let department = $state('');
	let phone = $state('');

	let saving = $state(false);
	let saveMessage = $state('');
	let saveError = $state('');
	let confirmingDelete = $state(false);
	let deleting = $state(false);

	async function load() {
		if (!auth.ready) return;
		if (!auth.isSignedIn) {
			profile = null;
			status = 'empty';
			return;
		}
		status = 'loading';
		errorMessage = '';
		try {
			const [data, cfg] = await Promise.all([
				api.getProfile(),
				api.getPublicConfig().catch(() => null)
			]);
			profile = data;
			paymentsEnabled = Boolean(cfg?.payments_enabled);
			fullName = data.full_name;
			school = data.school;
			department = data.department;
			phone = data.phone ?? '';
			status = 'ready';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Could not load your profile.';
			status = 'error';
		}
	}

	$effect(() => {
		if (auth.ready) {
			void auth.session;
			void load();
		}
	});

	async function handleSave(event: SubmitEvent) {
		event.preventDefault();
		saving = true;
		saveMessage = '';
		saveError = '';
		try {
			profile = await api.updateProfile({
				full_name: fullName.trim(),
				school: school.trim(),
				department: department.trim(),
				phone: phone.trim() || null
			});
			saveMessage = 'Your profile has been updated.';
		} catch (err) {
			saveError = err instanceof Error ? err.message : 'Could not save your profile.';
		} finally {
			saving = false;
		}
	}

	async function handleSignOut() {
		await auth.signOut();
		await goto('/');
	}

	async function handleDeleteData() {
		deleting = true;
		saveError = '';
		try {
			await api.deleteAccount();
			await auth.signOut();
			await goto('/');
		} catch (err) {
			saveError = err instanceof Error ? err.message : 'Could not delete your data. Please try again.';
			deleting = false;
		}
	}
</script>

<svelte:head><title>Profile · ProjectVetter AI</title></svelte:head>

<h1>Profile</h1>

{#if !auth.ready}
	<AsyncState status="loading" />
{:else if !auth.isSignedIn}
	<AsyncState
		status="empty"
		emptyTitle="Sign in to see your profile"
		emptyMessage="Your name, school, department and privacy settings will live here."
	>
		{#snippet emptyAction()}
			<a class="btn btn-primary" href="/login">Sign in</a>
		{/snippet}
	</AsyncState>
{:else}
	<AsyncState {status} {errorMessage} onretry={load}>
		{#if profile}
			<section class="card profile-card">
				<div class="account-head">
					<div>
						<p class="email">{profile.email ?? auth.session?.email}</p>
						{#if profile.is_founding_student}
							<span class="founding">Founding Student</span>
						{/if}
					</div>
					<button type="button" class="btn btn-secondary" onclick={handleSignOut}>Sign out</button>
				</div>

				{#if saveError}
					<p class="banner banner-error" role="alert">{saveError}</p>
				{/if}
				{#if saveMessage}
					<p class="banner banner-success" role="status">{saveMessage}</p>
				{/if}

				<form onsubmit={handleSave}>
					<div class="field">
						<label for="full-name">Full name</label>
						<input id="full-name" type="text" bind:value={fullName} placeholder="e.g. Ada Okafor" />
					</div>
					<div class="field">
						<label for="school">University / Polytechnic</label>
						<input id="school" type="text" bind:value={school} placeholder="e.g. University of Lagos" />
					</div>
					<div class="field">
						<label for="department">Department</label>
						<input id="department" type="text" bind:value={department} placeholder="e.g. Computer Science" />
					</div>
					<div class="field">
						<label for="phone">WhatsApp / phone number (optional)</label>
						<input id="phone" type="tel" bind:value={phone} placeholder="e.g. +234 801 234 5678" />
					</div>
					<button type="submit" class="btn btn-primary" disabled={saving}>
						{saving ? 'Saving…' : 'Save changes'}
					</button>
				</form>
			</section>

			{#if profile.referral_code || paymentsEnabled}
				<section class="card profile-card" aria-labelledby="plan-heading">
					<h2 id="plan-heading">Plan &amp; referrals</h2>
					{#if profile.referral_code}
						<p class="privacy-note">
							Share your referral code with coursemates: <strong>{profile.referral_code}</strong>
						</p>
					{/if}
					{#if paymentsEnabled}
						<a class="btn btn-secondary" href="/plans">View plans &amp; billing</a>
					{:else}
						<p class="privacy-note">You have free launch access — no payment required.</p>
					{/if}
				</section>
			{/if}

			<section class="card danger-card" aria-labelledby="privacy-heading">
				<h2 id="privacy-heading">Privacy &amp; your data</h2>
				<p class="privacy-note">
					Your project chapters are stored privately and are never used to train AI models. You can
					permanently delete your account, project, and uploaded files at any time.
				</p>
				{#if !confirmingDelete}
					<button type="button" class="btn btn-secondary" onclick={() => (confirmingDelete = true)}>
						Delete my data
					</button>
				{:else}
					<div class="confirm-box" role="alert">
						<p>This permanently deletes your profile, project, and all uploaded chapter files. This cannot be undone.</p>
						<div class="confirm-actions">
							<button
								type="button"
								class="btn btn-danger"
								disabled={deleting}
								onclick={handleDeleteData}
							>
								{deleting ? 'Deleting…' : 'Yes, delete everything'}
							</button>
							<button
								type="button"
								class="btn btn-secondary"
								onclick={() => (confirmingDelete = false)}
							>
								Cancel
							</button>
						</div>
					</div>
				{/if}
			</section>
		{/if}
	</AsyncState>
{/if}

<style>
	.profile-card,
	.danger-card {
		max-width: 560px;
		margin-bottom: var(--space-6);
	}
	.account-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-3);
		margin-bottom: var(--space-5);
	}
	.email {
		margin: 0 0 var(--space-1);
		font-weight: var(--weight-semibold);
	}
	.founding {
		display: inline-block;
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
	}
	.privacy-note {
		color: var(--color-text-muted);
		font-size: var(--text-sm);
	}
	.confirm-box {
		padding: var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-danger-50);
		color: var(--color-danger-700);
	}
	.confirm-actions {
		display: flex;
		flex-wrap: wrap;
		gap: var(--space-3);
	}
</style>
