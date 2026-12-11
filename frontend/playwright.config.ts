import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  reporter: 'list',
  use: {
    browserName: 'chromium',
    baseURL: 'http://localhost:4200',
    locale: 'fr-FR',
    viewport: { width: 1440, height: 900 },
    reducedMotion: 'no-preference',
  },
});
