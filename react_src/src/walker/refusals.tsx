import { Typography } from '@mui/material';

import { RpcError } from '../rpc/transport';
import { signedIn } from '../session';
import { PageLayout } from './primitives';
import { SignInLine } from './SignInLine';

// The pages drawn when the server gives no tree. Fixed here, since no data arrived to draw.
const REFUSALS = {
  not_found: 'Page not found.',
  sign_in: 'Sign in to see this page.',
  not_allowed: 'You are not allowed to see this page.',
  unavailable: 'The site is unavailable. Try again later.',
  failure: 'Something went wrong.',
};

export type Refusal = keyof typeof REFUSALS;

export function refusalOf(error: unknown): Refusal {
  switch (error instanceof RpcError ? error.status : null) {
    case 404:
      return 'not_found';
    case 401:
      return 'sign_in';
    case 403:
      return signedIn() ? 'not_allowed' : 'sign_in';
    case 503:
      return 'unavailable';
    default:
      return 'failure';
  }
}

export function RefusalPage({ refusal }: { refusal: Refusal }) {
  return (
    <PageLayout>
      <Typography>{REFUSALS[refusal]}</Typography>
      {refusal === 'sign_in' && <SignInLine />}
    </PageLayout>
  );
}
