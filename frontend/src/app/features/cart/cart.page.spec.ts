import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Cart } from '../../core/api/models';
import { CartStateService } from '../../core/cart/cart-state.service';
import { CartTokenStore } from '../../core/cart/cart-token.store';
import { CartPage } from './cart.page';

const availableLine = {
  product_id: 7,
  quantity: 2,
  unit_price: '1299.00',
  line_total: '2598.00',
  product: {
    id: 7,
    name: 'Polarised Sunglasses',
    slug: 'polarised-sunglasses',
    image_url: 'https://example.com/broken.jpg' as string | null,
    stock_quantity: 5,
    is_available: true,
  },
};

const unavailableLine = {
  product_id: 12,
  quantity: 3,
  unit_price: '499.50',
  line_total: '1498.50',
  product: {
    id: 12,
    name: 'Pixel Phone',
    slug: 'pixel-phone',
    image_url: null as string | null,
    stock_quantity: 1,
    is_available: false,
  },
};

function cartBody(items: Cart['items'], extras: Partial<Cart> = {}): Cart {
  const total_quantity = items.reduce((sum, item) => sum + item.quantity, 0);
  return {
    id: 1,
    items,
    currency: 'INR',
    total_amount: items
      .reduce((sum, item) => sum + Number(item.line_total), 0)
      .toFixed(2),
    total_quantity,
    ...extras,
  };
}

describe('CartPage', () => {
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    localStorage.clear();
    await TestBed.configureTestingModule({
      imports: [CartPage],
      providers: [
        provideRouter([
          { path: 'cart', component: CartPage },
          { path: 'checkout', component: CartPage },
          { path: 'products', component: CartPage },
        ]),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    }).compileComponents();
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
  });

  function flushEmptyCart(): void {
    httpMock.expectOne((req) => req.method === 'POST' && req.url === '/api/v1/cart').flush({
      ...cartBody([]),
      token: 'guest-token',
    });
  }

  async function renderWithCart(cart: Cart) {
    TestBed.inject(CartTokenStore).saveToken('guest-token');
    const fixture = TestBed.createComponent(CartPage);
    fixture.detectChanges();
    httpMock.expectOne((req) => req.method === 'GET' && req.url === '/api/v1/cart').flush(cart);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture;
  }

  it('shows an empty cart state only after a successful empty load', async () => {
    const fixture = TestBed.createComponent(CartPage);
    fixture.detectChanges();
    flushEmptyCart();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Your cart is empty');
    expect(text).toContain('Continue shopping');
    expect(text).not.toContain('Proceed to checkout');
    expect(text).not.toContain('Could not load your cart');
  });

  it('does not show empty-cart copy after a failed initial load', async () => {
    TestBed.inject(CartTokenStore).saveToken('guest-token');
    const fixture = TestBed.createComponent(CartPage);
    fixture.detectChanges();

    httpMock
      .expectOne((req) => req.method === 'GET' && req.url === '/api/v1/cart')
      .flush({ detail: 'Server down' }, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Could not load your cart');
    expect(text).toContain('We couldn’t complete that update');
    expect(text).toContain('Retry');
    expect(text).not.toContain('Your cart is empty');
  });

  it('retries after a failed initial load', async () => {
    TestBed.inject(CartTokenStore).saveToken('guest-token');
    const fixture = TestBed.createComponent(CartPage);
    fixture.detectChanges();

    httpMock
      .expectOne((req) => req.method === 'GET' && req.url === '/api/v1/cart')
      .flush({ detail: 'Server down' }, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const retry = [...(fixture.nativeElement as HTMLElement).querySelectorAll('button')].find(
      (button) => (button.textContent ?? '').includes('Retry'),
    ) as HTMLButtonElement;
    retry.click();
    fixture.detectChanges();

    httpMock
      .expectOne((req) => req.method === 'GET' && req.url === '/api/v1/cart')
      .flush(cartBody([availableLine]));
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Polarised Sunglasses');
    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain(
      'Could not load your cart',
    );
  });

  it('renders cart lines and server totals', async () => {
    const fixture = await renderWithCart(cartBody([availableLine]));
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Polarised Sunglasses');
    expect(text).toContain('₹2598.00');
    expect(text).toContain('Items');
    expect(text).toContain('2');
    expect(text).toContain('Proceed to checkout');
  });

  it('decreases quantity and removes the line at quantity 1', async () => {
    const fixture = await renderWithCart(
      cartBody([{ ...availableLine, quantity: 1, line_total: '1299.00' }]),
    );
    const decrease = (fixture.nativeElement as HTMLElement).querySelector(
      'button[aria-label="Decrease quantity of Polarised Sunglasses"]',
    ) as HTMLButtonElement;
    decrease.click();
    fixture.detectChanges();

    const req = httpMock.expectOne('/api/v1/cart/items/7');
    expect(req.request.method).toBe('DELETE');
    req.flush(cartBody([]));
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Your cart is empty');
  });

  it('disables increase at the stock limit', async () => {
    const fixture = await renderWithCart(
      cartBody([
        {
          ...availableLine,
          quantity: 5,
          line_total: '6495.00',
          product: { ...availableLine.product, stock_quantity: 5 },
        },
      ]),
    );
    const increase = (fixture.nativeElement as HTMLElement).querySelector(
      'button[aria-label="Increase quantity of Polarised Sunglasses"]',
    ) as HTMLButtonElement;
    expect(increase.disabled).toBe(true);
  });

  it('disables checkout when any item is unavailable', async () => {
    const fixture = await renderWithCart(cartBody([availableLine, unavailableLine]));
    const el = fixture.nativeElement as HTMLElement;
    const text = el.textContent ?? '';
    expect(text).toContain('Remove them before you can proceed to checkout');
    expect(text).toContain('Unavailable — remove this item');
    expect(el.querySelector('a[href="/checkout"]')).toBeNull();
    const disabledCheckout = [...el.querySelectorAll('button')].find((button) =>
      (button.textContent ?? '').includes('Proceed to checkout'),
    );
    expect(disabledCheckout?.hasAttribute('disabled')).toBe(true);
    expect(el.textContent).toContain('Continue shopping');
  });

  it('allows checkout when all items are available', async () => {
    const fixture = await renderWithCart(cartBody([availableLine]));
    const checkout = (fixture.nativeElement as HTMLElement).querySelector(
      'a[routerlink="/checkout"], a[href="/checkout"]',
    );
    expect(checkout).toBeTruthy();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Proceed to checkout');
  });

  it('asks for confirmation before clearing the cart', async () => {
    const fixture = await renderWithCart(cartBody([availableLine]));
    const el = fixture.nativeElement as HTMLElement;

    const clearButton = [...el.querySelectorAll('button')].find((button) =>
      (button.textContent ?? '').trim().includes('Clear cart'),
    ) as HTMLButtonElement;
    clearButton.click();
    fixture.detectChanges();

    expect(el.textContent).toContain('Clear all items from your cart?');
    const confirm = [...el.querySelectorAll('button')].find((button) =>
      (button.textContent ?? '').includes('Yes, clear cart'),
    ) as HTMLButtonElement;
    confirm.click();
    fixture.detectChanges();

    const req = httpMock.expectOne(
      (request) => request.method === 'DELETE' && request.url === '/api/v1/cart',
    );
    req.flush(cartBody([]));
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(el.textContent).toContain('Your cart is empty');
  });

  it('shows neutral mutation error copy when an update fails', async () => {
    const fixture = await renderWithCart(cartBody([availableLine]));
    const increase = (fixture.nativeElement as HTMLElement).querySelector(
      'button[aria-label="Increase quantity of Polarised Sunglasses"]',
    ) as HTMLButtonElement;
    increase.click();
    fixture.detectChanges();

    httpMock
      .expectOne('/api/v1/cart/items/7')
      .flush({ detail: 'Insufficient stock: 2 available' }, { status: 409, statusText: 'Conflict' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Insufficient stock: 2 available');
    expect(text).toContain('We couldn’t complete that update');
    expect(text).not.toContain('Your cart was not changed');
    expect(text).toContain('Polarised Sunglasses');
  });

  it('shows session expiry guidance when the guest cart session is reset', async () => {
    TestBed.inject(CartTokenStore).saveToken('stale-token');
    const fixture = TestBed.createComponent(CartPage);
    fixture.detectChanges();

    httpMock
      .expectOne((req) => req.method === 'GET' && req.url === '/api/v1/cart')
      .flush({ detail: 'Invalid cart token' }, { status: 401, statusText: 'Unauthorized' });
    fixture.detectChanges();

    httpMock.expectOne((req) => req.method === 'POST' && req.url === '/api/v1/cart').flush({
      ...cartBody([]),
      token: 'fresh-token',
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('expired');
    expect(text).toContain('If items disappeared after a refresh');
    expect(text).toContain('Your cart is empty');
  });

  it('does not append refresh guidance when there is no session notice', async () => {
    const fixture = await renderWithCart(cartBody([availableLine]));
    TestBed.inject(CartStateService).clearNotice();
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent).not.toContain(
      'If items disappeared after a refresh',
    );
  });

  it('switches the line image to the fallback SVG on error', async () => {
    const fixture = await renderWithCart(
      cartBody([
        {
          ...availableLine,
          product: {
            ...availableLine.product,
            slug: 'unknown-product-slug',
            image_url: 'https://example.com/broken.jpg',
          },
        },
      ]),
    );

    const img = (fixture.nativeElement as HTMLElement).querySelector(
      '.cart-line__media img',
    ) as HTMLImageElement;
    expect(img.getAttribute('src')).toContain('example.com/broken.jpg');

    img.dispatchEvent(new Event('error'));
    fixture.detectChanges();

    expect(img.getAttribute('src') ?? '').toContain('data:image/svg+xml');
  });
});
