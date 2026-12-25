import { getSupabaseClient, isSupabaseConfigured } from '$lib/supabase';

const DEMO_STORAGE_KEY = 'pv_demo_session';
const USERNAME_DOMAIN = 'projectvetter.local';
const USERNAME_RE = /^[a-z0-9._-]{3,32}$/;

export interface AuthSession {
	accessToken: string;
	userId: string;
	email: string;
	username?: string;
	isAdmin?: boolean;
}

function toAuthEmail(identifier: string): { authEmail: string; username: string } {
	const clean = identifier.trim().toLowerCase();
	if (!clean) {
		throw new Error('Please enter your username.');
	}
	if (clean.includes('@')) {
		return { authEmail: clean, username: clean.split('@')[0] || clean };
	}
	if (!USERNAME_RE.test(clean)) {
		throw new Error('Username must be 3–32 characters (letters, numbers, ".", "_", or "-").');
	}
	return { authEmail: `${clean}@${USERNAME_DOMAIN}`, username: clean };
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
			? next.user.user_metadata.username.trim()
			: email.split('@')[0] || '';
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
		} else {
			this.session = readDemoSession();
		}
		this.ready = true;
	}

	async signInWithPassword(identifier: string, password: string): Promise<void> {
		const { authEmail, username } = toAuthEmail(identifier);
		if (password.length < 6) {
			throw new Error('Password must be at least 6 characters.');
		}
		const sb = getSupabaseClient();
		if (sb) {
			const { data, error } = await sb.auth.signInWithPassword({
				email: authEmail,
				password
			});
			if (error) {
				console.error('[ProjectVetter Auth] signInWithPassword failed:', error);
				throw new Error('Invalid username or password.');
			}
			if (data.session) {
				this.session = mapSupabaseSession(data.session);
			}
			return;
		}
		const demo: AuthSession = {
			accessToken: `local-preview-token:${authEmail}`,
			userId: `local-${authEmail}`,
			email: authEmail,
			username,
			isAdmin: username === 'admin'
		};
		writeDemoSession(demo);
		this.session = demo;
	}

	async signUpWithPassword(identifier: string, password: string): Promise<void> {
		const { authEmail, username } = toAuthEmail(identifier);
		if (password.length < 6) {
			throw new Error('Password must be at least 6 characters.');
		}
		const sb = getSupabaseClient();
		if (sb) {
			const { data, error } = await sb.auth.signUp({
				email: authEmail,
				password,
				options: {
					data: { username }
				}
			});
			if (error) {
				console.error('[ProjectVetter Auth] signUpWithPassword failed:', error);
				throw new Error("We couldn't create your account. Please check your details and try again.");
			}
			if (data.session) {
				this.session = mapSupabaseSession(data.session);
				return;
			}
			throw new Error(
				'Account created, but email confirmation is turned on in Supabase Auth. Disable "Confirm email" in Supabase Dashboard -> Authentication -> Providers -> Email to allow instant username sign-ups.'
			);
		}
		const demo: AuthSession = {
			accessToken: `local-preview-token:${authEmail}`,
			userId: `local-${authEmail}`,
			email: authEmail,
			username,
			isAdmin: username === 'admin'
		};
		writeDemoSession(demo);
		this.session = demo;
	}

	async requestPasswordReset(email: string): Promise<void> {
		const clean = email.trim().toLowerCase();
		if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(clean)) {
			throw new Error('Please enter a valid email address.');
		}
		const sb = getSupabaseClient();
		if (sb) {
			const redirectTo =
				typeof window !== 'undefined' ? `${window.location.origin}/reset-password` : undefined;
			const { error } = await sb.auth.resetPasswordForEmail(clean, { redirectTo });
			if (error) {
				console.error('[ProjectVetter Auth] resetPasswordForEmail failed:', error);
				if (error.status === 429) {
					throw new Error('Too many reset requests. Please wait a minute and try again.');
				}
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
				console.error('[ProjectVetter Auth] updatePassword failed:', error);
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
}

export const auth = new AuthStore();
