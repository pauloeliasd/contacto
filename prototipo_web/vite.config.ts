import { defineConfig } from 'vitest/config';

export default defineConfig({
  base: './',
  // Phaser pesa más que el límite de aviso por defecto.
  build: { chunkSizeWarningLimit: 2500 },
  test: { include: ['tests/**/*.test.ts'] },
});
