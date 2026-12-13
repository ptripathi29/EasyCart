import { HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, catchError, map, tap, throwError } from 'rxjs';
import { CartService, EnsuredCart } from '../api/cart.service';
import { Cart } from '../api/models';
import { readApiErrorMessage } from '../http/api-error';
import { CartTokenStore } from './cart-token.store';

/**
 * Shared cart snapshot for the header badge and feature pages.
 * All mutations go through CartService, then update these signals.
 */
@Injectable({ providedIn: 'root' })
export class CartStateService {
  private readonly api = inject(CartService);
  private readonly tokens = inject(CartTokenStore);

  private readonly cart = signal<Cart | null>(null);
  private readonly loading = signal(false);
  private readonly error = signal<string | null>(null);
  private readonly notice = signal<string | null>(null);

  readonly snapshot = this.cart.asReadonly();
  readonly isLoading = this.loading.asReadonly();
  readonly errorMessage = this.error.asReadonly();
  readonly sessionNotice = this.notice.asReadonly();
  readonly totalQuantity = computed(() => this.cart()?.total_quantity ?? 0);
  readonly isEmpty = computed(() => (this.cart()?.items.length ?? 0) === 0);

  /** Soft load on app start: only hits the API when a guest token already exists. */
  hydrate(): void {
    if (!this.tokens.getToken()) {
      this.cart.set(null);
      return;
    }
    this.loadCart().subscribe({ error: () => undefined });
  }

  loadCart(): Observable<Cart> {
    this.loading.set(true);
    this.error.set(null);
    return this.api.ensureCart().pipe(
      tap((result) => this.commit(result)),
      map((result) => result.cart),
      catchError((err: unknown) => this.fail(err, 'Could not load your cart.')),
    );
  }

  addItem(productId: number, quantity: number): Observable<Cart> {
    this.loading.set(true);
    this.error.set(null);
    return this.api.addItem(productId, quantity).pipe(
      tap((result) =>
        this.commit(
          result,
          result.sessionReset
            ? 'Your previous cart session expired. Items were added to a new cart.'
            : undefined,
        ),
      ),
      map((result) => result.cart),
      catchError((err: unknown) => this.fail(err, 'Could not add the item to your cart.')),
    );
  }

  setItemQuantity(productId: number, quantity: number): Observable<Cart> {
    this.loading.set(true);
    this.error.set(null);
    return this.api.setItemQuantity(productId, quantity).pipe(
      tap((cart) => this.commit({ cart, sessionReset: false })),
      catchError((err: unknown) => this.failMutation(err, 'Could not update quantity.')),
    );
  }

  removeItem(productId: number): Observable<Cart> {
    this.loading.set(true);
    this.error.set(null);
    return this.api.removeItem(productId).pipe(
      tap((cart) => this.commit({ cart, sessionReset: false })),
      catchError((err: unknown) => this.failMutation(err, 'Could not remove the item.')),
    );
  }

  clearCart(): Observable<Cart> {
    this.loading.set(true);
    this.error.set(null);
    return this.api.clearCart().pipe(
      tap((cart) => this.commit({ cart, sessionReset: false })),
      catchError((err: unknown) => this.failMutation(err, 'Could not clear the cart.')),
    );
  }

  /**
   * Drop guest cart session after a successful checkout.
   * Call only once the order response is confirmed — never before submit succeeds.
   */
  resetAfterCheckout(): void {
    this.tokens.clearToken();
    this.cart.set(null);
    this.loading.set(false);
    this.error.set(null);
    this.notice.set(null);
  }

  clearNotice(): void {
    this.notice.set(null);
  }

  clearError(): void {
    this.error.set(null);
  }

  private commit(result: EnsuredCart, forcedNotice?: string): void {
    this.cart.set(result.cart);
    this.loading.set(false);
    this.error.set(null);
    if (forcedNotice) {
      this.notice.set(forcedNotice);
    } else if (result.sessionReset) {
      this.notice.set(
        'Your previous cart session expired. A new empty cart was started.',
      );
    }
  }

  private failMutation(err: unknown, fallback: string): Observable<never> {
    if (err instanceof HttpErrorResponse && err.status === 401) {
      this.cart.set(null);
      this.loading.set(false);
      this.notice.set(
        'Your cart session expired. Add items again to start a new cart — previous lines could not be recovered.',
      );
      this.error.set(readApiErrorMessage(err, fallback));
      return throwError(() => err);
    }
    return this.fail(err, fallback);
  }

  private fail(err: unknown, fallback: string): Observable<never> {
    this.loading.set(false);
    this.error.set(readApiErrorMessage(err, fallback));
    return throwError(() => err);
  }
}
