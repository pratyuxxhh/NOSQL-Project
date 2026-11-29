import { useCallback, useEffect, useState, useSyncExternalStore } from "react";

const API_URL = "http://localhost:8000";

export interface GraphNode {
  id: string;
  label: string;
  caption: string;
  props: Record<string, unknown>;
}
export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  type: string;
}
export interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

// The login token lasts until the browser tab is closed.
const TOKEN_KEY = "token";
const getToken = () => sessionStorage.getItem(TOKEN_KEY);

/** Save (or with null, remove) the token and tell the app that it changed. */
export function setToken(token: string | null) {
  if (token) sessionStorage.setItem(TOKEN_KEY, token);
  else sessionStorage.removeItem(TOKEN_KEY);
  window.dispatchEvent(new Event("auth-change"));
}

function subscribe(onChange: () => void) {
  window.addEventListener("auth-change", onChange);
  return () => window.removeEventListener("auth-change", onChange);
}

export const useLoggedIn = () => useSyncExternalStore(subscribe, () => getToken() !== null);

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const token = getToken();
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
  });
  if (!response.ok) {
    if (response.status === 401 && token) setToken(null); // expired, or the API restarted
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? response.statusText);
  }
  return (await response.json()) as T;
}

/** GET `path` (null = skip) and expose data / error / reload. */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!path) return;
    try {
      setData(await api<T>(path));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [path]);

  useEffect(() => {
    void load();
  }, [load]);

  return { data, error, reload: load };
}
