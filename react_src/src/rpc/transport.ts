// The one way a generated binding reaches the server, written by hand.
//
// Contract:
//   call(urn, params) -> the answer's element, its elements, or undefined when the function
//     answers nothing. POST /rpc through the session (the bearer when one is held, and one
//     resend after a refresh when the server refuses that bearer). No validation here: the server answers only what the function declares.
//   RpcError: a refusal or a failure, with the HTTP status and the server's reason and detail.

import { rpc } from '../session';

export class RpcError extends Error {
  readonly status: number;
  readonly reason: string | null;
  readonly detail: string | null;

  constructor(urn: string, status: number, reason: string | null, detail: string | null) {
    super(`${urn} answered ${status}${reason === null ? '' : ` ${reason}`}`);
    this.name = 'RpcError';
    this.status = status;
    this.reason = reason;
    this.detail = detail;
  }
}

function text(body: unknown, name: string): string | null {
  if (typeof body === 'object' && body !== null && name in body) {
    const value: unknown = (body as Record<string, unknown>)[name];
    return typeof value === 'string' ? value : null;
  }
  return null;
}

export async function call(urn: string, params: object): Promise<unknown> {
  const response = await rpc(urn, params);
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new RpcError(urn, response.status, text(body, 'error'), text(body, 'detail'));
  }
  if (typeof body !== 'object' || body === null) {
    return undefined;
  }
  return 'elements' in body ? body.elements : 'element' in body ? body.element : undefined;
}
