import { getSupabaseClient, isSupabaseConfigured } from '$lib/supabase';

const DEMO_STORAGE_KEY = 'pv_demo_session';

export interface AuthSession {
	accessToken: string;
	userId: string;
	email: string;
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
				this.session = {
					accessToken: data.session.access_token,
					userId: data.session.user.id,
					email: data.session.user.email ?? ''
				};
			}
			sb.auth.onAuthStateChange((_event, next) => {
				this.session = next
					? {
							accessToken: next.access_token,
							userId: next.user.id,
							email: next.user.email ?? ''
						}
					: null;
			});
		} else {
			this.session = readDemoSession();
		}
		this.ready = true;
	}

	async sendEmailOtp(email: string): Promise<void> {
		const clean = email.trim().toLowerCase();
		if (!clean || !clean.includes('@')) {
			throw new Error('Please enter a valid email address.');
		}
		const sb = getSupabaseClient();
		if (sb) {
			const { error } = await sb.auth.signInWithOtp({
				email: clean,
				options: { shouldCreateUser: true }
			});
			if (error) throw new Error(error.message);
			return;
		}
		// Local preview mode: no external email is sent; accept code 123456 in verifyEmailOtp.
	}

	async verifyEmailOtp(email: string, code: string): Promise<void> {
		const cleanEmail = email.trim().toLowerCase();
		const cleanCode = code.trim();
		if (cleanCode.length < 6) {
			throw new Error('Please enter the 6-digit code from your email.');
		}
		const sb = getSupabaseClient();
		if (sb) {
			const { data, error } = await sb.auth.verifyOtp({
				email: cleanEmail,
				token: cleanCode,
				type: 'email'
			});
			if (error) throw new Error(error.message);
			if (data.session) {
				this.session = {
					accessToken: data.session.access_token,
					userId: data.session.user.id,
					email: data.session.user.email ?? cleanEmail
				};
			}
			return;
		}
		if (cleanCode !== '123456') {
			throw new Error('In local preview mode, enter code 123456.');
		}
		const demo: AuthSession = {
			accessToken: 'local-preview-token',
			userId: `local-${cleanEmail}`,
			email: cleanEmail
		};
		writeDemoSession(demo);
		this.session = demo;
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
