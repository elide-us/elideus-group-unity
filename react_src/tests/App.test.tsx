import { renderToStaticMarkup } from 'react-dom/server';
import { afterEach, expect, test, vi } from 'vitest';

import { public_web_load_route_1 } from '../src/rpc/bindings';
import type { WebNode } from '../src/rpc/bindings';
import { RpcError } from '../src/rpc/transport';
import * as session from '../src/session';
import { capitalise } from '../src/walker/SignInLine';
import { askRoute, Drawn } from '../src/walker/Walker';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function node(element: string, properties: Record<string, string> = {}, children: WebNode[] = []): WebNode {
  return { element, properties: Object.entries(properties).map(([name, value]) => ({ name, value })), children };
}

function link(label: string, address: string, variant: string): WebNode {
  return node('link', { label, address, variant });
}

const HOME = node('container', { layout: 'page' }, [
  node('image', { asset: 'elideus_group_green', alt: 'Elideus Group' }),
  node('text', { value: 'AI Engineering and Consulting Services' }),
  node('container', { layout: 'links' }, [link('Discord', 'https://discord.example/', 'button')]),
  node('container', { layout: 'footer' }, [
    node('container', { layout: 'line' }, [
      node('text', { value: 'v' }),
      node('text', { value: '0.3.7' }),
      node('text', { value: ' running on ' }),
      node('origin'),
    ]),
    node('container', { layout: 'line' }, [
      node('text', { value: 'GitHub ' }),
      link('repo', 'https://github.example/', 'inline'),
    ]),
    node('container', { layout: 'line_spaced' }, [
      node('text', { value: 'Contact us at ' }),
      link('contact@elideusgroup.com', 'mailto:contact@elideusgroup.com', 'inline'),
    ]),
    node('session'),
  ]),
]);

function answer(status: number, body: unknown) {
  const fetcher = vi.fn<typeof fetch>(async () => new Response(JSON.stringify(body), { status }));
  vi.stubGlobal('fetch', fetcher);
  return fetcher;
}

function answerTree(root: WebNode) {
  return answer(200, { element: { slug: '/', template: 'home', root, bindings: [] } });
}

// The markup of the page at `/`, without the class names and styles.
async function draw(): Promise<string> {
  const page = renderToStaticMarkup(<Drawn view={await askRoute('/')} />);
  return page.replace(/<style.*?<\/style>/g, '').replace(/ class="[^"]*"/g, '');
}

test('the walker asks for the address and draws the home tree', async () => {
  vi.stubGlobal('window', { location: { origin: 'https://unity.example' } });
  const fetcher = answerTree(HOME);
  const page = await draw();
  expect(fetcher).toHaveBeenCalledExactlyOnceWith('/rpc', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{"urn":"urn:public:web:load_route:1","params":{"slug":"/"}}',
  });
  expect(page).toMatch(/<main><img [^>]*alt="Elideus Group"/);
  expect(page).toContain('elideus_group_green');
  expect(page).toContain('<p>AI Engineering and Consulting Services</p>');
  expect(page).toMatch(/<a (?=[^>]*target="_blank")(?=[^>]*rel="noopener noreferrer")[^>]*>Discord<\/a>/);
  expect(page).toContain('<p>v0.3.7 running on https://unity.example</p>');
  expect(page).toMatch(/<p>GitHub <a [^>]*>repo<\/a><\/p>/);
  expect(page).toContain('<p>Contact us at <a href="mailto:contact@elideusgroup.com">contact@elideusgroup.com</a></p>');
  expect(page).toMatch(/<p><button[^>]*>Sign in<\/button><\/p><\/div><\/main>$/);
});

test.each([
  [404, false, 'Page not found.', false],
  [401, false, 'Sign in to see this page.', true],
  [403, false, 'Sign in to see this page.', true],
  [403, true, 'You are not allowed to see this page.', false],
  [503, false, 'The site is unavailable. Try again later.', false],
  [500, false, 'Something went wrong.', false],
])('a %i while signed in is %s draws its page', async (status, isSignedIn, line, offersSignIn) => {
  vi.spyOn(session, 'signedIn').mockReturnValue(isSignedIn);
  answer(status, { error: 'REFUSED' });
  const page = await draw();
  expect(page).toContain(`<p>${line}</p>`);
  expect(page.includes('>Sign in</button>')).toBe(offersSignIn);
});

test('a server that cannot be reached draws the failure page', async () => {
  vi.stubGlobal('fetch', vi.fn<typeof fetch>().mockRejectedValue(new TypeError('no network')));
  await expect(draw()).resolves.toContain('Something went wrong.');
});

test.each([
  ['an unknown element', node('marquee')],
  ['an unknown layout', node('container', { layout: 'sideways' })],
  ['an unknown variant', link('x', '/x', 'huge')],
  ['an unknown asset', node('image', { asset: 'x', alt: 'x' })],
  ['a missing property', node('text')],
])('%s anywhere in the tree draws the failure page instead', async (_, bad) => {
  answerTree(node('container', { layout: 'page' }, [node('text', { value: 'drawn' }), bad]));
  const page = await draw();
  expect(page).toContain('Something went wrong.');
  expect(page).not.toContain('drawn');
});

test('a provider member name is shown as the MCP sign-in page shows it', () => {
  expect(`Sign in with ${capitalise('MICROSOFT')}`).toBe('Sign in with Microsoft');
});

test('a refusal is an RpcError with the status, the reason and the detail', async () => {
  answer(400, { error: 'MALFORMED_OP', detail: 'x is missing' });
  const refused = await public_web_load_route_1({ slug: '/' }).catch((error: unknown) => error);
  expect(refused).toBeInstanceOf(RpcError);
  expect(refused).toMatchObject({ status: 400, reason: 'MALFORMED_OP', detail: 'x is missing' });
});
