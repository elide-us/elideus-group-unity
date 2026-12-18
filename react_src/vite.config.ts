import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

const pageGroups = ['system', 'service', 'admin', 'finance'].map((name) => ({
  name,
  test: new RegExp(`[\\\\/]src[\\\\/]pages[\\\\/]${name}[\\\\/]`),
}));

export default defineConfig(({ command }) => ({
  // URL prefix the server mounts the build under, the folder's own name.
  base: command === 'build' ? '/react_app/' : '/',
  plugins: [react()],
  build: {
    // Emptied on every build: keep nothing by hand in react_app/.
    outDir: '../react_app',
    emptyOutDir: true,
    assetsDir: 'assets',
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            // Highest priority, so libraries never land in the chunks below.
            { name: 'vendor', test: /[\\/]node_modules[\\/]/, priority: 1 },
            { name: 'theme', test: /[\\/]src[\\/]theme/ },
            ...pageGroups,
          ],
        },
      },
    },
  },
  test: {
    include: ['tests/**/*.test.{ts,tsx}'],
  },
}));
