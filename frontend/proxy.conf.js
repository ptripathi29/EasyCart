// Dev-server proxy: forwards /api/* to the FastAPI backend so the browser stays same-origin.
// The target comes from API_PROXY_TARGET (environment variable or frontend/.env); no secrets here.
try {
  process.loadEnvFile('.env');
} catch {
  // .env is optional; fall back to the default below.
}

const target = process.env.API_PROXY_TARGET || 'http://127.0.0.1:8000';

module.exports = {
  '/api': {
    target,
    secure: false,
    changeOrigin: true,
  },
};
