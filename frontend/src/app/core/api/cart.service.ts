import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, map, switchMap, throwError } from 'rxjs';
import { CartTokenStore } from '../cart/cart-token.store';
import {
  AddCartItemRequest,
  Cart,
  CartCreateResponse,
  UpdateCartItemRequest,
} from './models';

/** Result of ensuring a guest cart exists (may replace an expired token). */
export type EnsuredCart = {
  cart: Cart;
  /** True when a previous token was invalid/expired and a new cart was created. */
  sessionReset: boolean;
};

/**
 * Data access for `/api/v1/cart`. Relies on `cartTokenInterceptor` to send `X-Cart-Token`
 * when a raw token is stored. Never persists token hashes.
 */
@Injectable({ providedIn: 'root' })
export class CartService {
  private readonly http = inject(HttpClient);
  private readonly tokens = inject(CartTokenStore);

  /** Create a cart (no token) or return the existing one when the stored token is valid. */
  createOrGetCart(): Observable<Cart> {
    return this.http.post<Cart | CartCreateResponse>('/api/v1/cart', {}).pipe(
      map((response) => this.persistTokenIfPresent(response)),
    );
  }

  getCart(): Observable<Cart> {
    return this.http.get<Cart>('/api/v1/cart');
  }

  /**
   * Ensure a usable guest cart exists.
   * - No token → create and save token.
   * - Valid token → return current cart.
   * - Invalid/expired token → clear token, create a new cart, set `sessionReset`.
   */
  ensureCart(): Observable<EnsuredCart> {
    if (!this.tokens.getToken()) {
      return this.createOrGetCart().pipe(map((cart) => ({ cart, sessionReset: false })));
    }

    return this.getCart().pipe(
      map((cart) => ({ cart, sessionReset: false })),
      catchError((error: unknown) => {
        if (!this.isInvalidTokenError(error)) {
          return throwError(() => error);
        }
        this.tokens.clearToken();
        return this.createOrGetCart().pipe(
          map((cart) => ({ cart, sessionReset: true })),
        );
      }),
    );
  }

  addItem(productId: number, quantity = 1): Observable<EnsuredCart> {
    const body: AddCartItemRequest = { product_id: productId, quantity };
    return this.ensureCart().pipe(
      switchMap((ensured) =>
        this.http.post<Cart>('/api/v1/cart/items', body).pipe(
          map((cart) => ({ cart, sessionReset: ensured.sessionReset })),
          catchError((error: unknown) => {
            if (!this.isInvalidTokenError(error)) {
              return throwError(() => error);
            }
            // Token became invalid between ensure and add — start fresh and retry once.
            this.tokens.clearToken();
            return this.createOrGetCart().pipe(
              switchMap(() => this.http.post<Cart>('/api/v1/cart/items', body)),
              map((cart) => ({ cart, sessionReset: true })),
            );
          }),
        ),
      ),
    );
  }

  setItemQuantity(productId: number, quantity: number): Observable<Cart> {
    const body: UpdateCartItemRequest = { quantity };
    return this.http.patch<Cart>(`/api/v1/cart/items/${productId}`, body).pipe(
      catchError((error: unknown) => this.propagateInvalidToken(error)),
    );
  }

  removeItem(productId: number): Observable<Cart> {
    return this.http.delete<Cart>(`/api/v1/cart/items/${productId}`).pipe(
      catchError((error: unknown) => this.propagateInvalidToken(error)),
    );
  }

  clearCart(): Observable<Cart> {
    return this.http.delete<Cart>('/api/v1/cart').pipe(
      catchError((error: unknown) => this.propagateInvalidToken(error)),
    );
  }

  private persistTokenIfPresent(response: Cart | CartCreateResponse): Cart {
    if ('token' in response && typeof response.token === 'string' && response.token.trim()) {
      this.tokens.saveToken(response.token);
      const { token: _token, ...cart } = response;
      return cart;
    }
    return response;
  }

  /**
   * For update/remove/clear: do not invent a new cart and retry (that would drop lines).
   * Clear the bad token so the next ensureCart can start clean, then rethrow.
   */
  private propagateInvalidToken(error: unknown): Observable<never> {
    if (this.isInvalidTokenError(error)) {
      this.tokens.clearToken();
    }
    return throwError(() => error);
  }

  private isInvalidTokenError(error: unknown): boolean {
    if (!(error instanceof HttpErrorResponse)) {
      return false;
    }
    if (error.status === 401) {
      return true;
    }
    if (error.status === 404) {
      const detail = error.error?.detail;
      return typeof detail === 'string' && detail.toLowerCase().includes('invalid cart token');
    }
    return false;
  }
}
