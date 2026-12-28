import type { Chapter, ChapterReadinessItem, ProjectReadiness } from '$lib/api/types';

export interface OpenNoteInfo {
	chapterNumber: number;
	chapterId: string;
	note: string;
}

export interface ReadinessSummary {
	hasProject: boolean;
	readyCount: number;
	totalChapters: number;
	openNotesCount: number;
	allChaptersApproved: boolean;
	isDefenseReady: boolean;
	readinessPct: number;
	pillLabel: string;
	pillCompactLabel: string;
	homeSubtitle: string;
	nextChapter: Chapter | ChapterReadinessItem | null;
	nextOpenNote: OpenNoteInfo | null;
}

export function chapterProgressValue(
	ch: Pick<Chapter, 'status'> & { latest_score?: number | null },
	reportScore?: number | null
): number {
	if (ch.status === 'ready') return 100;
	if (ch.status === 'needs_fixes') {
		const score = reportScore ?? ch.latest_score ?? null;
		if (score !== null && score !== undefined) {
			return Math.max(15, Math.min(95, score));
		}
		return 55;
	}
	if (ch.status === 'vetting') return 40;
	if (ch.status === 'uploaded') return 30;
	return 0;
}

export function isChapterInProgress(status: Chapter['status']): boolean {
	return status === 'uploaded' || status === 'vetting' || status === 'needs_fixes';
}

/**
 * Single source of truth for project readiness across Home, TopBar, Dr. AI, and Defense Prep.
 * Defense-ready = all 5 chapters approved (status === 'ready') AND zero open review notes.
 */
export function computeReadiness(
	readiness: ProjectReadiness | null,
	fallbackChapters?: Chapter[]
): ReadinessSummary {
	const chapters = readiness?.chapters ?? fallbackChapters ?? [];
	const hasProject = readiness !== null || (fallbackChapters !== undefined && fallbackChapters.length > 0);
	const totalChapters = readiness?.total_chapters ?? (chapters.length || 5);
	const readyCount =
		readiness?.ready_count ?? chapters.filter((c) => c.status === 'ready').length;
	const openNotesCount =
		readiness?.open_issues_count ??
		(readiness?.chapters.reduce((sum, ch) => sum + (ch.open_issues_count ?? 0), 0) ?? 0);

	const allChaptersApproved = hasProject && totalChapters >= 5 && readyCount === totalChapters;
	const isDefenseReady =
		readiness?.defense_ready ?? (allChaptersApproved && openNotesCount === 0);

	const readinessPct =
		chapters.length > 0
			? isDefenseReady
				? 100
				: Math.round(
						chapters.reduce((acc, ch) => acc + chapterProgressValue(ch), 0) / chapters.length
					)
			: 0;

	const nextChapter =
		chapters.find((c) => c.status !== 'ready') ??
		(readiness?.chapters.find((c) => (c.open_issues_count ?? 0) > 0) ?? null);

	let nextOpenNote: OpenNoteInfo | null = null;
	if (readiness) {
		const chWithNote = readiness.chapters.find(
			(c) => (c.open_issues_count ?? 0) > 0 && c.top_open_note
		);
		if (chWithNote && chWithNote.top_open_note) {
			nextOpenNote = {
				chapterNumber: chWithNote.number,
				chapterId: chWithNote.id,
				note: chWithNote.top_open_note
			};
		}
	}

	const noteWord = openNotesCount === 1 ? 'note' : 'notes';

	let pillLabel = `${readyCount} of ${totalChapters} chapters ready · ${readinessPct}%`;
	let pillCompactLabel = `${readyCount}/${totalChapters} ready · ${readinessPct}%`;
	let homeSubtitle = "Let's set up your project";

	if (hasProject) {
		if (isDefenseReady) {
			pillLabel = 'Defense ready · 100%';
			pillCompactLabel = 'Defense ready';
			homeSubtitle = "You're ready for your defense";
		} else if (allChaptersApproved && openNotesCount > 0) {
			pillLabel = `Almost there: ${openNotesCount} open ${noteWord}`;
			pillCompactLabel = `${openNotesCount} open ${noteWord}`;
			homeSubtitle = `Almost there: ${openNotesCount} open ${noteWord}`;
		} else if (nextChapter) {
			const chNotes =
				'open_issues_count' in nextChapter ? (nextChapter.open_issues_count ?? 0) : 0;
			if (nextChapter.status === 'needs_fixes') {
				homeSubtitle =
					chNotes > 0
						? `Chapter ${nextChapter.number} has ${chNotes} ${chNotes === 1 ? 'note' : 'notes'} waiting`
						: `Chapter ${nextChapter.number} has notes waiting`;
			} else if (nextChapter.status === 'vetting') {
				homeSubtitle = `Dr. AI is reviewing Chapter ${nextChapter.number}`;
			} else if (nextChapter.status === 'uploaded') {
				homeSubtitle = `Chapter ${nextChapter.number} is uploaded and ready for review`;
			} else if (readyCount > 0) {
				homeSubtitle = `${readyCount} of ${totalChapters} chapters ready — up next: Chapter ${nextChapter.number}`;
			} else {
				homeSubtitle = `Start by uploading Chapter ${nextChapter.number}: ${nextChapter.title}`;
			}
		}
	}

	return {
		hasProject,
		readyCount,
		totalChapters,
		openNotesCount,
		allChaptersApproved,
		isDefenseReady,
		readinessPct,
		pillLabel,
		pillCompactLabel,
		homeSubtitle,
		nextChapter,
		nextOpenNote
	};
}
