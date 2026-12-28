export type ToastTone = 'success' | 'info' | 'error';

export interface ToastItem {
	id: number;
	message: string;
	tone: ToastTone;
}

class ToastStore {
	items = $state<ToastItem[]>([]);
	private nextId = 1;

	show(message: string, tone: ToastTone = 'success', durationMs = 3500): void {
		const id = this.nextId++;
		this.items = [...this.items.slice(-2), { id, message, tone }];
		if (typeof window !== 'undefined' && durationMs > 0) {
			window.setTimeout(() => {
				this.dismiss(id);
			}, durationMs);
		}
	}

	dismiss(id: number): void {
		this.items = this.items.filter((t) => t.id !== id);
	}
}

export const toast = new ToastStore();
