import { auth } from '$lib/stores/auth.svelte';
import type {
	Chapter,
	ChapterVersion,
	CheckoutResult,
	CoachReply,
	CoachThread,
	CodeValidation,
	CompilePreview,
	CompileTemplateId,
	ExportItem,
	JobStatus,
	PanelQuestionsResponse,
	PaymentVerifyResult,
	Plan,
	Profile,
	Project,
	ProjectReadiness,
	ProjectUpdatePayload,
	PublicConfig,
	UserEntitlements,
	VettingReport
} from './types';

const API_BASE = (
	(import.meta.env.PUBLIC_API_URL as string | undefined) ||
	(import.meta.env.VITE_API_URL as string | undefined) ||
	'http://localhost:8000/api/v1'
).replace(/\/$/, '');

export class ApiError extends Error {
	readonly status: number;

	constructor(status: number, message: string) {
		super(message);
		this.name = 'ApiError';
		this.status = status;
	}
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
	const headers = new Headers(init.headers);
	if (auth.session?.accessToken) {
		headers.set('Authorization', `Bearer ${auth.session.accessToken}`);
	}
	if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
		headers.set('Content-Type', 'application/json');
	}

	let res: Response;
	try {
		res = await fetch(`${API_BASE}${path}`, { ...init, headers });
	} catch {
		throw new ApiError(0, 'Could not reach the server. Please check your internet connection.');
	}

	if (!res.ok) {
		if (res.status === 401 && !path.startsWith('/auth/') && auth.session) {
			void auth.handleSessionExpired();
		}
		let message = 'Something went wrong. Please try again.';
		try {
			const payload = (await res.json()) as { detail?: string | { message?: string } };
			if (typeof payload.detail === 'string') {
				message = payload.detail;
			} else if (payload.detail && typeof payload.detail.message === 'string') {
				message = payload.detail.message;
			}
		} catch {
			// Ignore non-JSON error bodies.
		}
		throw new ApiError(res.status, message);
	}

	if (res.status === 204) return undefined as T;
	return (await res.json()) as T;
}

export const api = {
	checkHealth: async (timeoutMs = 10000): Promise<{ status: string; environment: string; version: string }> => {
		const controller = new AbortController();
		const timer = setTimeout(() => controller.abort(), timeoutMs);
		try {
			const res = await fetch(`${API_BASE}/health`, {
				method: 'GET',
				signal: controller.signal
			});
			if (!res.ok) {
				throw new ApiError(res.status, 'Server is still starting up.');
			}
			return (await res.json()) as { status: string; environment: string; version: string };
		} catch (err) {
			if (err instanceof ApiError) throw err;
			throw new ApiError(0, 'Server is waking up or unreachable.');
		} finally {
			clearTimeout(timer);
		}
	},

	getPublicConfig: () => request<PublicConfig>('/config/public'),

	checkUsernameAvailable: (username: string) =>
		request<{ available: boolean; valid: boolean }>(
			`/auth/username-available?username=${encodeURIComponent(username)}`
		),
	signInWithIdentifier: (identifier: string, password: string) =>
		request<{
			access_token: string;
			refresh_token: string;
			user_id: string;
			email: string;
			username: string | null;
		}>('/auth/signin', {
			method: 'POST',
			body: JSON.stringify({ identifier, password })
		}),

	getProfile: () => request<Profile>('/me'),
	updateProfile: (
		data: Partial<Pick<Profile, 'username' | 'full_name' | 'school' | 'department' | 'phone'>>
	) => request<Profile>('/me', { method: 'PATCH', body: JSON.stringify(data) }),
	exportMyData: () => request<Record<string, unknown>>('/me/export'),
	deleteAccount: () => request<{ deleted: boolean; message: string }>('/me', { method: 'DELETE' }),

	getCurrentProject: () => request<Project | null>('/projects/current'),
	createProject: (data: {
		topic: string;
		school: string;
		department: string;
		supervisor_name: string;
		chapter_titles?: string[];
	}) => request<Project>('/projects', { method: 'POST', body: JSON.stringify(data) }),
	updateProject: (projectId: string, data: ProjectUpdatePayload) =>
		request<Project>(`/projects/${projectId}`, { method: 'PATCH', body: JSON.stringify(data) }),

	getChapter: (chapterId: string) => request<Chapter>(`/chapters/${chapterId}`),
	updateChapter: (chapterId: string, title: string) =>
		request<Chapter>(`/chapters/${chapterId}`, {
			method: 'PATCH',
			body: JSON.stringify({ title })
		}),
	listChapterVersions: (chapterId: string) =>
		request<ChapterVersion[]>(`/chapters/${chapterId}/versions`),

	getLatestReport: (chapterId: string) => request<VettingReport>(`/chapters/${chapterId}/report`),
	getVersionReport: (versionId: string) => request<VettingReport>(`/versions/${versionId}/report`),
	getJobStatus: (jobId: string) => request<JobStatus>(`/jobs/${jobId}`),
	getCoachThread: (chapterId: string) => request<CoachThread>(`/coach/threads/${chapterId}`),
	sendCoachMessage: (chapterId: string, content: string) =>
		request<CoachReply>(`/coach/threads/${chapterId}/messages`, {
			method: 'POST',
			body: JSON.stringify({ content })
		}),

	getMyEntitlements: () => request<UserEntitlements>('/me/entitlements'),
	listPlans: () => request<Plan[]>('/plans'),
	validateCode: (code: string, planCode = 'project_pass') =>
		request<CodeValidation>('/codes/validate', {
			method: 'POST',
			body: JSON.stringify({ code, plan_code: planCode })
		}),
	createCheckout: (data: {
		plan_code: string;
		chapter_id?: string | null;
		promo_code?: string | null;
		use_instalments?: boolean;
	}) => request<CheckoutResult>('/checkout', { method: 'POST', body: JSON.stringify(data) }),
	verifyPayment: (reference: string) =>
		request<PaymentVerifyResult>(`/payments/${encodeURIComponent(reference)}/verify`),

	getProjectReadiness: (projectId: string) =>
		request<ProjectReadiness>(`/projects/${projectId}/readiness`),
	createProjectExport: (projectId: string, template = 'general_academic') =>
		request<ExportItem>(`/projects/${projectId}/exports`, {
			method: 'POST',
			body: JSON.stringify({ template })
		}),
	markChapterReady: (
		chapterId: string,
		ready: boolean,
		acknowledgeBelowThreshold = false
	) =>
		request<Chapter>(`/chapters/${chapterId}/mark-ready`, {
			method: 'POST',
			body: JSON.stringify({
				ready,
				acknowledge_below_threshold: acknowledgeBelowThreshold
			})
		}),

	uploadChapterVersion: (
		chapterId: string,
		file: File,
		onProgress?: (percent: number) => void,
		idempotencyKey?: string
	): Promise<ChapterVersion> =>
		new Promise((resolve, reject) => {
			const xhr = new XMLHttpRequest();
			xhr.open('POST', `${API_BASE}/chapters/${chapterId}/versions`);
			if (auth.session?.accessToken) {
				xhr.setRequestHeader('Authorization', `Bearer ${auth.session.accessToken}`);
			}
			if (idempotencyKey) {
				xhr.setRequestHeader('Idempotency-Key', idempotencyKey);
			}
			xhr.upload.onprogress = (ev) => {
				if (ev.lengthComputable && onProgress) {
					onProgress(Math.round((ev.loaded / ev.total) * 100));
				}
			};
			xhr.onload = () => {
				try {
					const data = JSON.parse(xhr.responseText) as {
						detail?: string | { message?: string };
					};
					if (xhr.status >= 200 && xhr.status < 300) {
						resolve(data as unknown as ChapterVersion);
					} else {
						const message =
							typeof data.detail === 'string'
								? data.detail
								: data.detail && typeof data.detail.message === 'string'
									? data.detail.message
									: 'Upload failed. Please try again.';
						reject(new ApiError(xhr.status, message));
					}
				} catch {
					reject(new ApiError(xhr.status, 'Upload failed. Please try again.'));
				}
			};
			xhr.onerror = () =>
				reject(new ApiError(0, 'Upload failed. Please check your internet connection.'));

			const form = new FormData();
			form.append('file', file);
			xhr.send(form);
		}),

	downloadExport: async (path: string, fallbackFilename: string): Promise<string> => {
		const headers = new Headers();
		if (auth.session?.accessToken) {
			headers.set('Authorization', `Bearer ${auth.session.accessToken}`);
		}
		let res: Response;
		try {
			res = await fetch(`${API_BASE}${path}`, { method: 'GET', headers });
		} catch {
			throw new ApiError(0, 'Could not reach the server. Please check your internet connection.');
		}
		if (!res.ok) {
			let message = 'Could not generate that export. Please try again.';
			try {
				const payload = (await res.json()) as { detail?: string | { message?: string } };
				if (typeof payload.detail === 'string') message = payload.detail;
				else if (payload.detail?.message) message = payload.detail.message;
			} catch {
				// ignore non-JSON body
			}
			throw new ApiError(res.status, message);
		}
		const cd = res.headers.get('Content-Disposition') ?? '';
		const match = cd.match(/filename="?([^";]+)"?/i);
		const filename = match?.[1] ?? fallbackFilename;
		const blob = await res.blob();
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = filename;
		document.body.appendChild(a);
		a.click();
		a.remove();
		URL.revokeObjectURL(url);
		return filename;
	},

	submitFeedback(pagePath: string, message: string): Promise<{ received: boolean; detail: string }> {
		return request('/feedback', {
			method: 'POST',
			body: JSON.stringify({ page: pagePath, message })
		});
	},

	trySampleChapter(): Promise<{
		project_id: string;
		chapter_id: string;
		version_id: string;
		report_ready: boolean;
	}> {
		return request('/projects/sample', { method: 'POST' });
	},

	getCompilePreview(projectId: string): Promise<CompilePreview> {
		return request(`/projects/${projectId}/compile/preview`);
	},

	getPanelQuestions(projectId: string): Promise<PanelQuestionsResponse> {
		return request(`/projects/${projectId}/panel-questions`);
	},

	generatePanelQuestions(projectId: string): Promise<PanelQuestionsResponse> {
		return request(`/projects/${projectId}/panel-questions`, { method: 'POST' });
	},

	async downloadCompiledProject(
		projectId: string,
		format: 'docx' | 'pdf',
		templateId: CompileTemplateId,
		fallbackFilename: string
	): Promise<string> {
		const token = auth.session?.accessToken;
		const headers = new Headers();
		if (token) headers.set('Authorization', `Bearer ${token}`);
		const res = await fetch(
			`${API_BASE}/projects/${projectId}/compile/${format}?template=${encodeURIComponent(templateId)}`,
			{
				method: 'POST',
				headers
			}
		);
		if (!res.ok) {
			let message = 'Could not compile your project right now. Please try again.';
			try {
				const payload = (await res.json()) as { detail?: string | { message?: string } };
				if (typeof payload.detail === 'string') message = payload.detail;
				else if (payload.detail?.message) message = payload.detail.message;
			} catch {
				// ignore non-JSON body
			}
			throw new ApiError(res.status, message);
		}
		const cd = res.headers.get('Content-Disposition') ?? '';
		const match = cd.match(/filename="?([^";]+)"?/i);
		const filename = match?.[1] ?? fallbackFilename;
		const blob = await res.blob();
		const url = URL.createObjectURL(blob);
		const a = document.createElement('a');
		a.href = url;
		a.download = filename;
		document.body.appendChild(a);
		a.click();
		a.remove();
		URL.revokeObjectURL(url);
		return filename;
	}
};
