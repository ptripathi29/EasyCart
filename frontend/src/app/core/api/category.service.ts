import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { Category, CategoryListResponse } from './models';

/** Data access for GET /api/v1/categories. */
@Injectable({ providedIn: 'root' })
export class CategoryService {
  private readonly http = inject(HttpClient);

  listCategories(): Observable<Category[]> {
    return this.http
      .get<CategoryListResponse>('/api/v1/categories')
      .pipe(map((response) => response.items));
  }
}
