import { afterEach, beforeEach, expect, test, vi } from 'vitest';

// Each test loads a fresh session module, so no bearer carries from one test to the next.
type Session = typeof import('../src/session');

let stored: Map<string, string>;

beforeEach(() => {
  stored = new Map();
  vi.stubGlobal('localStorage', {
    getItem: (key: string) => stored.get(key) ?? null,
    setItem: (key: string, value: string) => void stored.set(key, value),
    removeItem: (key: string) => void stored.delete(key),
  });
  vi.resetModules();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

async function load(): Promise<Session> {
  return import('../src/session');
}

function answers(...bodies: [number, unknown][]) {
  const queue = [...bodies];
  const fetcher = vi.fn<typeof fetch>(async () => {
    const next = queue.shift();
    if (next === undefined) {
      throw new Error('no answer left');
    }
    return new Response(JSON.stringify(next[1]), { status: next[0] });
  });
  vi.stubGlobal('fetch', fetcher);
  return fetcher;
}

const SESSION_HEADERS = { 'Content-Type': 'application/json', 'X-Unity-Session': '1' };

test('the device key is made once, kept, reused and of the fingerprint shape', async () => {
  const session = await load();
  const key = session.deviceKey();
  expect(key).toMatch(/^[A-Za-z0-9_-]{43}$/);
  expect(stored.get('unity-device-key')).toBe(key);
  expect(session.deviceKey()).toBe(key);
  const again = await load();
  expect(again.deviceKey()).toBe(key);
});

test('signInOptions posts the device key with the session header and draws only https options', async () => {
  const session = await load();
  const key = session.deviceKey();
  const fetcher = answers([
    200,
    {
      options: [
        { provider: 'MICROSOFT', address: 'https://login.example/authorize?state=x' },
        { provider: 'other', address: 'javascript:alert(1)' },
        { provider: 'plain', address: 'http://login.example/' },
      ],
    },
  ]);
  await expect(session.signInOptions()).resolves.toEqual([
    { provider: 'MICROSOFT', address: 'https://login.example/authorize?state=x' },
  ]);
  expect(fetcher).toHaveBeenCalledExactlyOnceWith('/oauth/session/start', {
    method: 'POST',
    headers: SESSION_HEADERS,
    body: JSON.stringify({ fingerprint: key }),
  });
});

test('signInOptions refuses a refusal', async () => {
  const session = await load();
  answers([403, { error: 'NO_GRANT' }]);
  await expect(session.signInOptions()).rejects.toThrow('answered 403');
});

test('refresh posts the device key with the session header and holds the bearer in memory only', async () => {
  const session = await load();
  const key = session.deviceKey();
  session.rememberSignIn();
  const fetcher = answers([200, { bearer: 'the-bearer', expires_in: 900 }]);
  const changed = vi.fn();
  session.watchSession(changed);
  await expect(session.refresh()).resolves.toBe(true);
  expect(fetcher).toHaveBeenCalledExactlyOnceWith('/oauth/session/refresh', {
    method: 'POST',
    headers: SESSION_HEADERS,
    body: JSON.stringify({ fingerprint: key }),
  });
  expect(session.signedIn()).toBe(true);
  expect(changed).toHaveBeenCalledOnce();
  expect([...stored.values()]).not.toContain('the-bearer');
  // A successful refresh keeps the flag.
  expect(session.remembered()).toBe(true);
});

test('the flag is set before leaving, cleared by a refused refresh and by sign-out', async () => {
  const session = await load();
  expect(session.remembered()).toBe(false);
  session.rememberSignIn();
  expect(session.remembered()).toBe(true);

  answers([401, { error: 'REVOKED' }]);
  await expect(session.refresh()).resolves.toBe(false);
  expect(session.remembered()).toBe(false);
  expect(session.signedIn()).toBe(false);

  session.rememberSignIn();
  answers([200, { bearer: 'the-bearer', expires_in: 900 }]);
  await session.refresh();
  const fetcher = answers([200, null]);
  await session.signOut();
  expect(fetcher).toHaveBeenCalledExactlyOnceWith('/oauth/session/sign-out', {
    method: 'POST',
    headers: SESSION_HEADERS,
    body: JSON.stringify({ fingerprint: session.deviceKey() }),
  });
  expect(session.remembered()).toBe(false);
  expect(session.signedIn()).toBe(false);
});

test('a sign-out that fails keeps the session; a refused one forgets it', async () => {
  const session = await load();
  session.rememberSignIn();
  answers([200, { bearer: 'the-bearer', expires_in: 900 }]);
  await session.refresh();

  answers([500, { error: 'FAILED' }]);
  await expect(session.signOut()).rejects.toThrow('answered 500');
  expect(session.remembered()).toBe(true);
  expect(session.signedIn()).toBe(true);

  answers([401, { error: 'REVOKED' }]);
  await session.signOut();
  expect(session.remembered()).toBe(false);
  expect(session.signedIn()).toBe(false);
});

test('concurrent refreshes share one request', async () => {
  const session = await load();
  const fetcher = answers([200, { bearer: 'the-bearer', expires_in: 900 }]);
  const both = await Promise.all([session.refresh(), session.refresh()]);
  expect(both).toEqual([true, true]);
  expect(fetcher).toHaveBeenCalledOnce();
});

test('rpc sends the bearer once held', async () => {
  const session = await load();
  answers([200, { bearer: 'the-bearer', expires_in: 900 }]);
  await session.refresh();
  const fetcher = answers([200, { element: '0.3.5' }]);
  await session.rpc('urn:public:public:version:1', {});
  expect(fetcher).toHaveBeenCalledExactlyOnceWith('/rpc', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: 'Bearer the-bearer' },
    body: '{"urn":"urn:public:public:version:1","params":{}}',
  });
});

test('rpc resends once after a refresh when its bearer is refused', async () => {
  for (const error of ['REVOKED', 'NO_IDENTITY']) {
    const session = await load();
    answers([200, { bearer: 'the-bearer', expires_in: 900 }]);
    await session.refresh();
    const fetcher = answers([401, { error }], [200, { bearer: 'new-bearer', expires_in: 900 }], [401, { error }]);
    const response = await session.rpc('urn:x:y:z:1', { a: 1 });
    expect(response.status).toBe(401);
    expect(fetcher.mock.calls.map((call) => call[0])).toEqual(['/rpc', '/oauth/session/refresh', '/rpc']);
    expect(fetcher.mock.calls[2][1]?.headers).toEqual({
      'Content-Type': 'application/json',
      Authorization: 'Bearer new-bearer',
    });
    vi.resetModules();
  }
});

test('a refused refresh leaves the first answer, unread', async () => {
  const session = await load();
  answers([200, { bearer: 'the-bearer', expires_in: 900 }]);
  await session.refresh();
  const fetcher = answers([401, { error: 'REVOKED' }], [401, { error: 'REVOKED' }]);
  const response = await session.rpc('urn:x:y:z:1', {});
  expect(fetcher).toHaveBeenCalledTimes(2);
  await expect(response.json()).resolves.toEqual({ error: 'REVOKED' });
});

test.each([
  ['a status other than 401', true, 'urn:x:y:z:1', 403, 'REVOKED'],
  ['another reason', true, 'urn:x:y:z:1', 401, 'NO_GRANT'],
  ['no bearer', false, 'urn:x:y:z:1', 401, 'NO_IDENTITY'],
  ['the auth domain', true, 'urn:auth:y:z:1', 401, 'REVOKED'],
])('rpc never resends for %s', async (_, held, urn, status, error) => {
  const session = await load();
  session.rememberSignIn();
  if (held) {
    answers([200, { bearer: 'the-bearer', expires_in: 900 }]);
    await session.refresh();
  }
  const fetcher = answers([status, { error }]);
  const response = await session.rpc(urn, {});
  expect(response.status).toBe(status);
  expect(fetcher).toHaveBeenCalledOnce();
  await expect(response.json()).resolves.toEqual({ error });
});
