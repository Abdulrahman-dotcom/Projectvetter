<script lang="ts">
	import { page } from '$app/state';
	import { api } from '$lib/api/client';
	import type { CodeValidation, Plan, UserEntitlements } from '$lib/api/types';
	import AsyncState, { type AsyncStatus } from '$lib/components/AsyncState.svelte';
	import FlowHeader from '$lib/components/FlowHeader.svelte';
	import { auth } from '$lib/stores/auth.svelte';

	let status = $state<AsyncStatus>('loading');
	let plans = $state<Plan[]>([]);
	let entitlements = $state<UserEntitlements | null>(null);
	let errorMessage = $state('');

	let codeInput = $state('');
	let codeCheck = $state<CodeValidation | null>(null);
	let validatingCode = $state(false);
	let useInstalments = $state(false);
	let checkingOutPlan = $state<string | null>(null);
	let checkoutError = $state('');
	let verifyMessage = $state('');

	function formatNgn(kobo: number): string {
		const ngn = Math.round(kobo / 100);
		return `₦${ngn.toLocaleString('en-NG')}`;
	}

	function computeDiscountedKobo(plan: Plan): number {
		if (plan.price_kobo === 0) return 0;
		let pct = 0;
		let flat = 0;
		if (codeCheck?.valid) {
			pct += codeCheck.discount_pct;
			flat += codeCheck.discount_kobo;
		}
		if (entitlements?.founding_discount_available) {
			pct += entitlements.founding_discount_pct;
		}
		const capped = Math.min(60, pct);
		const discount = Math.min(plan.price_kobo, Math.round((plan.price_kobo * capped) / 100) + flat);
		return Math.max(10_000, plan.price_kobo - discount);
	}

	function computeDueNowKobo(plan: Plan): number {
		const finalKobo = computeDiscountedKobo(plan);
		return plan.allows_instalments && useInstalments ? Math.round(finalKobo / 2) : finalKobo;
	}

	async function load() {
		if (!auth.ready) return;
		if (!auth.isSignedIn) {
			status = 'empty';
			return;
		}
		status = 'loading';
		errorMessage = '';
		try {
			const [planList, ent] = await Promise.all([api.listPlans(), api.getMyEntitlements()]);
			plans = planList;
			entitlements = ent;

			const ref = page.url.searchParams.get('reference');
			if (ref) {
				const verified = await api.verifyPayment(ref);
				verifyMessage = verified.message;
				entitlements = await api.getMyEntitlements();
			}
			status = 'ready';
		} catch (err) {
			errorMessage = err instanceof Error ? err.message : 'Could not load plans right now.';
			status = 'error';
		}
	}

	$effect(() => {
		if (auth.ready) {
			void auth.session;
			void load();
		}
	});

	async function handleValidateCode(event: SubmitEvent) {
		event.preventDefault();
		if (!codeInput.trim()) return;
		validatingCode = true;
		checkoutError = '';
		try {
			codeCheck = await api.validateCode(codeInput.trim());
		} catch (err) {
			checkoutError = err instanceof Error ? err.message : 'Could not check that code.';
		} finally {
			validatingCode = false;
		}
	}

	async function handleCheckout(plan: Plan) {
		checkingOutPlan = plan.code;
		checkoutError = '';
		verifyMessage = '';
		try {
			const res = await api.createCheckout({
				plan_code: plan.code,
				promo_code: codeCheck?.valid ? codeCheck.code : null,
				use_instalments: plan.allows_instalments && useInstalments
			});
			if (res.authorization_url.includes('test_checkout=1')) {
				const verified = await api.verifyPayment(res.reference);
				verifyMessage = verified.message;
				entitlements = await api.getMyEntitlements();
			} else {
				window.location.href = res.authorization_url;
			}
		} catch (err) {
			checkoutError = err instanceof Error ? err.message : 'Could not start Paystack checkout.';
		} finally {
			checkingOutPlan = null;
		}
	}
</script>

<svelte:head><title>Plans · ProjectVetter AI</title></svelte:head>

<FlowHeader title="Plans &amp; Billing" backHref="/profile" />

{#if !auth.ready}
	<AsyncState status="loading" />
{:else if !auth.isSignedIn}
	<AsyncState
		status="empty"
		emptyTitle="Sign in to view plans"
		emptyMessage="Sign in to see your current access and upgrade options."
	>
		{#snippet emptyAction()}
			<a class="btn btn-primary" href="/login">Sign in</a>
		{/snippet}
	</AsyncState>
{:else}
	<AsyncState {status} {errorMessage} onretry={load}>
		{#if entitlements && !entitlements.payments_enabled}
			<section class="card launch-notice">
				<h2>Everything is free during launch</h2>
				<p>
					You currently have full access to chapter vetting, re-uploads, and Dr. AI coach chat
					within daily fair-use limits. Paid plans are hidden until launch mode ends, and you will
					never lose access to your existing reports.
				</p>
				{#if entitlements.is_founding_student}
					<p class="banner banner-info">
						As a <strong>Founding Student</strong>, you'll automatically receive
						<strong>{entitlements.founding_discount_pct}% off</strong> your first plan once paid
						plans open.
					</p>
				{/if}
				<a class="btn btn-primary" href="/chapters">Back to my chapters</a>
			</section>
		{:else if entitlements}
			{#if verifyMessage}
				<p class="banner banner-success" role="status">{verifyMessage}</p>
			{/if}
			{#if checkoutError}
				<p class="banner banner-error" role="alert">{checkoutError}</p>
			{/if}
			{#if entitlements.founding_discount_available}
				<p class="banner banner-info" role="status">
					<strong>Founding Student perk:</strong> {entitlements.founding_discount_pct}% off is
					automatically applied to your first purchase.
				</p>
			{/if}

			<section class="card controls" aria-label="Discounts and payment options">
				<form class="code-form" onsubmit={handleValidateCode}>
					<div class="field inline-field">
						<label for="promo-code">Referral, promo, or department bundle code</label>
						<div class="code-row">
							<input
								id="promo-code"
								type="text"
								bind:value={codeInput}
								placeholder="e.g. DEPT25 or friend's code"
							/>
							<button type="submit" class="btn btn-secondary" disabled={validatingCode}>
								{validatingCode ? 'Checking…' : 'Apply'}
							</button>
						</div>
					</div>
				</form>
				{#if codeCheck}
					<p class={['banner', codeCheck.valid ? 'banner-success' : 'banner-error']} role="status">
						{codeCheck.message}
					</p>
				{/if}
				<label class="instalment-toggle">
					<input type="checkbox" bind:checked={useInstalments} />
					<span>Pay in 2 instalments (50% now, 50% later) on Project Pass or Priority</span>
				</label>
			</section>

			<div class="plan-grid">
				{#each plans as plan (plan.id)}
					<article class={['card', 'plan-card', { highlighted: plan.is_highlighted }]}>
						{#if plan.is_highlighted}
							<span class="popular-tag">Most popular</span>
						{/if}
						<h2>{plan.name}</h2>
						<p class="desc">{plan.description}</p>
						<div class="price-block">
							<span class="price">
								{plan.price_kobo === 0 ? 'Free' : formatNgn(computeDueNowKobo(plan))}
							</span>
							{#if plan.price_kobo > 0 && computeDiscountedKobo(plan) < plan.price_kobo}
								<span class="strike">{formatNgn(plan.price_kobo)}</span>
							{/if}
							{#if plan.allows_instalments && useInstalments}
								<span class="per">first of 2 instalments</span>
							{:else if plan.per_chapter_ngn}
								<span class="per">≈ ₦{plan.per_chapter_ngn.toLocaleString('en-NG')} per chapter</span>
							{/if}
						</div>
						<ul class="features">
							{#each plan.features as feat (feat)}
								<li>{feat}</li>
							{/each}
						</ul>
						{#if entitlements.active_plan_code === plan.code}
							<span class="current-pill">Current plan</span>
						{:else if plan.price_kobo > 0}
							<button
								type="button"
								class={['btn', plan.is_highlighted ? 'btn-primary' : 'btn-secondary']}
								disabled={checkingOutPlan !== null}
								onclick={() => handleCheckout(plan)}
							>
								{checkingOutPlan === plan.code
									? 'Starting Paystack…'
									: `Pay ${formatNgn(computeDueNowKobo(plan))} with Paystack`}
							</button>
						{/if}
					</article>
				{/each}
			</div>
			<p class="paystack-note">
				Secure NGN payments via Paystack (Card, Bank Transfer, or USSD). Your existing reports are
				always yours to view and download.
			</p>
		{/if}
	</AsyncState>
{/if}

<style>
	.launch-notice {
		max-width: 560px;
	}
	.controls {
		margin-bottom: var(--space-6);
	}
	.inline-field {
		margin-bottom: var(--space-3);
	}
	.code-row {
		display: flex;
		flex-direction: column;
		gap: var(--space-2);
	}
	.code-row input {
		flex: 1;
		min-width: 0;
	}
	.code-row .btn {
		width: 100%;
	}
	@media (min-width: 640px) {
		.code-row {
			flex-direction: row;
			align-items: stretch;
		}
		.code-row .btn {
			width: auto;
		}
	}
	.instalment-toggle {
		display: flex;
		align-items: center;
		gap: var(--space-2);
		font-size: var(--text-sm);
		cursor: pointer;
	}
	.plan-grid {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(230px, 100%), 1fr));
		gap: var(--space-4);
		margin-bottom: var(--space-6);
	}
	.plan-card {
		display: flex;
		flex-direction: column;
		gap: var(--space-3);
	}
	.plan-card.highlighted {
		border: 2px solid var(--color-primary);
		box-shadow: var(--shadow-md);
	}
	.popular-tag {
		align-self: flex-start;
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		background: var(--color-primary);
		color: var(--color-text-on-primary);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
	}
	.plan-card h2 {
		font-size: var(--text-lg);
		margin: 0;
	}
	.desc {
		font-size: var(--text-sm);
		color: var(--color-text-muted);
		margin: 0;
	}
	.price-block {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: var(--space-2);
	}
	.price {
		font-size: var(--text-2xl);
		font-weight: var(--weight-bold);
	}
	.strike {
		font-size: var(--text-sm);
		color: var(--color-text-muted);
		text-decoration: line-through;
	}
	.per {
		width: 100%;
		font-size: var(--text-xs);
		color: var(--color-primary);
		font-weight: var(--weight-medium);
	}
	.features {
		margin: 0 0 auto;
		padding-left: var(--space-5);
		font-size: var(--text-sm);
		display: flex;
		flex-direction: column;
		gap: var(--space-1);
	}
	.current-pill {
		align-self: flex-start;
		padding: var(--space-1) var(--space-3);
		border-radius: var(--radius-full);
		background: var(--color-success-50);
		color: var(--color-success-700);
		font-size: var(--text-xs);
		font-weight: var(--weight-semibold);
	}
	.paystack-note {
		font-size: var(--text-xs);
		color: var(--color-text-muted);
		text-align: center;
	}
</style>
