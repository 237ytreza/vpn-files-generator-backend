import { queryOptions } from '@tanstack/react-query';
export const API_URL = ((import.meta.env['VITE_API_BASE_URL'] as string | undefined) || 'https://vpn-files-generator-backend.vercel.app').replace(/\/$/, '');
export interface User { id: number; email: string; is_admin: boolean; is_verified: boolean; is_premium: boolean; is_premium_plus: boolean; daily_quota: number; diamonds?: number; language: string }
export interface Auth { access_token: string; refresh_token: string; user: User }
export interface Quota { limit: number; used: number; remaining: number; reset_at: string; orange_remaining?: number | null; diamonds?: number }
export interface Premium { is_premium: boolean; is_premium_plus: boolean; days_remaining?: number | null; expires_at?: string | null }
export interface Generation { id: number; filename: string; download_url: string; expires_at: string; content_base64?: string | null }
export interface History extends Generation { vpn_type: string; country: string; network: string; created_at: string }
export interface Country { name: string; available_accounts: number }
export interface Network { name: string }
export class ApiError extends Error { constructor(message: string, public status: number) { super(message); } }
export async function request<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
 const response = await fetch(`${API_URL}/api/v1${path}`, { ...options, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers }, signal: options.signal ?? AbortSignal.timeout(60000) });
 const data: unknown = await response.json().catch(() => null);
 if (!response.ok) { const detail = data && typeof data === 'object' && 'detail' in data ? data.detail : null; throw new ApiError(typeof detail === 'string' ? detail : `Request failed (${response.status})`, response.status); }
 return data as T;
}
export const countriesOptions = queryOptions({ queryKey: ['countries'], queryFn: () => request<Country[]>('/vpn/countries'), staleTime: 60000, retry: 1 });
export const networkOptions = (country: string) => queryOptions({ queryKey: ['networks', country], queryFn: () => request<Network[]>(`/vpn/networks?country=${encodeURIComponent(country)}`), enabled: !!country, staleTime: 60000 });
export function base64Bytes(encoded: string) { return Uint8Array.from(atob(encoded), c => c.charCodeAt(0)); }
export function downloadBlob(filename: string, blob: Blob) { const url = URL.createObjectURL(blob); const a = document.createElement('a'); a.href = url; a.download = filename.replace(/[/\\]/g, '_'); a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); }
export function cacheFile(userId: number, file: Generation) { if (file.content_base64) { try { localStorage.setItem(`vpn_file_${userId}_${file.id}`, JSON.stringify(file)); return true; } catch { return false; } } return false; }
export function cachedFile(userId: number, id: number): Generation | null { try { const raw = localStorage.getItem(`vpn_file_${userId}_${id}`); return raw ? JSON.parse(raw) as Generation : null; } catch { return null; } }
export async function downloadFile(file: Generation, userId: number, token: string) {
 const cached = file.content_base64 ? file : cachedFile(userId, file.id);
 if (cached?.content_base64) { downloadBlob(file.filename, new Blob([base64Bytes(cached.content_base64)], { type: 'application/octet-stream' })); return; }
 // Bearer tokens must never be placed in URLs or sent to a different origin.
 const url = new URL(file.download_url, API_URL);
 if (url.origin !== new URL(API_URL).origin || !url.pathname.startsWith('/api/v1/vpn/download/')) throw new Error('Invalid download URL');
 const response = await fetch(url, { headers: { Authorization: `Bearer ${token}` } });
 if (!response.ok) throw new ApiError('File unavailable on the server. Generate a new file and keep its local copy.', response.status);
 downloadBlob(file.filename, await response.blob());
}
