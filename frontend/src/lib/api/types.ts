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
	username?: string | null;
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

export interface Plan {
	id: string;
	code: string;
	name: string;
	description: string;
	price_kobo: number;
	price_ngn: number;
	per_chapter_ngn: number | null;
	scope: 'account' | 'chapter' | 'project';
	is_highlighted: boolean;
	allows_instalments: boolean;
	features: string[];
}

export interface UserEntitlements {
	in_launch_mode: boolean;
	payments_enabled: boolean;
	free_period_ends_at: string | null;
	active_plan_code: string;
	active_plan_name: string;
	is_founding_student: boolean;
	founding_discount_available: boolean;
	founding_discount_pct: number;
	referral_code: string | null;
	vet_runs_limit_per_chapter_day: number | null;
	coach_messages_used_today: number;
	coach_messages_limit_day: number | null;
	exports_used: number;
	exports_limit: number | null;
}

export interface CodeValidation {
	valid: boolean;
	code: string;
	kind: 'referral' | 'promo' | 'group' | null;
	discount_pct: number;
	discount_kobo: number;
	message: string;
}

export interface CheckoutResult {
	reference: string;
	authorization_url: string;
	amount_kobo: number;
	original_amount_kobo: number;
	discount_kobo: number;
	founding_discount_applied: boolean;
	applied_code: string | null;
	instalment_no: number;
	total_instalments: number;
	status: 'pending' | 'success' | 'failed';
}

export interface PaymentVerifyResult {
	reference: string;
	status: 'pending' | 'success' | 'failed';
	plan_code: string;
	entitlement_activated: boolean;
	message: string;
}

export interface ChapterReadinessItem {
	id: string;
	number: number;
	title: string;
	status: ChapterStatus;
	latest_score: number | null;
	open_issues_count?: number;
	top_open_note?: string | null;
	marked_ready_manually: boolean;
	below_recommended_threshold: boolean;
}

export interface ExportItem {
	id: string;
	project_id: string;
	template: string;
	status: 'queued' | 'processing' | 'completed' | 'failed';
	formatly_job_id: string | null;
	integrity: Record<string, string> | null;
	download_url: string | null;
	created_at: string;
}

export interface ProjectReadiness {
	project_id: string;
	project_topic: string;
	unlocked: boolean;
	defense_ready?: boolean;
	open_issues_count?: number;
	ready_count: number;
	total_chapters: number;
	ready_score_threshold: number;
	formatting_enabled: boolean;
	payments_enabled: boolean;
	next_unfinished_chapter: ChapterReadinessItem | null;
	chapters: ChapterReadinessItem[];
	exports: ExportItem[];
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

export interface SignatoryItem {
	name: string;
	role: string;
}

export type CompileTemplateId = 'academic_1_5' | 'academic_2_0';

export interface Project {
	id: string;
	user_id: string;
	topic: string;
	school: string;
	department: string;
	supervisor_name: string;
	student_full_name?: string;
	matric_number?: string;
	faculty?: string;
	degree?: string;
	submission_month?: string;
	submission_year?: string;
	dedication?: string;
	acknowledgements?: string;
	abstract?: string;
	signatories?: SignatoryItem[];
	compile_template?: CompileTemplateId;
	status: 'active' | 'completed' | 'archived';
	chapters: Chapter[];
	created_at: string | null;
	updated_at: string | null;
}

export interface ProjectUpdatePayload {
	topic?: string;
	school?: string;
	department?: string;
	supervisor_name?: string;
	student_full_name?: string;
	matric_number?: string;
	faculty?: string;
	degree?: string;
	submission_month?: string;
	submission_year?: string;
	dedication?: string;
	acknowledgements?: string;
	abstract?: string;
	signatories?: SignatoryItem[];
	compile_template?: CompileTemplateId;
}

export interface CompileSectionInfo {
	key: string;
	label: string;
	included: boolean;
	optional: boolean;
	missing_hint: string;
}

export interface CompileTemplateInfo {
	id: CompileTemplateId;
	label: string;
	description: string;
	line_spacing: number;
	note: string;
}

export interface PanelQuestionItem {
	chapter_number: number;
	chapter_title: string;
	theme: string;
	question: string;
	answer_hint: string;
}

export interface PanelQuestionsResponse {
	project_id: string;
	chapters_fingerprint: string;
	status: 'ready' | 'not_generated';
	cached: boolean;
	model: string;
	disclaimer: string;
	daily_limit: number;
	generations_used_today: number;
	questions: PanelQuestionItem[];
	created_at: string | null;
}

export interface CompilePreview {
	project_id: string;
	has_all_five_chapters: boolean;
	missing_chapters: number[];
	can_compile_docx: boolean;
	docx_disabled_reason: string;
	can_compile_pdf: boolean;
	pdf_disabled_reason: string;
	pdf_engine: 'libreoffice' | 'pypdf_reportlab';
	is_draft: boolean;
	open_notes_count: number;
	estimated_pages: number;
	sections: CompileSectionInfo[];
	warnings: string[];
	templates: CompileTemplateInfo[];
	project: Project;
}
