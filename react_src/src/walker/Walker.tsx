// The tree walker: asks the server for the page at the current address and draws its answer.
//
// Contract:
//   askRoute(slug) -> View: the page's tree when the server gives one and every node of it can
//     be drawn, else the refusal that says why not. Never throws.
//   Drawn({ view }): one view.
//   Walker(): the view of the current address. A remembered sign-in is refreshed once before the
//     first ask; the route is asked again when the page becomes signed in or signed out. A
//     bearer replaced by a newer one is the same session and asks nothing.
//
// The server decides what a visitor may see. Nothing here reads a role or knows a route.

import { useEffect, useState, useSyncExternalStore } from 'react';

import { public_web_load_route_1 } from '../rpc/bindings';
import type { WebNode } from '../rpc/bindings';
import { refresh, remembered, signedIn, watchSession } from '../session';
import { PageLayout, PRIMITIVES } from './primitives';
import { RefusalPage, refusalOf } from './refusals';
import type { Refusal } from './refusals';

export type View = { root: WebNode } | { refusal: Refusal };

function drawable(node: WebNode): boolean {
  const primitive = PRIMITIVES.get(node.element);
  return (
    primitive !== undefined &&
    Object.entries(primitive.requires).every(([name, accepts]) =>
      node.properties.some((property) => property.name === name && accepts(property.value)),
    ) &&
    node.children.every(drawable)
  );
}

export async function askRoute(slug: string): Promise<View> {
  try {
    const { root } = await public_web_load_route_1({ slug });
    return drawable(root) ? { root } : { refusal: 'failure' };
  } catch (error) {
    return { refusal: refusalOf(error) };
  }
}

function Node({ node }: { node: WebNode }) {
  const primitive = PRIMITIVES.get(node.element);
  return primitive && (
    <primitive.Component given={Object.fromEntries(node.properties.map(({ name, value }) => [name, value]))}>
      {node.children.map((child, index) => (
        <Node key={index} node={child} />
      ))}
    </primitive.Component>
  );
}

export function Drawn({ view }: { view: View }) {
  return 'root' in view ? <Node node={view.root} /> : <RefusalPage refusal={view.refusal} />;
}

export function Walker() {
  const isSignedIn = useSyncExternalStore(watchSession, signedIn, () => false);
  const [settled, setSettled] = useState(false);
  const [view, setView] = useState<View | null>(null);

  useEffect(() => {
    // A visitor who never signed in makes no refresh call.
    const refreshed = remembered() ? refresh().catch(() => undefined) : Promise.resolve();
    void refreshed.then(() => setSettled(true));
  }, []);

  useEffect(() => {
    if (!settled) {
      return undefined;
    }
    let current = true;
    void askRoute(window.location.pathname).then((answered) => {
      if (current) {
        setView(answered);
      }
    });
    return () => {
      current = false;
    };
  }, [settled, isSignedIn]);

  // Until the first answer, the empty page.
  return view === null ? <PageLayout /> : <Drawn view={view} />;
}
