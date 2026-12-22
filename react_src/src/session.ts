// The page's sign-in session, written by hand until the bindings are generated.
//
// Contract:
//   deviceKey() -> string: the browser's fingerprint, 32 random bytes as base64url, made once
//     and kept in localStorage.
//   remembered() -> boolean: whether a refresh is worth trying.
//   rememberSignIn(): marks a refresh as worth trying; called just before the browser leaves
//     for a provider.
//   signInOptions() -> SignInOption[]: POST /oauth/session/start with the session header and the
//     device key. The start token rides in an HttpOnly cookie the page never sees; the answer
//     carries the options only. Only options whose address is https are answered. Throws on a
//     refusal.
//   refresh() -> boolean: POST /oauth/session/refresh. True holds the new bearer; false is a
//     refusal (a 4xx), which forgets the session. Throws on anything else. Concurrent calls
//     share one request, so a rotated cookie is never sent twice.
//   signOut(): POST /oauth/session/sign-out. A 200, or a refusal (a 4xx: no session is left to
//     revoke), forgets the session; anything else throws and keeps it, so the page still offers
//     Sign out.
//   rpc(urn, params) -> Response: POST /rpc with the bearer when one is held. Resent once, after
//     one successful refresh, only when a call outside the auth domain carried a bearer and was
//     answered 401 with REVOKED or NO_IDENTITY. No other failure is resent. The answer's body is
//     unread.
//   signedIn() / watchSession(listener): whether a bearer is held, for useSyncExternalStore.
//
// The refresh token never reaches this code: it lives in an HttpOnly cookie. The bearer lives
// in this module's memory only, never in storage.

const DEVICE_KEY = 'unity-device-key';
const REMEMBERED = 'unity-session';
// 1 to 128 printable ASCII characters with no space, as Auth checks it.
const FINGERPRINT = /^[\x21-\x7e]{1,128}$/;

export interface SignInOption {
  provider: string;
  address: string;
}

let bearer: string | null = null;
let pending: Promise<boolean> | null = null;
const listeners = new Set<() => void>();

function hold(next: string | null): void {
  if (next !== bearer) {
    bearer = next;
    for (const listener of listeners) {
      listener();
    }
  }
}

function forget(): void {
  localStorage.removeItem(REMEMBERED);
  hold(null);
}

export function remembered(): boolean {
  return localStorage.getItem(REMEMBERED) !== null;
}

export function deviceKey(): string {
  const kept = localStorage.getItem(DEVICE_KEY);
  if (kept !== null && FINGERPRINT.test(kept)) {
    return kept;
  }
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  const made = btoa(String.fromCharCode(...bytes))
    .replaceAll('+', '-')
    .replaceAll('/', '_')
    .replace(/=+$/, '');
  localStorage.setItem(DEVICE_KEY, made);
  return made;
}

export function rememberSignIn(): void {
  localStorage.setItem(REMEMBERED, '1');
}

export function signedIn(): boolean {
  return bearer !== null;
}

export function watchSession(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function isOption(value: unknown): value is SignInOption {
  return (
    typeof value === 'object' &&
    value !== null &&
    'provider' in value &&
    typeof value.provider === 'string' &&
    'address' in value &&
    typeof value.address === 'string'
  );
}

function isHttps(address: string): boolean {
  try {
    return new URL(address).protocol === 'https:';
  } catch {
    return false;
  }
}

// The session addresses read a request only when X-Unity-Session is present, which a cross-site
// form cannot send.
function sessionPost(address: string): Promise<Response> {
  return fetch(address, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Unity-Session': '1' },
    body: JSON.stringify({ fingerprint: deviceKey() }),
  });
}

export async function signInOptions(): Promise<SignInOption[]> {
  const response = await sessionPost('/oauth/session/start');
  if (!response.ok) {
    throw new Error(`/oauth/session/start answered ${response.status}`);
  }
  const body: unknown = await response.json();
  if (typeof body !== 'object' || body === null || !('options' in body) || !Array.isArray(body.options)) {
    throw new Error('/oauth/session/start answered no options');
  }
  const options: unknown[] = body.options;
  return options.filter(isOption).filter((option) => isHttps(option.address));
}

async function refreshOnce(): Promise<boolean> {
  const response = await sessionPost('/oauth/session/refresh');
  if (response.status >= 400 && response.status < 500) {
    forget();
    return false;
  }
  if (!response.ok) {
    throw new Error(`/oauth/session/refresh answered ${response.status}`);
  }
  const body: unknown = await response.json();
  if (typeof body !== 'object' || body === null || !('bearer' in body) || typeof body.bearer !== 'string') {
    throw new Error('/oauth/session/refresh answered no bearer');
  }
  hold(body.bearer);
  return true;
}

export function refresh(): Promise<boolean> {
  pending ??= refreshOnce().finally(() => {
    pending = null;
  });
  return pending;
}

export async function signOut(): Promise<void> {
  const response = await sessionPost('/oauth/session/sign-out');
  if (!response.ok && (response.status < 400 || response.status >= 500)) {
    throw new Error(`/oauth/session/sign-out answered ${response.status}`);
  }
  forget();
}

function rpcPost(urn: string, params: object): Promise<Response> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (bearer !== null) {
    headers.Authorization = `Bearer ${bearer}`;
  }
  return fetch('/rpc', { method: 'POST', headers, body: JSON.stringify({ urn, params }) });
}

// Whether a refusal says the bearer is no longer good. Reads a copy, so the caller's body is unread.
async function bearerRefused(response: Response): Promise<boolean> {
  if (response.status !== 401) {
    return false;
  }
  const body: unknown = await response
    .clone()
    .json()
    .catch(() => null);
  return (
    typeof body === 'object' &&
    body !== null &&
    'error' in body &&
    (body.error === 'REVOKED' || body.error === 'NO_IDENTITY')
  );
}

export async function rpc(urn: string, params: object): Promise<Response> {
  const resendable = bearer !== null && !urn.startsWith('urn:auth:');
  const response = await rpcPost(urn, params);
  if (resendable && (await bearerRefused(response)) && (await refresh())) {
    return rpcPost(urn, params);
  }
  return response;
}
