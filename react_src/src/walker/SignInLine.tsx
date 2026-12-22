import { Fragment, useState, useSyncExternalStore } from 'react';

import { Link, Typography } from '@mui/material';

import { rememberSignIn, signedIn, signInOptions, signOut, watchSession } from '../session';
import type { SignInOption } from '../session';

// Providers arrive as their member names (MICROSOFT); shown as the MCP sign-in page shows them.
export function capitalise(name: string): string {
  return name.charAt(0).toUpperCase() + name.slice(1).toLowerCase();
}

// One footer line: a sign-in control and its options when signed out, a sign-out control when in.
export function SignInLine() {
  const isSignedIn = useSyncExternalStore(watchSession, signedIn, () => false);
  const [options, setOptions] = useState<SignInOption[] | null>(null);
  const [unavailable, setUnavailable] = useState(false);

  if (isSignedIn) {
    return (
      <Typography sx={{ mt: '4px' }}>
        <Link component="button" underline="none" onClick={() => void signOut().catch(() => undefined)}>
          Sign out
        </Link>
      </Typography>
    );
  }
  if (unavailable) {
    return <Typography sx={{ mt: '4px' }}>Sign in unavailable</Typography>;
  }
  if (options === null) {
    return (
      <Typography sx={{ mt: '4px' }}>
        <Link
          component="button"
          underline="none"
          onClick={() =>
            void signInOptions().then(
              (answered) => (answered.length === 0 ? setUnavailable(true) : setOptions(answered)),
              () => setUnavailable(true),
            )
          }
        >
          Sign in
        </Link>
      </Typography>
    );
  }
  return (
    <Typography sx={{ mt: '4px' }}>
      {options.map((option, index) => (
        <Fragment key={option.provider}>
          {index > 0 && ' - '}
          <Link href={option.address} underline="none" onClick={rememberSignIn}>
            Sign in with {capitalise(option.provider)}
          </Link>
        </Fragment>
      ))}
    </Typography>
  );
}
