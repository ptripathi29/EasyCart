/** Mirrors the backend `HealthResponse` schema (GET /api/health). */
export interface HealthResponse {
  status: 'ok' | 'degraded';
  database: 'ok' | 'unavailable';
  version: string;
  environment: string;
}
