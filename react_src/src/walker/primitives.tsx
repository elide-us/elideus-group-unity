// The primitive registry: every element a page's tree may name, and what draws it.
//
// Contract:
//   PRIMITIVES: element name -> the properties it requires, each with the test its value must
//     pass, and the component that draws it from those strings and its children.
//   A property an element does not declare is ignored. The walker checks a whole tree against
//     this registry before it draws any of it, so a component may trust what it is given.

import { createContext, useContext } from 'react';
import type { ComponentType, ReactNode } from 'react';

import { Box, CardMedia, Link, Typography } from '@mui/material';

import { ASSETS } from './assets';
import { SignInLine } from './SignInLine';

interface PrimitiveProps {
  given: Readonly<Record<string, string>>;
  children?: ReactNode;
}

interface Primitive {
  requires: Readonly<Record<string, (value: string) => boolean>>;
  Component: ComponentType<PrimitiveProps>;
}

export function PageLayout({ children }: { children?: ReactNode }) {
  return (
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
      {children}
    </Box>
  );
}

const LAYOUTS: ReadonlyMap<string, (children: ReactNode) => ReactNode> = new Map([
  ['page', (children: ReactNode) => <PageLayout>{children}</PageLayout>],
  ['links', (children: ReactNode) => <Box sx={{ width: '100%', maxWidth: 300, mt: 2 }}>{children}</Box>],
  ['footer', (children: ReactNode) => <Box sx={{ mt: 'auto', p: '20px', textAlign: 'center' }}>{children}</Box>],
  ['line', (children: ReactNode) => <Typography sx={{ '&:not(:first-of-type)': { mt: '4px' } }}>{children}</Typography>],
  ['line_spaced', (children: ReactNode) => <Typography sx={{ mt: '20px' }}>{children}</Typography>],
]);

const LINK_STYLES = new Map([
  [
    'button',
    {
      display: 'block',
      p: '10px',
      my: 1,
      borderRadius: '4px',
      color: 'text.primary',
      bgcolor: '#111',
      textAlign: 'center',
      transition: 'background 0.3s',
      '&:hover': { bgcolor: '#222' },
    },
  ],
  ['inline', undefined],
]);

// The layout of the nearest container: text directly under a page is a paragraph of its own.
const Layout = createContext('');

function Container({ given, children }: PrimitiveProps) {
  return <Layout value={given.layout}>{LAYOUTS.get(given.layout)?.(children)}</Layout>;
}

function Image({ given }: PrimitiveProps) {
  return (
    <CardMedia
      component="img"
      image={ASSETS.get(given.asset)}
      alt={given.alt}
      sx={{ maxWidth: { xs: '75%', sm: '40%' }, mb: 3 }}
    />
  );
}

function Text({ given }: PrimitiveProps) {
  return useContext(Layout) === 'page' ? <Typography>{given.value}</Typography> : given.value;
}

function Anchor({ given }: PrimitiveProps) {
  const away = /^https?:\/\//i.test(given.address) ? { target: '_blank', rel: 'noopener noreferrer' } : {};
  return (
    <Link href={given.address} {...away} underline="none" sx={LINK_STYLES.get(given.variant)}>
      {given.label}
    </Link>
  );
}

function Origin() {
  return typeof window === 'undefined' ? '' : window.location.origin;
}

const any = () => true;

export const PRIMITIVES: ReadonlyMap<string, Primitive> = new Map<string, Primitive>([
  ['container', { requires: { layout: (value) => LAYOUTS.has(value) }, Component: Container }],
  ['image', { requires: { asset: (value) => ASSETS.has(value), alt: any }, Component: Image }],
  ['text', { requires: { value: any }, Component: Text }],
  ['link', { requires: { label: any, address: any, variant: (value) => LINK_STYLES.has(value) }, Component: Anchor }],
  ['session', { requires: {}, Component: SignInLine }],
  ['origin', { requires: {}, Component: Origin }],
]);
