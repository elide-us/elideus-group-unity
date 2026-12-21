import { Fragment, useEffect, useState, useSyncExternalStore } from 'react';

import { Box, CardMedia, CssBaseline, Link, Typography } from '@mui/material';
import { ThemeProvider } from '@mui/material/styles';

import logo from './assets/elideus_group_green.png';
import { refresh, remembered, rememberSignIn, rpc, signedIn, signInOptions, signOut, watchSession } from './session';
import type { SignInOption } from './session';
import { ElideusTheme } from './theme';

const VERSION_URN = 'urn:public:public:version:1';
const REPOSITORY = 'https://github.com/elide-us/elideus-group';
const CONTACT = 'contact@elideusgroup.com';
const LINKS = [
  { label: 'Discord', href: 'https://discord.gg/xXUZFTuzSw' },
  { label: 'GitHub', href: 'https://github.com/elide-us' },
  { label: 'TikTok', href: 'https://www.tiktok.com/@elide.us' },
  { label: 'BlueSky', href: 'https://bsky.app/profile/elideusgroup.com' },
  { label: 'Suno', href: 'https://suno.com/@elideus' },
  { label: 'Patreon', href: 'https://patreon.com/Elideus' },
];

// The page's version call, written by hand until the bindings are generated.
export async function readVersion(): Promise<string> {
  const response = await rpc(VERSION_URN, {});
  if (!response.ok) {
    throw new Error(`${VERSION_URN} answered ${response.status}`);
  }
  const body: unknown = await response.json();
  if (typeof body !== 'object' || body === null || !('element' in body) || typeof body.element !== 'string') {
    throw new Error(`${VERSION_URN} answered no element`);
  }
  return body.element;
}

// Providers arrive as their member names (MICROSOFT); shown as the MCP sign-in page shows them.
export function capitalise(name: string): string {
  return name.charAt(0).toUpperCase() + name.slice(1).toLowerCase();
}

// One footer line: a sign-in control and its options when signed out, a sign-out control when in.
function SignInLine() {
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

export function App() {
  const [version, setVersion] = useState('…');

  useEffect(() => {
    // A visitor who never signed in makes no refresh call.
    if (remembered()) {
      void refresh().catch(() => undefined);
    }
  }, []);

  useEffect(() => {
    let current = true;
    readVersion().then(
      (element) => {
        if (current) {
          setVersion(`v${element}`);
        }
      },
      () => {
        if (current) {
          setVersion('unknown version');
        }
      },
    );
    return () => {
      current = false;
    };
  }, []);

  const origin = typeof window === 'undefined' ? '' : window.location.origin;

  return (
    <ThemeProvider theme={ElideusTheme}>
      <CssBaseline />
      <Box
        component="main"
        sx={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          minHeight: '100vh',
          p: '30px 34px 14px',
          bgcolor: 'background.paper',
        }}
      >
        <CardMedia
          component="img"
          image={logo}
          alt="Elideus Group"
          sx={{ maxWidth: { xs: '75%', sm: '40%' }, mb: 3 }}
        />
        <Typography>AI Engineering and Consulting Services</Typography>
        <Box sx={{ width: '100%', maxWidth: 300, mt: 2 }}>
          {LINKS.map((link) => (
            <Link
              key={link.label}
              href={link.href}
              target="_blank"
              rel="noopener noreferrer"
              underline="none"
              sx={{
                display: 'block',
                p: '10px',
                my: 1,
                borderRadius: '4px',
                color: 'text.primary',
                bgcolor: '#111',
                textAlign: 'center',
                transition: 'background 0.3s',
                '&:hover': { bgcolor: '#222' },
              }}
            >
              {link.label}
            </Link>
          ))}
        </Box>
        <Box sx={{ mt: 'auto', p: '20px', textAlign: 'center' }}>
          <Typography>
            {version} running on {origin}
          </Typography>
          <Typography sx={{ mt: '4px' }}>
            GitHub{' '}
            <Link href={REPOSITORY} target="_blank" rel="noopener noreferrer" underline="none">
              repo
            </Link>
            {' - '}
            <Link href={`${REPOSITORY}/actions`} target="_blank" rel="noopener noreferrer" underline="none">
              build
            </Link>
          </Typography>
          <Typography sx={{ mt: '20px' }}>
            Contact us at{' '}
            <Link href={`mailto:${CONTACT}`} underline="none">
              {CONTACT}
            </Link>
          </Typography>
          <SignInLine />
        </Box>
      </Box>
    </ThemeProvider>
  );
}
