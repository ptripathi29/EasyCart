import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { CheckoutRequest, OrderConfirmation } from './models/order.model';

/**
 * Data access for `POST /api/v1/checkout`.
 * Relies on `cartTokenInterceptor` to send `X-Cart-Token`.
 * Totals and prices are never accepted from the client.
 * The response may include PII; do not persist it in browser storage.
 */
@Injectable({ providedIn: 'root' })
export class CheckoutService {
  private readonly http = inject(HttpClient);

  checkout(body: CheckoutRequest): Observable<OrderConfirmation> {
    return this.http.post<OrderConfirmation>('/api/v1/checkout', body);
  }
}
