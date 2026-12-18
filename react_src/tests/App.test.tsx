import { renderToStaticMarkup } from 'react-dom/server';
import { expect, test } from 'vitest';

import { App } from '../src/App';

test('the app renders its heading', () => {
  expect(renderToStaticMarkup(<App />)).toContain('Under Construction');
});
