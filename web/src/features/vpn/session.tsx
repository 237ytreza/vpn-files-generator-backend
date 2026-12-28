import { createContext, useContext, useEffect, useState, useCallback, type ReactNode } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { request, ApiError, type Auth, type User } from './api';
interface Session { user: User | null; ready: boolean; token: string | null; signIn: (auth: Auth) => void; signOut: () => void; call: <T>(path: string, options?: RequestInit) => Promise<T> }
const SessionContext = createContext<Session | null>(null);
export function SessionProvider({ children }: { children: ReactNode }) {
 const [auth, setAuth] = useState<Auth | null>(null); const [ready, setReady] = useState(false); const queryClient = useQueryClient();
 const signOut = useCallback(() => { sessionStorage.removeItem('vpn_session'); setAuth(null); queryClient.removeQueries({ predicate: q => q.queryKey[0] === 'private' }); }, [queryClient]);
 const signIn = useCallback((value: Auth) => { sessionStorage.setItem('vpn_session', JSON.stringify(value)); setAuth(value); }, []);
 useEffect(() => { try { const raw = sessionStorage.getItem('vpn_session'); if (raw) { const saved = JSON.parse(raw) as Auth; if (saved.access_token && saved.user?.id) setAuth(saved); } } catch { sessionStorage.removeItem('vpn_session'); } setReady(true); }, []);
 async function call<T>(path: string, options?: RequestInit): Promise<T> {
  if (!auth) throw new ApiError('Please sign in / Veuillez vous connecter', 401);
  try { return await request<T>(path, options, auth.access_token); } catch (error) {
   if (!(error instanceof ApiError) || error.status !== 401) throw error;
   let renewed: Auth;
   try { renewed = await request<Auth>('/auth/refresh', { method: 'POST', body: JSON.stringify({ refresh_token: auth.refresh_token }) }); } catch (refreshError) { signOut(); throw refreshError; }
   signIn({ ...auth, ...renewed, user: renewed.user ?? auth.user });
   return request<T>(path, options, renewed.access_token);
  }
 }
 return <SessionContext.Provider value={{ user: auth?.user ?? null, ready, token: auth?.access_token ?? null, signIn, signOut, call }}>{children}</SessionContext.Provider>;
}
export function useSession() { const value = useContext(SessionContext); if (!value) throw new Error('SessionProvider required'); return value; }
