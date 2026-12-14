import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { PublicOrder } from './models/order.model';

/**
 * Data access for public order lookup by reference (`GET /api/v1/orders/{reference}`).
 * Never navigates or looks up by internal numeric order ids.
 * Response deliberately omits customer and shipping PII.
 */
@Injectable({ providedIn: 'root' })
export class OrderService {
  private readonly http = inject(HttpClient);

  getByReference(reference: string): Observable<PublicOrder> {
    const trimmed = reference.trim();
    return this.http.get<PublicOrder>(`/api/v1/orders/${encodeURIComponent(trimmed)}`);
  }
}
