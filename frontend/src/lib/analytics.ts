/**
 * Privacy-friendly funnel analytics (Plausible / Umami).
 * - Strictly allowlisted to the 7 product funnel events.
 * - Never sends document text, titles, emails, usernames, or cookies.
 */
export type FunnelEvent =
	| 'sign_up'
	| 'project_created'
	| 'chapter_uploaded'
	| 'review_viewed'
	| 'note_resolved'
	| 'defense_pack_built'
	| 'export_downloaded';

export type SafeEventProps = {
	chapter_number?: number;
	file_type?: 'docx' | 'pdf';
	export_format?: string;
};

type AnalyticsWindow = Window & {
	plausible?: (event: string, options?: { props?: Record<string, string | number> }) => void;
	umami?: { track: (event: string, data?: Record<string, string | number>) => void };
};

let initialized = false;

export function sanitizeProps(props?: SafeEventProps): Record<string, string | number> | undefined {
	if (!props) return undefined;
	const clean: Record<string, string | number> = {};
	if (typeof props.chapter_number === 'number' && Number.isFinite(props.chapter_number)) {
		clean.chapter_number = Math.trunc(props.chapter_number);
	}
	if (props.file_type === 'docx' || props.file_type === 'pdf') {
		clean.file_type = props.file_type;
	}
	if (typeof props.export_format === 'string' && props.export_format.trim()) {
		clean.export_format = props.export_format.trim().slice(0, 32);
	}
	return Object.keys(clean).length > 0 ? clean : undefined;
}

export function initAnalytics(): void {
	if (initialized || typeof document === 'undefined') return;
	initialized = true;

	const publicEnv = import.meta.env as Record<string, string | undefined>;
	const plausibleDomain = (publicEnv.PUBLIC_PLAUSIBLE_DOMAIN ?? '').trim();
	if (plausibleDomain) {
		const script = document.createElement('script');
		script.defer = true;
		script.dataset.domain = plausibleDomain;
		script.src =
			(publicEnv.PUBLIC_PLAUSIBLE_SCRIPT_URL ?? '').trim() ||
			'https://plausible.io/js/script.tagged-events.js';
		document.head.appendChild(script);
	}

	const umamiId = (publicEnv.PUBLIC_UMAMI_WEBSITE_ID ?? '').trim();
	const umamiSrc = (publicEnv.PUBLIC_UMAMI_SCRIPT_URL ?? '').trim();
	if (umamiId && umamiSrc) {
		const script = document.createElement('script');
		script.defer = true;
		script.dataset.websiteId = umamiId;
		script.src = umamiSrc;
		document.head.appendChild(script);
	}
}

export function trackEvent(event: FunnelEvent, props?: SafeEventProps): void {
	if (typeof window === 'undefined') return;
	const clean = sanitizeProps(props);
	const win = window as AnalyticsWindow;
	try {
		if (typeof win.plausible === 'function') {
			win.plausible(event, clean ? { props: clean } : undefined);
		}
		if (win.umami && typeof win.umami.track === 'function') {
			win.umami.track(event, clean);
		}
	} catch {
		// Analytics must never interrupt user flows.
	}
}
