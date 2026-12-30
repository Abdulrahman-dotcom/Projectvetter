<script lang="ts">
	import { goto } from '$app/navigation';
	import { tick } from 'svelte';
	import { api } from '$lib/api/client';
	import type { Profile } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import Icon from '$lib/components/Icon.svelte';
	import { auth, validateUsername } from '$lib/stores/auth.svelte';
	import { toast } from '$lib/stores/toast.svelte';
	import { workspace } from '$lib/stores/workspace.svelte';

	const NG_PHONE_RE = /^(?:\+?234|0)[789][01]\d{8}$/;

	type UsernameStatus = 'idle' | 'checking' | 'available' | 'taken';

	const profile = $derived(workspace.profile);
	const entitlements = $derived(workspace.entitlements);
	const status = $derived<AsyncStatus>(
		!auth.ready
			? 'loading'
			: !auth.isSignedIn
				? 'empty'
				: workspace.loading && !workspace.hasLoaded
					? 'loading'
					: workspace.error && !workspace.hasLoaded
						? 'error'
						: profile
							? 'ready'
							: 'loading'
	);
	const errorMessage = $derived(workspace.error);
	let hydratedUserId = '';

	let fullName = $state('');
	let usernameInput = $state('');
	let school = $state('');
	let department = $state('');
	let phone = $state('');

	let usernameError = $state('');
	let usernameStatus = $state<UsernameStatus>('idle');
	let usernameTimer: ReturnType<typeof setTimeout> | null = null;
	let usernameSeq = 0;

	let phoneError = $state('');
	let saving = $state(false);
	let saveError = $state('');
	let toastMessage = $state('');
	let toastTimer: ReturnType<typeof setTimeout> | null = null;

	let copied = $state(false);
	let exporting = $state(false);
	let exportError = $state('');

	let deleteModalOpen = $state(false);
	let deleteConfirmText = $state('');
	let deleting = $state(false);
	let deleteError = $state('');
	let cancelBtnEl: HTMLButtonElement | undefined = $state();
	let modalEl: HTMLDivElement | undefined = $state();

	const displayEmail = $derived(profile?.email ?? auth.session?.email ?? '');
	const savedUsername = $derived(
		(profile?.username ?? auth.session?.username ?? '').trim().toLowerCase()
	);
	const displayUsername = $derived.by(() => {
		if (savedUsername) return savedUsername;
		const email = displayEmail;
		return email.includes('@') ? email.split('@')[0] : email;
	});
	const initials = $derived.by(() => {
		const name = fullName.trim() || profile?.full_name?.trim() || displayUsername || 'PV';
		const parts = name.split(/\s+/).filter(Boolean);
		if (parts.length >= 2) return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
		return name.slice(0, 2).toUpperCase();
	});

	const isDirty = $derived.by(() => {
		if (!profile) return false;
		return (
			fullName.trim() !== (profile.full_name ?? '').trim() ||
			usernameInput.trim().toLowerCase() !== savedUsername ||
			school.trim() !== (profile.school ?? '').trim() ||
			department.trim() !== (profile.department ?? '').trim() ||
			phone.trim() !== (profile.phone ?? '').trim()
		);
	});

	const coachUsed = $derived(entitlements?.coach_messages_used_today ?? 0);
	const coachLimit = $derived(entitlements?.coach_messages_limit_day ?? 30);
	const coachPct = $derived(coachLimit > 0 ? Math.min(100, Math.round((coachUsed / coachLimit) * 100)) : 0);

	const referralCode = $derived(profile?.referral_code ?? entitlements?.referral_code ?? '');
	const whatsappHref = $derived.by(() => {
		if (!referralCode) return 'https://wa.me/';
		const text = `I'm using ProjectVetter AI to get Dr. AI feedback on my final-year project chapters before my supervisor sees them. Use my referral code ${referralCode} when you join!`;
		return `https://wa.me/?text=${encodeURIComponent(text)}`;
	});

	function showToast(message: string) {
		toast.show(message, 'success');
		toastMessage = '';
		if (toastTimer) clearTimeout(toastTimer);
	}

	function hydrateFields(prof: Profile) {
		fullName = prof.full_name ?? '';
		usernameInput = (prof.username ?? auth.session?.username ?? '').trim().toLowerCase();
		usernameError = '';
		usernameStatus = 'idle';
		school = prof.school ?? '';
		department = prof.department ?? '';
		phone = prof.phone ?? '';
	}

	async function load() {
		if (!auth.ready || !auth.isSignedIn || !auth.session) return;
		await workspace.ensureLoaded(auth.session.userId, { force: true });
	}

	$effect(() => {
		if (auth.ready && auth.isSignedIn && auth.session) {
			void workspace.ensureLoaded(auth.session.userId);
		} else if (auth.ready && !auth.isSignedIn) {
			hydratedUserId = '';
		}
	});

	$effect(() => {
		const prof = profile;
		if (prof && prof.user_id !== hydratedUserId) {
			hydratedUserId = prof.user_id;
			hydrateFields(prof);
		}
	});

	function handleUsernameInput() {
		saveError = '';
		if (usernameTimer) {
			clearTimeout(usernameTimer);
			usernameTimer = null;
		}
		const check = validateUsername(usernameInput);
		if (!check.valid) {
			usernameError = check.error;
			usernameStatus = 'idle';
			return;
		}
		usernameError = '';
		if (check.normalized === savedUsername) {
			usernameStatus = 'idle';
			return;
		}
		usernameStatus = 'checking';
		const seq = ++usernameSeq;
		const candidate = check.normalized;
		usernameTimer = setTimeout(async () => {
			try {
				const res = await auth.checkUsernameAvailable(candidate);
				if (seq !== usernameSeq) return;
				if (res.available) {
					usernameStatus = 'available';
					usernameError = '';
				} else {
					usernameStatus = 'taken';
					usernameError = 'That username is already taken.';
				}
			} catch {
				if (seq !== usernameSeq) return;
				usernameStatus = 'idle';
			}
		}, 350);
	}

	function validatePhone(raw: string): boolean {
		const stripped = raw.replace(/[\s()-]+/g, '');
		if (!stripped) return true;
		return NG_PHONE_RE.test(stripped);
	}

	async function handleSave(event: SubmitEvent) {
		event.preventDefault();
		phoneError = '';
		saveError = '';
		usernameError = '';

		const uCheck = validateUsername(usernameInput);
		if (!uCheck.valid) {
			usernameError = uCheck.error;
			return;
		}
		if (usernameStatus === 'taken' && uCheck.normalized !== savedUsername) {
			usernameError = 'That username is already taken.';
			return;
		}
		if (!validatePhone(phone)) {
			phoneError = 'Enter a valid Nigerian phone number (e.g. 08012345678 or +2348012345678).';
			return;
		}
		saving = true;
		try {
			const payload: Parameters<typeof api.updateProfile>[0] = {
				full_name: fullName.trim(),
				school: school.trim(),
				department: department.trim(),
				phone: phone.trim() || null
			};
			if (uCheck.normalized !== savedUsername) {
				payload.username = uCheck.normalized;
			}
			const updated = await api.updateProfile(payload);
			workspace.setProfile(updated);
			hydrateFields(updated);
			if (updated.username) {
				auth.setUsername(updated.username);
			}
			showToast('Your profile has been updated.');
		} catch (err) {
			saveError = err instanceof Error ? err.message : 'Could not save your profile. Please try again.';
		} finally {
			saving = false;
		}
	}

	async function handleCopyCode() {
		if (!referralCode) return;
		try {
			await navigator.clipboard.writeText(referralCode);
			copied = true;
			toast.show('Referral code copied to clipboard.');
			setTimeout(() => (copied = false), 2500);
		} catch {
			showToast(`Referral code: ${referralCode}`);
		}
	}

	async function handleExportData() {
		exporting = true;
		exportError = '';
		try {
			const payload = await api.exportMyData();
			const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
			const url = URL.createObjectURL(blob);
			const a = document.createElement('a');
			a.href = url;
			a.download = 'projectvetter-data.json';
			document.body.appendChild(a);
			a.click();
			a.remove();
			URL.revokeObjectURL(url);
			showToast('Your data export has been downloaded.');
		} catch (err) {
			exportError =
				err instanceof Error ? err.message : 'Could not export your data right now. Please try again.';
		} finally {
			exporting = false;
		}
	}

	async function openDeleteModal() {
		deleteConfirmText = '';
		deleteError = '';
		deleteModalOpen = true;
		await tick();
		cancelBtnEl?.focus();
	}

	function closeDeleteModal() {
		if (deleting) return;
		deleteModalOpen = false;
		deleteConfirmText = '';
		deleteError = '';
	}

	function handleModalKeydown(event: KeyboardEvent) {
		if (!deleteModalOpen) return;
		if (event.key === 'Escape') {
			event.preventDefault();
			closeDeleteModal();
			return;
		}
		if (event.key === 'Tab' && modalEl) {
			const focusables = modalEl.querySelectorAll<HTMLElement>(
				'button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'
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

	async function handleDeleteAccount() {
		if (deleteConfirmText.trim() !== 'DELETE') return;
		deleting = true;
		deleteError = '';
		try {
			await api.deleteAccount();
			deleteModalOpen = false;
			await auth.signOut();
			await goto('/login');
		} catch (err) {
			deleteError =
				err instanceof Error ? err.message : 'Could not delete your account right now. Please try again.';
			deleting = false;
		}
	}

	async function handleSignOut() {
		workspace.clear();
		await auth.signOut();
		await goto('/');
	}
</script>

<svelte:head><title>Account · ProjectVetter AI</title></svelte:head>
<svelte:window onkeydown={handleModalKeydown} />

<div class="account-page">
	<header class="page-head">
		<h1>Account</h1>
		<p class="page-sub">Manage your profile, launch access, referrals, and privacy settings.</p>
	</header>

	{#if toastMessage}
		<div class="toast" role="status" aria-live="polite">
			<Icon name="check" size={16} />
			<span>{toastMessage}</span>
		</div>
	{/if}

	{#if !auth.ready}
		<AsyncState status="loading" />
	{:else if !auth.isSignedIn}
		<AsyncState
			status="empty"
			boxed={true}
			emptyIcon="profile"
			emptyTitle="Sign in to manage your account"
			emptyMessage="Update your profile, copy your referral code, or export and manage your data."
		>
			{#snippet emptyAction()}
				<a class="btn btn-primary" href="/login">Sign in</a>
			{/snippet}
		</AsyncState>
	{:else}
		<AsyncState {status} {errorMessage} onretry={load} boxed={true}>
			{#if profile}
				<div class="sections">
					<!-- 1. Profile -->
					<section class="card settings-card" aria-labelledby="profile-heading">
						<div class="settings-row">
							<div class="row-info">
								<h2 id="profile-heading">Profile</h2>
								<p>Your personal and academic details shown on your project.</p>
							</div>

							<div class="row-controls">
								<div class="identity-bar">
									<span class="avatar-lg" aria-hidden="true">{initials}</span>
									<div class="identity-text">
										<strong>{fullName.trim() || displayUsername || 'Student'}</strong>
										<span>{displayEmail}</span>
									</div>
									{#if profile.is_founding_student}
										<span class="pill-primary">Founding Student</span>
									{/if}
								</div>

								{#if saveError}
									<p class="banner banner-error" role="alert">{saveError}</p>
								{/if}

								<form onsubmit={handleSave} novalidate>
									<div class="fields-grid">
										<div class="field">
											<label for="full-name">What should we call you? (optional)</label>
											<input
												id="full-name"
												type="text"
												bind:value={fullName}
												autocomplete="name"
												placeholder="e.g. Ada Okafor"
											/>
											<p class="field-hint">Used for your personal greeting on the Home screen</p>
										</div>

										<div class="field">
											<label for="profile-username">Username</label>
											<input
												id="profile-username"
												type="text"
												bind:value={usernameInput}
												oninput={handleUsernameInput}
												autocomplete="username"
												autocapitalize="none"
												spellcheck="false"
												placeholder="e.g. ada_unilag"
												aria-invalid={usernameError ? 'true' : undefined}
												aria-describedby={usernameError ? 'profile-username-error' : 'profile-username-hint'}
												class={{ 'has-error': Boolean(usernameError) }}
											/>
											{#if usernameError}
												<p id="profile-username-error" class="field-error" role="alert">
													{usernameError}
												</p>
											{:else if usernameStatus === 'checking'}
												<p id="profile-username-hint" class="field-hint" role="status">
													Checking availability…
												</p>
											{:else if usernameStatus === 'available'}
												<p id="profile-username-hint" class="field-ok" role="status">
													Username is available
												</p>
											{:else}
												<p id="profile-username-hint" class="field-hint">
													3–20 lowercase letters, numbers, or underscores
												</p>
											{/if}
										</div>

										<div class="field">
											<label for="email-ro">Email address</label>
											<input
												id="email-ro"
												type="email"
												value={displayEmail}
												readonly
												class="readonly-input"
											/>
										</div>

										<div class="field">
											<label for="phone">WhatsApp / phone (optional)</label>
											<input
												id="phone"
												type="tel"
												bind:value={phone}
												autocomplete="tel"
												placeholder="e.g. 0801 234 5678"
												aria-invalid={phoneError ? 'true' : undefined}
												aria-describedby={phoneError ? 'phone-error' : undefined}
												class={{ 'has-error': Boolean(phoneError) }}
											/>
											{#if phoneError}
												<p id="phone-error" class="field-error" role="alert">{phoneError}</p>
											{/if}
										</div>

										<div class="field">
											<label for="school">University / Polytechnic</label>
											<input
												id="school"
												type="text"
												bind:value={school}
												placeholder="e.g. University of Lagos"
											/>
										</div>

										<div class="field">
											<label for="department">Department</label>
											<input
												id="department"
												type="text"
												bind:value={department}
												placeholder="e.g. Computer Science"
											/>
										</div>
									</div>

									<div class="form-footer">
										<button
											type="submit"
											class="btn btn-primary"
											disabled={!isDirty || saving || usernameStatus === 'checking' || Boolean(usernameError)}
										>
											{saving ? 'Saving…' : 'Save changes'}
										</button>
									</div>
								</form>
							</div>
						</div>
					</section>

					<!-- 2. Plan & referrals -->
					<section class="card settings-card" aria-labelledby="plan-heading">
						<div class="settings-row">
							<div class="row-info">
								<h2 id="plan-heading">Plan &amp; referrals</h2>
								<p>Your current access level, daily usage, and invite code.</p>
							</div>

							<div class="row-controls stack">
								<div class="plan-box">
									<div class="plan-top">
										<span class="pill-primary">
											{entitlements?.in_launch_mode !== false
												? 'Free launch access'
												: entitlements?.active_plan_name}
										</span>
										{#if entitlements?.payments_enabled}
											<a class="inline-link" href="/plans">Manage plan</a>
										{/if}
									</div>

									<div class="usage-block">
										<div class="usage-labels">
											<span>Dr. AI messages today</span>
											<strong>{coachUsed} / {coachLimit}</strong>
										</div>
										<div
											class="usage-track"
											role="progressbar"
											aria-label="Dr. AI messages used today"
											aria-valuemin={0}
											aria-valuemax={coachLimit}
											aria-valuenow={coachUsed}
										>
											<span style={`width: ${coachPct}%`}></span>
										</div>
									</div>

									<ul class="included-list">
										<li>Chapter vetting &amp; re-upload comparisons</li>
										<li>Contextual Dr. AI coaching across all 5 chapters</li>
										<li>1 free formatted final export per account</li>
									</ul>
								</div>

								{#if referralCode}
									<div class="referral-block">
										<label for="referral-code" class="sub-label">Your referral code</label>
										<div class="referral-row">
											<input
												id="referral-code"
												type="text"
												value={referralCode}
												readonly
												class="readonly-input code-input"
											/>
											<button
												type="button"
												class="btn btn-secondary"
												aria-label="Copy referral code"
												onclick={handleCopyCode}
											>
												<Icon name={copied ? 'check' : 'copy'} size={16} />
												<span>{copied ? 'Copied' : 'Copy'}</span>
											</button>
											<a
												class="btn btn-secondary"
												href={whatsappHref}
												target="_blank"
												rel="noopener noreferrer"
											>
												<Icon name="share" size={16} />
												<span>Share on WhatsApp</span>
											</a>
										</div>
									</div>
								{/if}
							</div>
						</div>
					</section>

					<!-- 3. Privacy & your data -->
					<section class="card settings-card" aria-labelledby="privacy-heading">
						<div class="settings-row">
							<div class="row-info">
								<h2 id="privacy-heading">Privacy &amp; your data</h2>
								<p>How we handle your project drafts and how to download a copy.</p>
							</div>

							<div class="row-controls stack">
								<div class="assurance-grid">
									<div class="assurance-item">
										<span class="assurance-icon"><Icon name="lock" size={18} /></span>
										<strong>Stored privately</strong>
										<p>Uploaded chapters stay in private per-account storage.</p>
									</div>
									<div class="assurance-item">
										<span class="assurance-icon"><Icon name="shield" size={18} /></span>
										<strong>Originals untouched</strong>
										<p>Dr. AI reviews your chapters without altering your uploaded files.</p>
									</div>
									<div class="assurance-item">
										<span class="assurance-icon"><Icon name="sliders" size={18} /></span>
										<strong>You're in control</strong>
										<p>Export a copy or permanently delete your data anytime.</p>
									</div>
								</div>

								{#if exportError}
									<p class="banner banner-error" role="alert">{exportError}</p>
								{/if}

								<div class="privacy-actions">
									<button
										type="button"
										class="btn btn-secondary"
										disabled={exporting}
										onclick={handleExportData}
									>
										<Icon name="download" size={16} />
										<span>{exporting ? 'Preparing export…' : 'Export my data'}</span>
									</button>
									<span class="legal-links">
										<a href="/privacy">Privacy Policy</a> · <a href="/terms">Terms of Use</a>
									</span>
								</div>
							</div>
						</div>
					</section>

					<!-- 4. Danger zone -->
					<section class="card settings-card danger-zone" aria-labelledby="danger-heading">
						<div class="settings-row">
							<div class="row-info">
								<h2 id="danger-heading" class="danger-title">Delete account</h2>
								<p>Permanently remove your account and all project files.</p>
							</div>

							<div class="row-controls stack">
								<p class="danger-copy">
									Deleting your account permanently removes your <strong>account</strong>,
									<strong>project</strong>, <strong>uploaded chapters</strong>, and
									<strong>review notes</strong> from our servers. This action cannot be undone.
								</p>
								<div>
									<button
										type="button"
										class="btn btn-danger-solid"
										onclick={openDeleteModal}
									>
										<Icon name="trash" size={16} />
										<span>Delete account and data</span>
									</button>
								</div>
							</div>
						</div>
					</section>
				</div>

				<!-- 5. Quiet Sign out -->
				<div class="signout-row">
					<button type="button" class="signout-link" onclick={handleSignOut}>
						<Icon name="logout" size={16} />
						<span>Sign out</span>
					</button>
				</div>
			{/if}
		</AsyncState>
	{/if}
</div>

{#if deleteModalOpen}
	<div
		class="modal-backdrop"
		role="presentation"
		onclick={(e) => {
			if (e.target === e.currentTarget) closeDeleteModal();
		}}
	>
		<div
			class="modal"
			role="dialog"
			aria-modal="true"
			aria-labelledby="delete-modal-title"
			bind:this={modalEl}
		>
			<h2 id="delete-modal-title">Permanently delete your account?</h2>
			<p class="modal-copy">
				This cannot be undone. It will permanently delete your account, project, uploaded chapters,
				and review notes.
			</p>

			{#if deleteError}
				<p class="banner banner-error" role="alert">{deleteError}</p>
			{/if}

			<div class="field">
				<label for="delete-confirm-input">
					Type <strong>DELETE</strong> to confirm
				</label>
				<input
					id="delete-confirm-input"
					type="text"
					bind:value={deleteConfirmText}
					autocomplete="off"
					placeholder="DELETE"
					disabled={deleting}
				/>
			</div>

			<div class="modal-actions">
				<button
					type="button"
					class="btn btn-secondary"
					bind:this={cancelBtnEl}
					disabled={deleting}
					onclick={closeDeleteModal}
				>
					Cancel
				</button>
				<button
					type="button"
					class="btn btn-danger-solid"
					disabled={deleteConfirmText.trim() !== 'DELETE' || deleting}
					onclick={handleDeleteAccount}
				>
					{deleting ? 'Deleting…' : 'Delete account and data'}
				</button>
			</div>
		</div>
	</div>
{/if}

<style>
	.account-page {
		width: 100%;
		max-width: 56rem; /* max-w-4xl */
		margin: 0 auto;
	}
	.page-head {
		margin-bottom: var(--space-6);
	}
	.page-head h1 {
		font-size: 1.875rem; /* 30px */
		font-weight: var(--weight-semibold);
		margin: 0 0 var(--space-1);
	}
	.page-sub {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.toast {
		display: inline-flex;
		align-items: center;
		gap: var(--space-2);
		padding: var(--space-3) var(--space-4);
		margin-bottom: var(--space-5);
		border-radius: var(--radius-md);
		background: var(--color-success-50);
		color: var(--color-success-700);
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
	}
	.sections {
		display: flex;
		flex-direction: column;
		gap: var(--space-6); /* 24px */
	}
	.settings-card {
		padding: var(--space-5);
		border-radius: var(--radius-xl);
		box-shadow: var(--shadow-sm);
	}
	.settings-row {
		display: grid;
		grid-template-columns: 1fr;
		gap: var(--space-5);
	}
	.row-info h2 {
		font-size: 1.125rem; /* 18px */
		font-weight: var(--weight-semibold);
		margin: 0 0 var(--space-1);
	}
	.row-info p {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-text-muted);
	}
	.row-controls {
		min-width: 0;
	}
	.stack {
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
	}
	.identity-bar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--space-3);
		padding-bottom: var(--space-5);
		margin-bottom: var(--space-5);
		border-bottom: 1px solid var(--color-border);
	}
	.avatar-lg {
		display: grid;
		place-items: center;
		width: 48px;
		height: 48px;
		border-radius: var(--radius-full);
		background: var(--color-primary-soft);
		border: 2px solid var(--color-primary-200);
		color: var(--color-primary);
		font-size: var(--text-base);
		font-weight: var(--weight-bold);
		flex-shrink: 0;
	}
	.identity-text {
		display: flex;
		flex-direction: column;
		min-width: 0;
		margin-right: auto;
	}
	.identity-text strong {
		font-size: var(--text-base);
	}
	.identity-text span {
		font-size: var(--text-xs);
		color: var(--color-text-muted);
		overflow-wrap: anywhere;
	}
	.pill-primary {
		display: inline-flex;
		align-items: center;
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
	}
	.fields-grid {
		display: grid;
		grid-template-columns: 1fr;
		column-gap: var(--space-4);
		row-gap: var(--space-4);
		margin-bottom: var(--space-5);
	}
	.fields-grid .field {
		margin-bottom: 0;
	}
	.readonly-input {
		background: var(--color-surface-muted);
		color: var(--color-neutral-700);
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
	.form-footer {
		display: flex;
		justify-content: flex-end;
	}
	.form-footer .btn {
		width: 100%;
	}
	.plan-box {
		padding: var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-bg);
		border: 1px solid var(--color-border);
		display: flex;
		flex-direction: column;
		gap: var(--space-4);
	}
	.plan-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: var(--space-2);
	}
	.inline-link {
		font-size: var(--text-sm);
		font-weight: var(--weight-semibold);
		text-decoration: none;
	}
	.inline-link:hover {
		text-decoration: underline;
	}
	.usage-block {
		display: flex;
		flex-direction: column;
		gap: 6px;
	}
	.usage-labels {
		display: flex;
		justify-content: space-between;
		font-size: var(--text-sm);
	}
	.usage-track {
		height: 7px;
		border-radius: var(--radius-full);
		background: var(--color-border);
		overflow: hidden;
	}
	.usage-track span {
		display: block;
		height: 100%;
		border-radius: var(--radius-full);
		background: var(--color-primary);
	}
	.included-list {
		margin: 0;
		padding-left: var(--space-5);
		font-size: var(--text-sm);
		color: var(--color-neutral-700);
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
	}
	.referral-block {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.sub-label {
		font-size: var(--text-sm);
		font-weight: var(--weight-semibold);
	}
	.referral-row {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.code-input {
		min-height: 48px;
		padding: var(--space-2) var(--space-3);
		border: 1px solid var(--color-border);
		border-radius: var(--radius-md);
		font: inherit;
		font-size: 1rem;
		font-weight: var(--weight-semibold);
		letter-spacing: 0.05em;
	}
	.assurance-grid {
		display: grid;
		grid-template-columns: 1fr;
		gap: var(--space-3);
	}
	.assurance-item {
		padding: var(--space-4);
		border-radius: var(--radius-md);
		background: var(--color-bg);
		border: 1px solid var(--color-border);
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
	}
	.assurance-icon {
		display: grid;
		place-items: center;
		width: 34px;
		height: 34px;
		border-radius: var(--radius-sm);
		background: var(--color-primary-soft);
		color: var(--color-primary);
		margin-bottom: var(--space-1);
	}
	.assurance-item strong {
		font-size: var(--text-sm);
	}
	.assurance-item p {
		margin: 0;
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.privacy-actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: var(--space-4);
	}
	.legal-links {
		font-size: var(--text-xs);
		color: var(--color-text-muted);
	}
	.danger-zone {
		border-color: var(--color-danger-200);
		background: var(--color-danger-surface);
	}
	.danger-title {
		color: var(--color-danger-700);
	}
	.danger-copy {
		margin: 0;
		font-size: var(--text-sm);
		color: var(--color-neutral-700);
	}
	.btn-danger-solid {
		background: var(--color-danger-600);
		color: var(--color-text-on-primary);
	}
	.btn-danger-solid:hover:not(:disabled) {
		background: var(--color-danger-700);
	}
	.signout-row {
		display: flex;
		justify-content: center;
		margin-top: var(--space-6);
	}
	.signout-link {
		display: inline-flex;
		align-items: center;
		gap: var(--space-2);
		min-height: 44px;
		padding: 0 var(--space-4);
		border: none;
		border-radius: var(--radius-md);
		background: transparent;
		color: var(--color-text-muted);
		font: inherit;
		font-size: var(--text-sm);
		font-weight: var(--weight-medium);
		cursor: pointer;
	}
	.signout-link:hover {
		color: var(--color-text);
		background: var(--color-surface-muted);
	}
	.modal-backdrop {
		position: fixed;
		inset: 0;
		z-index: 60;
		display: grid;
		place-items: center;
		padding: var(--space-4);
		background: var(--color-backdrop);
	}
	.modal {
		width: 100%;
		max-width: 440px;
		padding: var(--space-6);
		border-radius: var(--radius-xl);
		background: var(--color-surface);
		border: 1px solid var(--color-border);
		box-shadow: var(--shadow-lg);
	}
	.modal h2 {
		font-size: 1.25rem;
		font-weight: var(--weight-semibold);
		margin: 0 0 var(--space-2);
		color: var(--color-danger-700);
	}
	.modal-copy {
		font-size: var(--text-sm);
		color: var(--color-neutral-700);
		margin-bottom: var(--space-4);
	}
	.modal-actions {
		display: flex;
		flex-direction: column-reverse;
		gap: var(--space-3);
		margin-top: var(--space-5);
	}
	.modal-actions .btn {
		width: 100%;
	}
	@media (min-width: 640px) {
		.fields-grid {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
		.form-footer .btn {
			width: auto;
		}
		.referral-row {
			flex-direction: row;
			flex-wrap: wrap;
			align-items: stretch;
		}
		.code-input {
			flex: 1;
			min-width: 140px;
		}
		.assurance-grid {
			grid-template-columns: repeat(3, minmax(0, 1fr));
		}
		.modal-actions {
			flex-direction: row;
			justify-content: flex-end;
		}
		.modal-actions .btn {
			width: auto;
		}
	}
	@media (min-width: 1024px) {
		.settings-card {
			padding: var(--space-6);
		}
		.settings-row {
			grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
			gap: var(--space-6);
		}
	}
</style>
