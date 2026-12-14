import path from 'node:path';

export const FRONTEND_ROOT = path.resolve(__dirname, '..', '..');
export const REPO_ROOT = path.resolve(FRONTEND_ROOT, '..');
export const BACKEND_ROOT = path.resolve(REPO_ROOT, 'backend');
export const BACKEND_PYTHON = path.resolve(BACKEND_ROOT, '.venv', 'Scripts', 'python.exe');
