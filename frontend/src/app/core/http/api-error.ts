import { HttpErrorResponse } from '@angular/common/http';

type FastApiValidationItem = {
  loc?: Array<string | number>;
  msg?: string;
  message?: string;
};

/**
 * Prefer the backend `detail` string (or FastAPI validation list) so UI can show
 * useful messages without inventing replacements for 401/409/422 responses.
 */
export function readApiErrorMessage(
  error: unknown,
  fallback = 'Something went wrong. Please try again.',
): string {
  if (!(error instanceof HttpErrorResponse)) {
    if (error instanceof Error && error.message.trim()) {
      return error.message;
    }
    return fallback;
  }

  const detail = error.error?.detail;

  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }

  if (Array.isArray(detail)) {
    const parts = detail
      .map((item: FastApiValidationItem) => {
        const message = item.msg ?? item.message;
        if (!message) {
          return null;
        }
        const field = Array.isArray(item.loc)
          ? item.loc.filter((part) => part !== 'body' && part !== 'query').join('.')
          : '';
        return field ? `${field}: ${message}` : message;
      })
      .filter((part): part is string => Boolean(part));

    if (parts.length > 0) {
      return parts.join('; ');
    }
  }

  // Prefer the caller's fallback over Angular's generic "Http failure response…" text.
  return fallback;
}
