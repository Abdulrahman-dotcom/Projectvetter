export type ChapterType = 'intro' | 'lit_review' | 'method' | 'results' | 'conclusion';
export type ChapterStatus = 'not_started' | 'uploaded' | 'vetting' | 'needs_fixes' | 'ready';
export type FileType = 'docx' | 'pdf';

export interface ChapterDefault {
	number: number;
	chapter_type: ChapterType;
	title: string;
}

export interface PublicConfig {
	ready_score_threshold: number;
	payments_enabled: boolean;
	formatting_enabled: boolean;
	free_period_ends_at: string | null;
	max_upload_mb: number;
	default_chapter_titles: ChapterDefault[];
}

export interface Profile {
	user_id: string;
	email: string | null;
	full_name: string;
	school: string;
	department: string;
	phone: string | null;
	phone_verified_at: string | null;
	is_founding_student: boolean;
	referral_code: string | null;
	created_at: string | null;
}

export interface Chapter {
	id: string;
	project_id: string;
	number: number;
	title: string;
	chapter_type: ChapterType;
	status: ChapterStatus;
	marked_ready_manually: boolean;
	current_version_id: string | null;
	updated_at: string | null;
}

export interface ChapterVersion {
	id: string;
	chapter_id: string;
	version_no: number;
	original_filename: string;
	file_type: FileType;
	size_bytes: number;
	text_hash: string;
	uploaded_at: string;
	job_id?: string | null;
}

export type IssueSeverity = 'critical' | 'major' | 'minor';

export interface RubricScoreItem {
	key: string;
	label: string;
	score: number;
	weight: number;
	comment: string;
}

export interface VettingIssue {
	id: string;
	report_id: string;
	severity: IssueSeverity;
	category: string;
	location_hint: string;
	explanation: string;
	suggested_fix: string;
	status: 'open' | 'resolved';
}

export interface VersionComparison {
	previous_version_no: number;
	previous_score: number;
	score_delta: number;
	improved: string[];
	still_open: string[];
	new_issues: string[];
}

export interface VettingReport {
	id: string;
	chapter_version_id: string;
	chapter_id: string;
	version_no: number;
	overall_score: number;
	ready_score_threshold: number;
	rubric_scores: RubricScoreItem[];
	summary: string;
	issues: VettingIssue[];
	comparison?: VersionComparison | null;
	model: string;
	prompt_version: string;
	detail_level: 'full' | 'limited';
	cached: boolean;
	created_at: string;
}

export interface CoachMessage {
	id: string;
	project_id: string;
	chapter_id: string;
	role: 'user' | 'assistant';
	content: string;
	created_at: string;
}

export interface CoachThread {
	chapter_id: string;
	chapter_number: number;
	chapter_title: string;
	latest_score: number | null;
	open_issues_count: number;
	suggested_prompts: string[];
	messages: CoachMessage[];
}

export interface CoachReply {
	user_message: CoachMessage;
	assistant_message: CoachMessage;
}

export interface JobStatus {
	id: string;
	type: string;
	status: 'pending' | 'running' | 'completed' | 'failed';
	attempts: number;
	last_error: string | null;
	result: Record<string, string> | null;
	created_at: string;
	updated_at: string;
}

export interface Project {
	id: string;
	user_id: string;
	topic: string;
	school: string;
	department: string;
	supervisor_name: string;
	status: 'active' | 'completed' | 'archived';
	chapters: Chapter[];
	created_at: string | null;
	updated_at: string | null;
}
