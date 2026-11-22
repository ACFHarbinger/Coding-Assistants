/** Loopback client. A request never leaves 127.0.0.1 or localhost. */

export const WORKTREES_CHANGED = "rp-desk-worktrees";

export const TASKS_CHANGED = "rp-desk-tasks";

export const MEDIA_CHANGED = "rp-desk-media";

export const DEFAULT_CONTROL_URL = "http://127.0.0.1:8877";

let resolvedBase = "";

function acceptBase(raw: string): string {
  const url = new URL(raw.trim());
  if (url.hostname !== "127.0.0.1" && url.hostname !== "localhost") {
    throw new Error(`Control URL host must be loopback, not ${url.hostname}`);
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("Control URL must use http or https");
  }
  if (url.username || url.password || url.search || url.hash) {
    throw new Error("Control URL must not include credentials or a query");
  }
  return url.origin;
}

export function controlBase(): string {
  if (resolvedBase) return resolvedBase;
  return acceptBase(import.meta.env.VITE_CONTROL_URL || DEFAULT_CONTROL_URL);
}

/** Prefer the URL the Tauri shell publishes. The browser build keeps the default. */
export async function initControl(): Promise<void> {
  try {
    const { invoke } = await import("@tauri-apps/api/core");
    const published = await invoke<string>("control_url");
    resolvedBase = acceptBase(published);
  } catch {
    resolvedBase = acceptBase(import.meta.env.VITE_CONTROL_URL || DEFAULT_CONTROL_URL);
  }
}

async function read(response: Response): Promise<unknown> {
  const text = await response.text();
  const body = text ? (JSON.parse(text) as unknown) : {};
  if (!response.ok) {
    const message = body && typeof body === "object" && "error" in body ? String((body as { error: unknown }).error) : `Request failed (${response.status})`;
    throw new Error(message);
  }
  return body;
}

function options(method: string, body?: BodyInit, contentType?: string): RequestInit {
  const headers = new Headers();
  if (contentType) headers.set("content-type", contentType);
  return {
    method,
    body,
    headers,
    redirect: "error",
    credentials: "omit",
    cache: "no-store",
    referrerPolicy: "no-referrer",
  };
}

export async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${controlBase()}${path}`, options("GET"));
  return (await read(response)) as T;
}

export async function postJson<T>(path: string, payload: unknown): Promise<T> {
  const response = await fetch(`${controlBase()}${path}`, options("POST", JSON.stringify(payload), "application/json"));
  return (await read(response)) as T;
}

export async function putJson<T>(path: string, payload: unknown): Promise<T> {
  const response = await fetch(`${controlBase()}${path}`, options("PUT", JSON.stringify(payload), "application/json"));
  return (await read(response)) as T;
}

export async function patchJson<T>(path: string, payload: unknown): Promise<T> {
  const response = await fetch(`${controlBase()}${path}`, options("PATCH", JSON.stringify(payload), "application/json"));
  return (await read(response)) as T;
}

export async function postPng<T>(path: string, bytes: ArrayBuffer, name?: string): Promise<T> {
  const init = options("POST", bytes, "image/png");
  if (name) (init.headers as Headers).set("x-image-name", name);
  const response = await fetch(`${controlBase()}${path}`, init);
  return (await read(response)) as T;
}

export function pngUrl(path: string): string {
  return `${controlBase()}${path}${path.includes("?") ? "&" : "?"}t=${Date.now()}`;
}
