<script lang="ts">
	import Icon from './Icon.svelte';

	let {
		id,
		label,
		value = $bindable(''),
		autocomplete = 'current-password',
		placeholder = 'Enter your password',
		helperText = '',
		error = '',
		required = true,
		minlength = 6,
		disabled = false
	}: {
		id: string;
		label: string;
		value?: string;
		autocomplete?: 'current-password' | 'new-password';
		placeholder?: string;
		helperText?: string;
		error?: string;
		required?: boolean;
		minlength?: number;
		disabled?: boolean;
	} = $props();

	let visible = $state(false);
	const helperId = $derived(`${id}-help`);
	const errorId = $derived(`${id}-error`);
	const describedBy = $derived(
		[helperText ? helperId : '', error ? errorId : ''].filter(Boolean).join(' ') || undefined
	);
</script>

<div class="field">
	<label for={id}>{label}</label>
	<div class="pw-wrap">
		<input
			{id}
			type={visible ? 'text' : 'password'}
			bind:value
			{autocomplete}
			{placeholder}
			{required}
			{minlength}
			{disabled}
			aria-invalid={error ? 'true' : undefined}
			aria-describedby={describedBy}
			class={['pw-input', { 'has-error': Boolean(error) }]}
		/>
		<button
			type="button"
			class="pw-toggle"
			aria-label={visible ? 'Hide password' : 'Show password'}
			aria-pressed={visible}
			{disabled}
			onclick={() => (visible = !visible)}
		>
			<span class={['pw-icon', { revealed: visible }]} aria-hidden="true">
				<Icon name={visible ? 'eye-off' : 'eye'} size={20} />
			</span>
		</button>
	</div>
	{#if helperText}
		<p id={helperId} class="help">{helperText}</p>
	{/if}
	{#if error}
		<p id={errorId} class="field-error" role="alert">{error}</p>
	{/if}
</div>

<style>
	.pw-wrap {
		position: relative;
		display: flex;
		align-items: center;
	}
	.pw-input {
		width: 100%;
		padding-right: 48px;
	}
	.pw-input.has-error {
		border-color: var(--color-danger-700);
	}
	.pw-toggle {
		position: absolute;
		right: 2px;
		top: 50%;
		transform: translateY(-50%);
		display: grid;
		place-items: center;
		width: 44px;
		height: 44px;
		padding: 0;
		border: none;
		border-radius: var(--radius-sm);
		background: transparent;
		color: var(--color-text-muted);
		cursor: pointer;
		transition: color var(--duration-fast) var(--ease-out);
	}
	.pw-toggle:hover:not(:disabled) {
		color: var(--color-text);
	}
	.pw-icon {
		display: inline-flex;
		transition:
			transform var(--duration-fast) var(--ease-out),
			opacity var(--duration-fast) var(--ease-out);
	}
	.pw-icon.revealed {
		transform: scale(1.06);
	}
	.field-error {
		margin: 0;
		font-size: var(--text-xs);
		font-weight: var(--weight-medium);
		color: var(--color-danger-700);
		animation: pv-fade-in var(--duration-fast) var(--ease-out) both;
	}
</style>
