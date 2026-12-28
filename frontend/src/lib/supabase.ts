import { createClient, type SupabaseClient } from '@supabase/supabase-js';

const url = (
	(import.meta.env.PUBLIC_SUPABASE_URL as string | undefined) ||
	(import.meta.env.VITE_SUPABASE_URL as string | undefined) ||
	''
).trim();
const anonKey = (
	(import.meta.env.PUBLIC_SUPABASE_ANON_KEY as string | undefined) ||
	(import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined) ||
	''
).trim();

export const isSupabaseConfigured = Boolean(url && anonKey);

let _client: SupabaseClient | null = null;

export function getSupabaseClient(): SupabaseClient | null {
	if (!isSupabaseConfigured || !url || !anonKey) return null;
	if (!_client) {
		_client = createClient(url, anonKey, {
			auth: {
				persistSession: true,
				autoRefreshToken: true
			}
		});
	}
	return _client;
}
