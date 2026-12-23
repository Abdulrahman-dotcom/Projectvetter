import type { ChapterStatus } from './api/types';

export const STATUS_LABELS: Record<ChapterStatus, string> = {
	not_started: 'Not started',
	uploaded: 'Uploaded',
	vetting: 'Reviewing…',
	needs_fixes: 'Needs fixes',
	ready: 'Ready'
};

export function formatBytes(bytes: number): string {
	if (bytes < 1024) return `${bytes} B`;
	if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
	return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatShortDate(iso: string): string {
	try {
		return new Intl.DateTimeFormat('en-NG', {
			day: 'numeric',
			month: 'short',
			hour: '2-digit',
			minute: '2-digit'
		}).format(new Date(iso));
	} catch {
		return iso;
	}
}
