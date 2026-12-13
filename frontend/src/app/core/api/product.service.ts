import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Product, ProductListResponse } from './models';

export type ProductListQuery = {
  category?: string | null;
  q?: string | null;
  page?: number | null;
  page_size?: number | null;
};

/** Data access for GET /api/v1/products and GET /api/v1/products/{slug}. */
@Injectable({ providedIn: 'root' })
export class ProductService {
  private readonly http = inject(HttpClient);

  listProducts(query: ProductListQuery = {}): Observable<ProductListResponse> {
    let params = new HttpParams();

    const category = query.category?.trim();
    if (category) {
      params = params.set('category', category);
    }

    const q = query.q?.trim();
    if (q) {
      params = params.set('q', q);
    }

    if (query.page != null && query.page >= 1) {
      params = params.set('page', String(query.page));
    }

    if (query.page_size != null && query.page_size >= 1) {
      params = params.set('page_size', String(query.page_size));
    }

    return this.http.get<ProductListResponse>('/api/v1/products', { params });
  }

  getProductBySlug(slug: string): Observable<Product> {
    return this.http.get<Product>(`/api/v1/products/${encodeURIComponent(slug)}`);
  }
}
