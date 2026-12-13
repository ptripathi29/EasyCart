import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { ProductListPage } from './product-list.page';

const laptop = {
  id: 1,
  name: 'Laptop Pro',
  slug: 'laptop-pro',
  description: null,
  price: '89999.00',
  stock_quantity: 2,
  image_url: null,
  created_at: '2026-01-01T00:00:00',
  category: { id: 2, name: 'Electronics', slug: 'electronics' },
};

describe('ProductListPage', () => {
  let httpMock: HttpTestingController;
  let router: Router;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ProductListPage],
      providers: [
        provideRouter([{ path: 'products', component: ProductListPage }]),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    }).compileComponents();
    httpMock = TestBed.inject(HttpTestingController);
    router = TestBed.inject(Router);
    await router.navigateByUrl('/products');
  });

  afterEach(() => httpMock.verify());

  function flushCategories(
    items: Array<{ id: number; name: string; slug: string; description: string | null; created_at: string }> = [],
  ): void {
    httpMock.expectOne('/api/v1/categories').flush({ items });
  }

  function flushProducts(body: {
    items: unknown[];
    page: number;
    page_size: number;
    total: number;
  }, url = '/api/v1/products?page=1&page_size=12'): void {
    httpMock.expectOne(url).flush(body);
  }

  it('loads categories and paginated products with range copy', async () => {
    const fixture = TestBed.createComponent(ProductListPage);
    fixture.detectChanges();

    flushCategories();
    flushProducts({
      items: [laptop],
      page: 1,
      page_size: 12,
      total: 1,
    });

    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Laptop Pro');
    expect(text).toContain('Showing');
    expect(text).toContain('1–1');
    expect(text).toContain('of');
    expect(text).toContain('1');
    expect(text).toContain('product');
  });

  it('writes search into the URL query string and reloads products', async () => {
    const fixture = TestBed.createComponent(ProductListPage);
    fixture.detectChanges();
    flushCategories();
    flushProducts({ items: [], page: 1, page_size: 12, total: 0 });
    fixture.detectChanges();

    fixture.componentInstance.searchDraft.set('phone');
    fixture.componentInstance.applySearch();
    await fixture.whenStable();

    flushProducts(
      { items: [], page: 1, page_size: 12, total: 0 },
      '/api/v1/products?q=phone&page=1&page_size=12',
    );

    expect(router.url).toContain('q=phone');
  });

  it('filters by category slug in the URL and shows the category name', async () => {
    const fixture = TestBed.createComponent(ProductListPage);
    fixture.detectChanges();
    flushCategories([
      {
        id: 2,
        name: 'Electronics',
        slug: 'electronics',
        description: null,
        created_at: '2026-01-01T00:00:00',
      },
    ]);
    flushProducts({ items: [laptop], page: 1, page_size: 12, total: 1 });
    fixture.detectChanges();
    await fixture.whenStable();

    fixture.componentInstance.selectCategory('electronics');
    await fixture.whenStable();

    flushProducts(
      { items: [laptop], page: 1, page_size: 12, total: 1 },
      '/api/v1/products?category=electronics&page=1&page_size=12',
    );
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(router.url).toContain('category=electronics');
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('category Electronics');
    expect(fixture.nativeElement.querySelector('.active-filters')?.textContent).toContain(
      'Electronics',
    );
  });

  it('paginates via query params', async () => {
    const fixture = TestBed.createComponent(ProductListPage);
    fixture.detectChanges();
    flushCategories();
    flushProducts({
      items: [laptop],
      page: 1,
      page_size: 12,
      total: 24,
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    fixture.componentInstance.goToPage(2);
    await fixture.whenStable();

    flushProducts(
      {
        items: [{ ...laptop, id: 2, name: 'Laptop Air', slug: 'laptop-air' }],
        page: 2,
        page_size: 12,
        total: 24,
      },
      '/api/v1/products?page=2&page_size=12',
    );
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(router.url).toContain('page=2');
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Laptop Air');
    expect(text).toContain('13–24');
  });

  it('shows an empty state and clears filters on reset', async () => {
    await router.navigateByUrl('/products?q=zzz&category=electronics');
    const fixture = TestBed.createComponent(ProductListPage);
    fixture.detectChanges();

    flushCategories([
      {
        id: 2,
        name: 'Electronics',
        slug: 'electronics',
        description: null,
        created_at: '2026-01-01T00:00:00',
      },
    ]);
    flushProducts(
      { items: [], page: 1, page_size: 12, total: 0 },
      '/api/v1/products?category=electronics&q=zzz&page=1&page_size=12',
    );
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('No products matched');
    expect(text).toContain('Electronics');

    fixture.componentInstance.resetFilters();
    await fixture.whenStable();

    flushProducts({ items: [laptop], page: 1, page_size: 12, total: 1 });
    expect(router.url).toBe('/products');
  });

  it('surfaces a warning when categories fail to load', async () => {
    const fixture = TestBed.createComponent(ProductListPage);
    fixture.detectChanges();

    httpMock.expectOne('/api/v1/categories').flush(
      { detail: 'boom' },
      { status: 500, statusText: 'Server Error' },
    );
    flushProducts({ items: [laptop], page: 1, page_size: 12, total: 1 });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('boom');
    expect(text).toContain('You can still search all products');
    expect(text).toContain('Laptop Pro');
  });
});
