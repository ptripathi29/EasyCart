import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { catchError, map, of, startWith, switchMap } from 'rxjs';
import { CategoryService } from '../../core/api/category.service';
import { ProductService } from '../../core/api/product.service';
import { Category, ProductListResponse } from '../../core/api/models';
import { readApiErrorMessage } from '../../core/http/api-error';
import { ProductCard } from '../../shared/product-card/product-card';

const PAGE_SIZE = 12;
const SKELETON_COUNT = 6;

type ListState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ok'; data: ProductListResponse };

type CategoriesState =
  | { status: 'loading'; items: Category[] }
  | { status: 'error'; items: Category[]; message: string }
  | { status: 'ok'; items: Category[] };

type ListQuery = {
  category: string | null;
  q: string | null;
  page: number;
};

@Component({
  selector: 'app-product-list-page',
  imports: [FormsModule, RouterLink, ProductCard],
  templateUrl: './product-list.page.html',
  styleUrl: './product-list.page.scss',
})
export class ProductListPage {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly categoryService = inject(CategoryService);
  private readonly productService = inject(ProductService);

  readonly searchDraft = signal('');
  protected readonly filtersOpen = signal(false);
  protected readonly skeletonSlots = Array.from({ length: SKELETON_COUNT }, (_, i) => i);

  private readonly query$ = this.route.queryParamMap.pipe(
    map(
      (params): ListQuery => ({
        category: params.get('category')?.trim() || null,
        q: params.get('q')?.trim() || null,
        page: Math.max(1, Number(params.get('page') || '1') || 1),
      }),
    ),
  );

  protected readonly queryValue = toSignal(this.query$, {
    initialValue: { category: null, q: null, page: 1 } satisfies ListQuery,
  });

  protected readonly categoriesState = toSignal(
    this.categoryService.listCategories().pipe(
      map((items): CategoriesState => ({ status: 'ok', items })),
      catchError((error) =>
        of<CategoriesState>({
          status: 'error',
          items: [],
          message: readApiErrorMessage(error, 'Could not load categories.'),
        }),
      ),
      startWith<CategoriesState>({ status: 'loading', items: [] }),
    ),
    { initialValue: { status: 'loading', items: [] } as CategoriesState },
  );

  protected readonly categories = computed(() => this.categoriesState().items);

  protected readonly activeCategoryName = computed(() => {
    const slug = this.queryValue().category;
    if (!slug) {
      return null;
    }
    return this.categories().find((category) => category.slug === slug)?.name ?? slug;
  });

  protected readonly listing = toSignal(
    this.query$.pipe(
      switchMap((query) =>
        this.productService
          .listProducts({
            category: query.category,
            q: query.q,
            page: query.page,
            page_size: PAGE_SIZE,
          })
          .pipe(
            map((data): ListState => ({ status: 'ok', data })),
            catchError((error) =>
              of<ListState>({
                status: 'error',
                message: readApiErrorMessage(error, 'Could not load products.'),
              }),
            ),
            startWith<ListState>({ status: 'loading' }),
          ),
      ),
    ),
    { initialValue: { status: 'loading' } as ListState },
  );

  protected readonly totalPages = computed(() => {
    const state = this.listing();
    if (state.status !== 'ok') {
      return 1;
    }
    return Math.max(1, Math.ceil(state.data.total / state.data.page_size));
  });

  /** Inclusive range for the current page, or null when there are no results. */
  protected readonly resultRange = computed(() => {
    const state = this.listing();
    if (state.status !== 'ok' || state.data.total === 0) {
      return null;
    }
    const { page, page_size, total } = state.data;
    const from = (page - 1) * page_size + 1;
    const to = Math.min(page * page_size, total);
    return { from, to, total };
  });

  /** Compact page list for numbered pagination controls. */
  protected readonly visiblePages = computed(() => {
    const total = this.totalPages();
    const state = this.listing();
    const current = state.status === 'ok' ? state.data.page : 1;
    if (total <= 7) {
      return Array.from({ length: total }, (_, index) => index + 1);
    }

    const pages = new Set<number>([1, total, current]);
    for (const offset of [-2, -1, 1, 2]) {
      const page = current + offset;
      if (page > 1 && page < total) {
        pages.add(page);
      }
    }
    return [...pages].sort((a, b) => a - b);
  });

  constructor() {
    this.query$.pipe(takeUntilDestroyed()).subscribe((query) => {
      this.searchDraft.set(query.q ?? '');
    });
  }

  applySearch(): void {
    this.updateQuery({ q: this.searchDraft().trim() || null, page: 1 });
  }

  clearSearch(): void {
    this.searchDraft.set('');
    this.updateQuery({ q: null, page: 1 });
  }

  resetFilters(): void {
    this.searchDraft.set('');
    this.updateQuery({ category: null, q: null, page: 1 });
  }

  selectCategory(slug: string | null): void {
    this.updateQuery({ category: slug, page: 1 });
  }

  goToPage(page: number): void {
    const clamped = Math.min(this.totalPages(), Math.max(1, page));
    this.updateQuery({ page: clamped });
  }

  toggleFilters(): void {
    this.filtersOpen.update((open) => !open);
  }

  private updateQuery(patch: {
    category?: string | null;
    q?: string | null;
    page?: number;
  }): void {
    const current = this.queryValue();
    const nextCategory = patch.category !== undefined ? patch.category : current.category;
    const nextQ = patch.q !== undefined ? patch.q : current.q;
    const nextPage = patch.page !== undefined ? patch.page : current.page;

    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        category: nextCategory || null,
        q: nextQ || null,
        page: nextPage > 1 ? nextPage : null,
      },
      queryParamsHandling: '',
    });
  }

  protected readonly pageSize = PAGE_SIZE;
}
