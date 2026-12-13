import { HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { CartTokenStore } from '../cart/cart-token.store';

const CART_TOKEN_HEADER = 'X-Cart-Token';

/** Attach the guest cart token only to cart and checkout API calls. */
export const cartTokenInterceptor: HttpInterceptorFn = (req, next) => {
  if (!shouldAttachCartToken(req.url)) {
    return next(req);
  }

  const token = inject(CartTokenStore).getToken();
  if (!token) {
    return next(req);
  }

  return next(
    req.clone({
      setHeaders: { [CART_TOKEN_HEADER]: token },
    }),
  );
};

export function shouldAttachCartToken(url: string): boolean {
  const path = extractPath(url);
  return path.startsWith('/api/v1/cart') || path.startsWith('/api/v1/checkout');
}

function extractPath(url: string): string {
  try {
    return new URL(url, 'http://localhost').pathname;
  } catch {
    return url;
  }
}
