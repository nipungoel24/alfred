import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import { execSync } from 'child_process';

function frontendBuildId(): string {
  try {
    return execSync('git rev-parse --short=12 HEAD', { encoding: 'utf-8' }).trim();
  } catch {
    return 'unknown';
  }
}

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  define: {
    __ALFRED_BUILD__: JSON.stringify(frontendBuildId()),
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined;
          if (id.includes('/react-dom/') || id.includes('\\react-dom\\')) {
            return 'vendor-react-dom';
          }
          if (
            id.includes('/react/') ||
            id.includes('\\react\\') ||
            id.includes('/scheduler/') ||
            id.includes('\\scheduler\\')
          ) {
            return 'vendor-react';
          }
          if (id.includes('@tanstack')) {
            return 'vendor-tanstack';
          }
          if (id.includes('lucide-react') || id.includes('react-resizable-panels') || id.includes('linkify-it')) {
            return 'vendor-ui';
          }
          return undefined;
        },
      },
    },
  },
});
