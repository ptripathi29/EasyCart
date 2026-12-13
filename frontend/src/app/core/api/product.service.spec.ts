import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ProductService } from './product.service';

const sampleProduct = {
  id: 12,
  name: 'Pixel Phone',
  slug: 'pixel-phone',
  description: 'A phone',
  price: '499.00',
  stock_quantity: 5,
  image_url: null,
  created_at: '2026-01-01T00:00:00',
  category: { id: 1, name: 'Electronics', slug: 'electronics' },
};

describe('ProductService', () => {
  let service: ProductService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(ProductService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('lists products with category, q, page and page_size query params', () => {
    service
      .listProducts({ category: 'electronics', q: 'phone', page: 2, page_size: 12 })
      .subscribe();

    const req = httpMock.expectOne(
      (request) =>
        request.url === '/api/v1/products' &&
        request.params.get('category') === 'electronics' &&
        request.params.get('q') === 'phone' &&
        request.params.get('page') === '2' &&
        request.params.get('page_size') === '12',
    );
    expect(req.request.method).toBe('GET');
    req.flush({ items: [sampleProduct], page: 2, page_size: 12, total: 1 });
  });

  it('omits blank optional query params', () => {
    service.listProducts({ category: '  ', q: null, page: 1 }).subscribe();

    const req = httpMock.expectOne('/api/v1/products?page=1');
    expect(req.request.params.has('category')).toBe(false);
    expect(req.request.params.has('q')).toBe(false);
    req.flush({ items: [], page: 1, page_size: 12, total: 0 });
  });

  it('loads a product by slug', () => {
    let product: unknown;
    service.getProductBySlug('pixel-phone').subscribe((value) => (product = value));

    const req = httpMock.expectOne('/api/v1/products/pixel-phone');
    expect(req.request.method).toBe('GET');
    req.flush(sampleProduct);
    expect(product).toEqual(sampleProduct);
  });
});
