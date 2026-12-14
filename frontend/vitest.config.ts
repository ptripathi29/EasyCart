import { defineConfig } from 'vitest/config';

/** Keep workers low — this machine OOMs when Vitest forks many Node processes. */
export default defineConfig({
  test: {
    pool: 'forks',
    maxWorkers: 1,
    minWorkers: 1,
    fileParallelism: false,
  },
});
