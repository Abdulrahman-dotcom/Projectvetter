import { api } from '$lib/api/client';
import { getSupabaseClient, isSupabaseConfigured } from '$lib/supabase';

const DEMO_STORAGE_KEY = 'pv_demo_session';
const DEMO_USERS_KEY = 'pv_demo_users';

export const USERNAME_RE = /^[a-z0-9_]{3,20}$/;
export const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const LOCAL_HOSTS = new Set(['localhost', '127.0.0.1', '[::1]']);

/**
 * Demo/local auth is strictly disallowed in production builds served on non-localhost hosts.
 */
export function isDemoAuthAllowed(
	isProd: boolean = Boolean(import.meta.env.PROD),
	hostname: string = typeof window !== 'undefined' ? window.location.hostname : 'localhost'
): boolean {
	if (!isProd) return true;
	return LOCAL_HOSTS.has(hostname.toLowerCase());
}

/**
 * Fails loudly when a production build on a live host is missing PUBLIC_SUPABASE_* config.
 */
export function assertProductionAuthConfigured(options?: {
	supabaseConfigured?: boolean;
	isProd?: boolean;
	hostname?: string;
}): void {
	const configured = options?.supabaseConfigured ?? isSupabaseConfigured;
	if (configured) return;
	if (!isDemoAuthAllowed(options?.isProd, options?.hostname)) {
		throw new Error(
			'Authentication is misconfigured: PUBLIC_SUPABASE_URL and PUBLIC_SUPABASE_ANON_KEY are required in production.'
		);
	}
}

export interface AuthSession {
	accessToken: string;
	userId: string;
	email: string;
	username?: string;
	isAdmin?: boolean;
}

interface DemoUserRecord {
	userId: string;
	username: string;
	email: string;
	password: string;
}

export function validateUsername(raw: string): {
	valid: boolean;
	normalized: string;
	error: string;
} {
	const normalized = raw.trim().toLowerCase();
	if (!normalized) {
		return { valid: false, normalized, error: 'Please choose a username.' };
	}
	if (normalized.includes('@')) {
		return { valid: false, normalized, error: 'Username cannot look like an email address.' };
	}
	if (!USERNAME_RE.test(normalized)) {
		return {
			valid: false,
			normalized,
			error: 'Use 3–20 lowercase letters, numbers, or underscores only.'
		};
	}
	return { valid: true, normalized, error: '' };
}

export function validateEmail(raw: string): { valid: boolean; normalized: string; error: string } {
	const normalized = raw.trim().toLowerCase();
	if (!normalized) {
		return { valid: false, normalized, error: 'Please enter your email address.' };
	}
	if (!EMAIL_RE.test(normalized)) {
		return { valid: false, normalized, error: 'Please enter a valid email address.' };
	}
	return { valid: true, normalized, error: '' };
}

function readDemoUsers(): DemoUserRecord[] {
	if (typeof window === 'undefined') return [];
	try {
		const raw = window.localStorage.getItem(DEMO_USERS_KEY);
		if (raw) {
			return JSON.parse(raw) as DemoUserRecord[];
		}
	} catch {
		// ignore
	}
	// Seed one backfilled demo user for local preview testing.
	const seeded: DemoUserRecord[] = [
		{
			userId: 'local-backfilled-ada',
			username: 'ada_unilag',
			email: 'ada@unilag.edu.ng',
			password: 'Password123!'
		}
	];
	writeDemoUsers(seeded);
	return seeded;
}

function writeDemoUsers(users: DemoUserRecord[]): void {
	if (typeof window === 'undefined') return;
	try {
		window.localStorage.setItem(DEMO_USERS_KEY, JSON.stringify(users));
	} catch {
		// ignore
	}
}

function readDemoSession(): AuthSession | null {
	if (typeof window === 'undefined') return null;
	try {
		const raw = window.sessionStorage.getItem(DEMO_STORAGE_KEY);
		return raw ? (JSON.parse(raw) as AuthSession) : null;
	} catch {
		return null;
	}
}

function writeDemoSession(session: AuthSession | null): void {
	if (typeof window === 'undefined') return;
	if (session) {
		window.sessionStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(session));
	} else {
		window.sessionStorage.removeItem(DEMO_STORAGE_KEY);
	}
}

function mapSupabaseSession(next: {
	access_token: string;
	user: {
		id: string;
		email?: string;
		user_metadata?: Record<string, unknown>;
		app_metadata?: Record<string, unknown>;
	};
}): AuthSession {
	const email = next.user.email ?? '';
	const metaUsername =
		typeof next.user.user_metadata?.username === 'string' && next.user.user_metadata.username.trim()
			? next.user.user_metadata.username.trim().toLowerCase()
			: email.split('@')[0]?.toLowerCase() || '';
	const isAdmin = next.user.app_metadata?.role === 'admin' || metaUsername === 'admin';
	return {
		accessToken: next.access_token,
		userId: next.user.id,
		email,
		username: metaUsername,
		isAdmin
	};
}

class AuthStore {
	session = $state<AuthSession | null>(null);
	ready = $state(false);
	readonly mode = isSupabaseConfigured ? 'supabase' : 'local';

	get isSignedIn(): boolean {
		return this.session !== null;
	}

	async init(): Promise<void> {
		if (this.ready) return;
		const sb = getSupabaseClient();
		if (sb) {
			const { data } = await sb.auth.getSession();
			if (data.session) {
				this.session = mapSupabaseSession(data.session);
			}
			sb.auth.onAuthStateChange((_event, next) => {
				this.session = next ? mapSupabaseSession(next) : null;
			});
		} else if (isDemoAuthAllowed()) {
			this.session = readDemoSession();
		} else {
			this.session = null;
			console.error(
				'Authentication is misconfigured: PUBLIC_SUPABASE_URL and PUBLIC_SUPABASE_ANON_KEY are required in production.'
			);
		}
		this.ready = true;
	}

	setUsername(nextUsername: string): void {
		const clean = nextUsername.trim().toLowerCase();
		if (!this.session || !clean) return;
		this.session = { ...this.session, username: clean };
		if (!getSupabaseClient()) {
			writeDemoSession(this.session);
			const users = readDemoUsers();
			const idx = users.findIndex((u) => u.userId === this.session?.userId);
			if (idx >= 0) {
				users[idx] = { ...users[idx], username: clean };
				writeDemoUsers(users);
			}
		}
	}

	async checkUsernameAvailable(rawUsername: string): Promise<{ available: boolean; valid: boolean }> {
		const check = validateUsername(rawUsername);
		if (!check.valid) {
			return { available: false, valid: false };
		}
		const sb = getSupabaseClient();
		if (sb) {
			try {
				return await api.checkUsernameAvailable(check.normalized);
			} catch {
				const { data, error } = await sb.rpc('is_username_available', {
					p_username: check.normalized
				});
				if (error) {
					throw new Error('Could not check username availability right now.');
				}
				return { available: Boolean(data), valid: true };
			}
		}
		const users = readDemoUsers();
		const taken = users.some((u) => u.username.toLowerCase() === check.normalized);
		return { available: !taken, valid: true };
	}

	async signInWithPassword(identifier: string, password: string): Promise<void> {
		const clean = identifier.trim().toLowerCase();
		if (!clean || !password) {
			throw new Error('Invalid username or password.');
		}
		const sb = getSupabaseClient();
		if (sb) {
			if (clean.includes('@')) {
				const { data, error } = await sb.auth.signInWithPassword({
					email: clean,
					password
				});
				if (error || !data.session) {
					throw new Error('Invalid username or password.');
				}
				this.session = mapSupabaseSession(data.session);
				return;
			}
			// Username sign-in: resolve username -> email securely on the backend without
			// ever exposing emails to the browser.
			try {
				const res = await api.signInWithIdentifier(clean, password);
				const { data, error } = await sb.auth.setSession({
					access_token: res.access_token,
					refresh_token: res.refresh_token
				});
				if (error || !data.session) {
					throw new Error('Invalid username or password.');
				}
				this.session = mapSupabaseSession(data.session);
				return;
			} catch {
				throw new Error('Invalid username or password.');
			}
		}

		// Local preview mode (strictly blocked in production on non-localhost hosts)
		assertProductionAuthConfigured();
		const users = readDemoUsers();
		const matched = clean.includes('@')
			? users.find((u) => u.email.toLowerCase() === clean)
			: users.find((u) => u.username.toLowerCase() === clean);
		if (!matched || matched.password !== password) {
			throw new Error('Invalid username or password.');
		}
		const demo: AuthSession = {
			accessToken: `local-preview-token:${matched.email}`,
			userId: matched.userId,
			email: matched.email,
			username: matched.username,
			isAdmin: matched.username === 'admin'
		};
		writeDemoSession(demo);
		this.session = demo;
	}

	async signUpWithPassword(
		rawUsername: string,
		rawEmail: string,
		password: string,
		rawFirstName = ''
	): Promise<void> {
		const uCheck = validateUsername(rawUsername);
		if (!uCheck.valid) {
			throw new Error(uCheck.error);
		}
		const eCheck = validateEmail(rawEmail);
		if (!eCheck.valid) {
			throw new Error(eCheck.error);
		}
		if (password.length < 6) {
			throw new Error('Password must be at least 6 characters.');
		}
		const cleanFirstName = rawFirstName.trim();

		const availability = await this.checkUsernameAvailable(uCheck.normalized);
		if (!availability.available) {
			throw new Error('That username is already taken. Please choose another one.');
		}

		const sb = getSupabaseClient();
		if (sb) {
			const { data, error } = await sb.auth.signUp({
				email: eCheck.normalized,
				password,
				options: {
					data: {
						username: uCheck.normalized,
						...(cleanFirstName ? { full_name: cleanFirstName } : {})
					}
				}
			});
			if (error) {
				const msg = (error.message || '').toLowerCase();
				if (msg.includes('already registered') || msg.includes('already exists')) {
					throw new Error('An account with that email already exists. Try signing in instead.');
				}
				if (error.status === 429) {
					throw new Error('Too many sign-up attempts. Please wait a minute and try again.');
				}
				throw new Error("We couldn't create your account. Please check your details and try again.");
			}
			if (data.session) {
				this.session = mapSupabaseSession(data.session);
				if (cleanFirstName) {
					await api.updateProfile({ full_name: cleanFirstName }).catch(() => null);
				}
				return;
			}
			throw new Error("We couldn't sign you in automatically. Please try signing in.");
		}

		// Local preview mode (strictly blocked in production on non-localhost hosts)
		assertProductionAuthConfigured();
		const users = readDemoUsers();
		if (users.some((u) => u.email.toLowerCase() === eCheck.normalized)) {
			throw new Error('An account with that email already exists. Try signing in instead.');
		}
		const created: DemoUserRecord = {
			userId: `local-${eCheck.normalized}`,
			username: uCheck.normalized,
			email: eCheck.normalized,
			password
		};
		writeDemoUsers([...users, created]);
		const demo: AuthSession = {
			accessToken: `local-preview-token:${created.email}`,
			userId: created.userId,
			email: created.email,
			username: created.username,
			isAdmin: created.username === 'admin'
		};
		writeDemoSession(demo);
		this.session = demo;
		if (cleanFirstName) {
			await api.updateProfile({ full_name: cleanFirstName }).catch(() => null);
		}
	}

	async requestPasswordReset(email: string): Promise<void> {
		const clean = email.trim().toLowerCase();
		if (!EMAIL_RE.test(clean)) {
			throw new Error('Please enter a valid email address.');
		}
		const sb = getSupabaseClient();
		if (sb) {
			const redirectTo =
				typeof window !== 'undefined' ? `${window.location.origin}/reset-password` : undefined;
			const { error } = await sb.auth.resetPasswordForEmail(clean, { redirectTo });
			if (error && error.status === 429) {
				throw new Error('Too many reset requests. Please wait a minute and try again.');
			}
		}
	}

	async updatePassword(newPassword: string): Promise<void> {
		if (newPassword.length < 6) {
			throw new Error('Password must be at least 6 characters.');
		}
		const sb = getSupabaseClient();
		if (sb) {
			const { error } = await sb.auth.updateUser({ password: newPassword });
			if (error) {
				throw new Error('This reset link may have expired. Please request a new one.');
			}
		}
	}

	async signOut(): Promise<void> {
		const sb = getSupabaseClient();
		if (sb) {
			await sb.auth.signOut();
		}
		writeDemoSession(null);
		this.session = null;
	}

	async handleSessionExpired(returnTo?: string): Promise<void> {
		if (!this.session) return;
		await this.signOut();
		if (typeof window === 'undefined') return;
		const path = returnTo ?? window.location.pathname + window.location.search;
		if (
			path.startsWith('/login') ||
			path.startsWith('/forgot-password') ||
			path.startsWith('/reset-password')
		) {
			return;
		}
		const params = new URLSearchParams({ expired: '1' });
		if (path.startsWith('/') && !path.startsWith('//')) {
			params.set('next', path);
		}
		window.location.assign(`/login?${params.toString()}`);
	}
}

export const auth = new AuthStore();
