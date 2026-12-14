import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { BACKEND_PYTHON, BACKEND_ROOT } from './paths';

function pythonBin(): string {
  if (existsSync(BACKEND_PYTHON)) {
    return BACKEND_PYTHON;
  }
  // Fallback for environments without a Windows venv path.
  return process.platform === 'win32' ? 'py' : 'python3';
}

function runE2eDb(...args: string[]): void {
  const bin = pythonBin();
  const commandArgs =
    bin === 'py'
      ? ['-3', 'scripts/e2e_db.py', ...args]
      : ['scripts/e2e_db.py', ...args];
  execFileSync(bin, commandArgs, {
    cwd: BACKEND_ROOT,
    stdio: 'inherit',
    env: process.env,
  });
}

/** Migrate + seed easycart_test_db only (refuses easycart_db inside the Python script). */
export function seedE2eDatabase(): void {
  runE2eDb('migrate');
  runE2eDb('seed');
}

/** Mutate stock on easycart_test_db only — used for checkout stock-conflict scenarios. */
export function setProductStock(slug: string, quantity: number): void {
  runE2eDb('set-stock', slug, String(quantity));
}
