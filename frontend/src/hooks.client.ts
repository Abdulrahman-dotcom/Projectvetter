import type { HandleClientError } from '@sveltejs/kit';
import { captureError } from '$lib/monitoring';

export const handleError: HandleClientError = ({ error, status }) => {
	if (status !== 404) {
		captureError(error, { status });
	}
	return {
		message:
			status === 404
				? "We couldn't find that page."
				: "Something went wrong, we've been notified."
	};
};
