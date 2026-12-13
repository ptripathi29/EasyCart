import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject, of, throwError } from 'rxjs';
import { Product } from '../../core/api/models';
import { CartStateService } from '../../core/cart/cart-state.service';
import { ProductDetailPage } from './product-detail.page';

const pixelPhone: Product = {
  id: 12,
  name: 'Pixel Phone',
  slug: 'pixel-phone',
  description: 'A phone',
  price: '499.50',
  stock_quantity: 5,
  image_url: null,
  created_at: '2026-01-01T00:00:00',
  category: { id: 1, name: 'Electronics', slug: 'electronics' },
};

const relatedEarbuds: Product = {
  id: 13,
  name: 'Wireless Bluetooth Earbuds',
  slug: 'wireless-bluetooth-earbuds',
  description: null,
  price: '1499.00',
  stock_quantity: 8,
  image_url: null,
  created_at: '2026-01-01T00:00:00',
  category: { id: 1, name: 'Electronics', slug: 'electronics' },
};

describe('ProductDetailPage', () => {
  let httpMock: HttpTestingController;
  let cartState: CartStateService;
  let paramMap$: BehaviorSubject<ReturnType<typeof convertToParamMap>>;

  beforeEach(async () => {
    paramMap$ = new BehaviorSubject(convertToParamMap({ slug: 'pixel-phone' }));
    await TestBed.configureTestingModule({
      imports: [ProductDetailPage],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        CartStateService,
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: paramMap$.asObservable(),
            snapshot: { paramMap: paramMap$.value },
          },
        },
      ],
    }).compileComponents();
    httpMock = TestBed.inject(HttpTestingController);
    cartState = TestBed.inject(CartStateService);
  });

  afterEach(() => httpMock.verify());

  function flushProduct(body: Product = pixelPhone): void {
    httpMock.expectOne('/api/v1/products/pixel-phone').flush(body);
  }

  function flushRelated(items: Product[] = [relatedEarbuds, pixelPhone]): void {
    const req = httpMock.expectOne(
      (request) =>
        request.url === '/api/v1/products' &&
        request.params.get('category') === 'electronics' &&
        request.params.get('page') === '1' &&
        request.params.get('page_size') === '8',
    );
    req.flush({ items, page: 1, page_size: 8, total: items.length });
  }

  async function loadOk(
    product: Product = pixelPhone,
    related: Product[] = [relatedEarbuds, pixelPhone],
  ) {
    const fixture = TestBed.createComponent(ProductDetailPage);
    fixture.detectChanges();
    flushProduct(product);
    fixture.detectChanges();
    await fixture.whenStable();
    flushRelated(related);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture;
  }

  it('renders product details, stock, and breadcrumb', async () => {
    const fixture = await loadOk();
    const el = fixture.nativeElement as HTMLElement;
    const text = el.textContent ?? '';
    expect(text).toContain('Pixel Phone');
    expect(text).toContain('₹499.50');
    expect(text).toContain('Electronics');
    expect(text).toContain('In stock');
    expect(text).toContain('Add to cart');
    expect(text).toContain('Home');
    expect(text).toContain('Products');
    expect(text).toContain('About this product');

    const img = el.querySelector('.detail__media img') as HTMLImageElement | null;
    expect(img?.getAttribute('src')).toBeTruthy();
    expect(img?.getAttribute('alt')).toBe('Pixel Phone');
  });

  it('uses catalogue imagery map for known product slugs', async () => {
    paramMap$.next(convertToParamMap({ slug: 'polarised-sunglasses' }));
    const fixture = TestBed.createComponent(ProductDetailPage);
    fixture.detectChanges();

    httpMock.expectOne('/api/v1/products/polarised-sunglasses').flush({
      ...pixelPhone,
      id: 7,
      name: 'Polarised Sunglasses',
      slug: 'polarised-sunglasses',
      image_url: null,
      category: { id: 5, name: 'Accessories', slug: 'accessories' },
    } satisfies Product);
    fixture.detectChanges();
    await fixture.whenStable();

    httpMock
      .expectOne(
        (request) =>
          request.url === '/api/v1/products' &&
          request.params.get('category') === 'accessories',
      )
      .flush({ items: [], page: 1, page_size: 8, total: 0 });
    fixture.detectChanges();

    const img = (fixture.nativeElement as HTMLElement).querySelector(
      '.detail__media img',
    ) as HTMLImageElement;
    expect(img.getAttribute('src')).toContain('unsplash');
  });

  it('falls back when the product image errors', async () => {
    const fixture = await loadOk(
      { ...pixelPhone, image_url: 'https://example.com/broken.jpg' },
      [],
    );

    const img = (fixture.nativeElement as HTMLElement).querySelector(
      '.detail__media img',
    ) as HTMLImageElement;
    img.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(img.getAttribute('src') ?? '').toContain('data:image/svg+xml');
  });

  it('disables add-to-cart when the product is out of stock', async () => {
    const fixture = await loadOk(
      { ...pixelPhone, stock_quantity: 0, description: null },
      [],
    );

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('out of stock');
    expect(text).not.toContain('Add to cart');
  });

  it('clamps quantity to available stock via the quantity controls', async () => {
    const fixture = await loadOk({ ...pixelPhone, stock_quantity: 2 }, []);
    const el = fixture.nativeElement as HTMLElement;
    const increase = el.querySelector(
      'button[aria-label="Increase quantity of Pixel Phone"]',
    ) as HTMLButtonElement;
    const input = el.querySelector('#detail-qty') as HTMLInputElement;

    increase.click();
    fixture.detectChanges();
    increase.click();
    fixture.detectChanges();
    increase.click();
    fixture.detectChanges();

    expect(input.value).toBe('2');
    expect(increase.disabled).toBe(true);
  });

  it('adds the selected quantity to the cart', async () => {
    const fixture = await loadOk();
    const addSpy = vi.spyOn(cartState, 'addItem').mockReturnValue(
      of({
        id: 1,
        currency: 'INR',
        total_quantity: 2,
        total_amount: '999.00',
        items: [
          {
            product_id: 12,
            quantity: 2,
            unit_price: '499.50',
            line_total: '999.00',
            product: {
              id: 12,
              name: 'Pixel Phone',
              slug: 'pixel-phone',
              image_url: null,
              stock_quantity: 5,
              is_available: true,
            },
          },
        ],
      }),
    );

    const el = fixture.nativeElement as HTMLElement;
    const increase = el.querySelector(
      'button[aria-label="Increase quantity of Pixel Phone"]',
    ) as HTMLButtonElement;
    increase.click();
    fixture.detectChanges();

    const addButton = [...el.querySelectorAll('button')].find((button) =>
      (button.textContent ?? '').includes('Add to cart'),
    ) as HTMLButtonElement;
    addButton.click();
    fixture.detectChanges();

    expect(addSpy).toHaveBeenCalledWith(12, 2);
    expect(el.textContent).toContain('Added 2 to your cart');
  });

  it('shows related products from the same category and excludes the current product', async () => {
    const fixture = await loadOk(pixelPhone, [relatedEarbuds, pixelPhone]);
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('More from Electronics');
    expect(text).toContain('Wireless Bluetooth Earbuds');

    const relatedNames = [
      ...(fixture.nativeElement as HTMLElement).querySelectorAll('.related app-product-card'),
    ].map((node) => node.textContent ?? '');
    expect(relatedNames.some((name) => name.includes('Wireless Bluetooth Earbuds'))).toBe(true);
    expect(relatedNames.every((name) => !name.includes('Pixel Phone'))).toBe(true);
  });

  it('keeps the product detail usable when related products fail', async () => {
    const fixture = TestBed.createComponent(ProductDetailPage);
    fixture.detectChanges();
    flushProduct();
    fixture.detectChanges();
    await fixture.whenStable();

    httpMock
      .expectOne(
        (request) =>
          request.url === '/api/v1/products' &&
          request.params.get('category') === 'electronics',
      )
      .flush({ detail: 'boom' }, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Pixel Phone');
    expect(text).toContain('Add to cart');
    expect(text).not.toContain('More from Electronics');
  });

  it('shows not-found for missing products', async () => {
    paramMap$.next(convertToParamMap({ slug: 'missing' }));
    const fixture = TestBed.createComponent(ProductDetailPage);
    fixture.detectChanges();

    httpMock
      .expectOne('/api/v1/products/missing')
      .flush({ detail: 'Product not found' }, { status: 404, statusText: 'Not Found' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Product not found');
  });

  it('shows an error when add-to-cart fails', async () => {
    const fixture = await loadOk(pixelPhone, []);
    vi.spyOn(cartState, 'addItem').mockReturnValue(
      throwError(() => new Error('Insufficient stock')),
    );

    const addButton = [
      ...(fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ].find((button) => (button.textContent ?? '').includes('Add to cart')) as HTMLButtonElement;
    addButton.click();
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Insufficient stock');
  });
});
