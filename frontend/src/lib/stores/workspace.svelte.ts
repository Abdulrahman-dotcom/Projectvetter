/**
 * Shared workspace store with stale-while-revalidate (SWR) caching.
 *
 * Loads the signed-in user's profile, current project, readiness, and entitlements
 * once at the AppShell level so switching between Overview, Chapters, Dr. AI,
 * Defense Prep, and Account renders instantly (< 50ms) and refreshes in the background.
 */

import { api } from '$lib/api/client';
import type {
	Profile,
	Project,
	ProjectReadiness,
	PublicConfig,
	UserEntitlements
} from '$lib/api/types';

const STALE_MS = 15_000;
const STORAGE_PREFIX = 'pv_ws_cache_v1_';

interface CachedSnapshot {
	savedAt: number;
	profile: Profile | null;
	project: Project | null;
	readiness: ProjectReadiness | null;
	entitlements: UserEntitlements | null;
}

class WorkspaceStore {
	profile = $state<Profile | null>(null);
	project = $state<Project | null>(null);
	readiness = $state<ProjectReadiness | null>(null);
	entitlements = $state<UserEntitlements | null>(null);
	publicConfig = $state<PublicConfig | null>(null);

	hasLoaded = $state(false);
	loading = $state(false);
	revalidating = $state(false);
	error = $state('');

	private activeUserId: string | null = null;
	private lastFetchedAt = 0;
	private inflight: Promise<void> | null = null;

	private storageKey(userId: string): string {
		return `${STORAGE_PREFIX}${userId}`;
	}

	private hydrateFromStorage(userId: string): boolean {
		if (typeof window === 'undefined') return false;
		try {
			const raw = window.sessionStorage.getItem(this.storageKey(userId));
			if (!raw) return false;
			const parsed = JSON.parse(raw) as CachedSnapshot;
			if (!parsed || typeof parsed.savedAt !== 'number') return false;
			// Ignore snapshots older than 10 minutes.
			if (Date.now() - parsed.savedAt > 10 * 60 * 1000) return false;
			this.profile = parsed.profile ?? null;
			this.project = parsed.project ?? null;
			this.readiness = parsed.readiness ?? null;
			this.entitlements = parsed.entitlements ?? null;
			this.hasLoaded = true;
			this.lastFetchedAt = parsed.savedAt;
			return true;
		} catch {
			return false;
		}
	}

	private persistToStorage(userId: string): void {
		if (typeof window === 'undefined') return;
		try {
			const snap: CachedSnapshot = {
				savedAt: Date.now(),
				profile: this.profile,
				project: this.project,
				readiness: this.readiness,
				entitlements: this.entitlements
			};
			window.sessionStorage.setItem(this.storageKey(userId), JSON.stringify(snap));
		} catch {
			// Ignore quota or privacy-mode storage errors.
		}
	}

	clear(): void {
		const prev = this.activeUserId;
		this.activeUserId = null;
		this.profile = null;
		this.project = null;
		this.readiness = null;
		this.entitlements = null;
		this.hasLoaded = false;
		this.loading = false;
		this.revalidating = false;
		this.error = '';
		this.lastFetchedAt = 0;
		this.inflight = null;
		if (prev && typeof window !== 'undefined') {
			try {
				window.sessionStorage.removeItem(this.storageKey(prev));
			} catch {
				// ignore
			}
		}
	}

	async loadPublicConfig(): Promise<PublicConfig | null> {
		if (this.publicConfig) return this.publicConfig;
		try {
			this.publicConfig = await api.getPublicConfig();
			return this.publicConfig;
		} catch {
			return null;
		}
	}

	/**
	 * Ensure workspace data is loaded for `userId`.
	 * - If fresh (< 15s) and already loaded, returns immediately with 0 network calls.
	 * - If stale or hydrated from sessionStorage, shows cached data immediately and
	 *   revalidates silently in the background.
	 */
	async ensureLoaded(userId: string, options: { force?: boolean } = {}): Promise<void> {
		const force = Boolean(options.force);
		if (this.activeUserId !== userId) {
			this.activeUserId = userId;
			this.hasLoaded = false;
			this.lastFetchedAt = 0;
			this.error = '';
			this.hydrateFromStorage(userId);
		}

		const isFresh = this.hasLoaded && Date.now() - this.lastFetchedAt < STALE_MS;
		if (!force && isFresh) return;

		if (this.inflight) return this.inflight;

		const showBlockingLoader = !this.hasLoaded;
		if (showBlockingLoader) {
			this.loading = true;
		} else {
			this.revalidating = true;
		}
		this.error = '';

		const run = (async () => {
			try {
				const [proj, prof, ent] = await Promise.all([
					api.getCurrentProject(),
					api.getProfile().catch(() => this.profile),
					api.getMyEntitlements().catch(() => this.entitlements)
				]);
				if (this.activeUserId !== userId) return;
				this.project = proj;
				this.profile = prof;
				this.entitlements = ent;

				if (proj) {
					const rd = await api.getProjectReadiness(proj.id).catch(() => this.readiness);
					if (this.activeUserId !== userId) return;
					this.readiness = rd;
				} else {
					this.readiness = null;
				}

				this.hasLoaded = true;
				this.lastFetchedAt = Date.now();
				this.persistToStorage(userId);
			} catch (err) {
				if (!this.hasLoaded) {
					this.error =
						err instanceof Error ? err.message : 'Could not load your workspace right now.';
				}
			} finally {
				this.loading = false;
				this.revalidating = false;
				this.inflight = null;
			}
		})();

		this.inflight = run;
		return run;
	}

	setProfile(profile: Profile): void {
		this.profile = profile;
		if (this.activeUserId) this.persistToStorage(this.activeUserId);
	}

	setProject(project: Project | null): void {
		this.project = project;
		if (this.activeUserId) this.persistToStorage(this.activeUserId);
	}

	async refresh(): Promise<void> {
		if (!this.activeUserId) return;
		await this.ensureLoaded(this.activeUserId, { force: true });
	}
}

export const workspace = new WorkspaceStore();
