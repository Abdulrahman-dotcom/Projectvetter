import { describe, expect, it } from 'vitest';
import type { ProjectReadiness } from '$lib/api/types';
import { computeReadiness, isChapterInProgress } from './readiness';

function makeReadiness(overrides: Partial<ProjectReadiness> = {}): ProjectReadiness {
	return {
		project_id: 'p1',
		project_topic: 'Solar Microgrids',
		unlocked: true,
		defense_ready: true,
		open_issues_count: 0,
		ready_count: 5,
		total_chapters: 5,
		ready_score_threshold: 75,
		formatting_enabled: false,
		payments_enabled: false,
		next_unfinished_chapter: null,
		chapters: [1, 2, 3, 4, 5].map((n) => ({
			id: `c${n}`,
			number: n,
			title: `Chapter ${n}`,
			status: 'ready',
			latest_score: 85,
			open_issues_count: 0,
			top_open_note: null,
			marked_ready_manually: false,
			below_recommended_threshold: false
		})),
		exports: [],
		...overrides
	};
}

describe('computeReadiness', () => {
	it('marks defense-ready only when all 5 chapters are ready AND zero open notes remain', () => {
		const ready = computeReadiness(makeReadiness());
		expect(ready.isDefenseReady).toBe(true);
		expect(ready.homeSubtitle).toBe("You're ready for your defense");
		expect(ready.nextOpenNote).toBeNull();
	});

	it('shows Almost there when all 5 chapters are ready but open notes remain', () => {
		const base = makeReadiness({
			defense_ready: false,
			open_issues_count: 2
		});
		base.chapters[2].open_issues_count = 2;
		base.chapters[2].top_open_note = 'Add sample size justification.';

		const res = computeReadiness(base);
		expect(res.allChaptersApproved).toBe(true);
		expect(res.isDefenseReady).toBe(false);
		expect(res.homeSubtitle).toBe('Almost there: 2 open notes');
		expect(res.nextOpenNote?.chapterNumber).toBe(3);
	});

	it('identifies in-progress chapters for progress bar visibility', () => {
		expect(isChapterInProgress('not_started')).toBe(false);
		expect(isChapterInProgress('ready')).toBe(false);
		expect(isChapterInProgress('uploaded')).toBe(true);
		expect(isChapterInProgress('vetting')).toBe(true);
		expect(isChapterInProgress('needs_fixes')).toBe(true);
	});
});
