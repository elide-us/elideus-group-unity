import { renderToStaticMarkup } from 'react-dom/server';
import { afterEach, expect, test, vi } from 'vitest';

import { App, readVersion } from '../src/App';

afterEach(() => {
  vi.unstubAllGlobals();
});

test('the landing page renders its logo, link buttons, repository and contact', () => {
  const page = renderToStaticMarkup(<App />);
  expect(page).toContain('elideus_group_green');
  expect(page).toContain('AI Engineering and Consulting Services');
  for (const label of ['Discord', 'GitHub', 'TikTok', 'BlueSky', 'Suno', 'Patreon', 'repo', 'build']) {
    expect(page).toContain(`>${label}</a>`);
  }
  expect(page).toContain('href="mailto:contact@elideusgroup.com"');
});

test('readVersion posts the version urn to /rpc and answers its element', async () => {
  const answer = vi.fn<typeof fetch>(async () => new Response(JSON.stringify({ element: '0.3.4' })));
  vi.stubGlobal('fetch', answer);
  await expect(readVersion()).resolves.toBe('0.3.4');
  expect(answer).toHaveBeenCalledExactlyOnceWith('/rpc', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{"urn":"urn:public:public:version:1","params":{}}',
  });
});

test('readVersion refuses a refusal and an answer without an element', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async () => new Response(JSON.stringify({ error: 'NO_GRANT' }), { status: 403 })),
  );
  await expect(readVersion()).rejects.toThrow('answered 403');
  vi.stubGlobal(
    'fetch',
    vi.fn<typeof fetch>(async () => new Response('null')),
  );
  await expect(readVersion()).rejects.toThrow('answered no element');
});
