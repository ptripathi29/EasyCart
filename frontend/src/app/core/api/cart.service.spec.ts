import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CartTokenStore } from '../cart/cart-token.store';
import { CartService } from './cart.service';
import { Cart, CartCreateResponse } from './models';

const emptyCart = (overrides: Partial<Cart> = {}): Cart => ({
  id: 1,
  items: [],
  currency: 'INR',
  total_amount: '0.00',
  total_quantity: 0,
  ...overrides,
});

const cartWithItem = (): Cart =>
  emptyCart({
    total_amount: '998.00',
    total_quantity: 2,
    items: [
      {
        product_id: 12,
        quantity: 2,
        unit_price: '499.00',
        line_total: '998.00',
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
  });

describe('CartService', () => {
  let service: CartService;
  let httpMock: HttpTestingController;
  let tokens: CartTokenStore;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(CartService);
    httpMock = TestBed.inject(HttpTestingController);
    tokens = TestBed.inject(CartTokenStore);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
  });

  it('creates a cart and stores the raw token (not a hash)', () => {
    const created: CartCreateResponse = {
      ...emptyCart({ id: 7 }),
      token: 'raw-guest-token',
    };

    let cart: Cart | undefined;
    service.createOrGetCart().subscribe((value) => (cart = value));

    const req = httpMock.expectOne('/api/v1/cart');
    expect(req.request.method).toBe('POST');
    req.flush(created, { status: 201, statusText: 'Created' });

    expect(tokens.getToken()).toBe('raw-guest-token');
    expect(cart).toEqual(emptyCart({ id: 7 }));
    expect(cart && 'token' in cart).toBe(false);
  });

  it('ensureCart creates when no token exists', () => {
    let result: { cart: Cart; sessionReset: boolean } | undefined;
    service.ensureCart().subscribe((value) => (result = value));

    const req = httpMock.expectOne('/api/v1/cart');
    expect(req.request.method).toBe('POST');
    req.flush({ ...emptyCart(), token: 'new-token' }, { status: 201, statusText: 'Created' });

    expect(tokens.getToken()).toBe('new-token');
    expect(result?.sessionReset).toBe(false);
    expect(result?.cart.total_quantity).toBe(0);
  });

  it('ensureCart loads existing cart when token is present', () => {
    tokens.saveToken('existing-token');
    let result: { cart: Cart; sessionReset: boolean } | undefined;
    service.ensureCart().subscribe((value) => (result = value));

    const req = httpMock.expectOne('/api/v1/cart');
    expect(req.request.method).toBe('GET');
    req.flush(cartWithItem());

    expect(result?.sessionReset).toBe(false);
    expect(result?.cart.total_quantity).toBe(2);
    expect(tokens.getToken()).toBe('existing-token');
  });

  it('ensureCart clears an invalid token, creates a new cart, and sets sessionReset', () => {
    tokens.saveToken('expired-token');
    let result: { cart: Cart; sessionReset: boolean } | undefined;
    service.ensureCart().subscribe((value) => (result = value));

    httpMock
      .expectOne('/api/v1/cart')
      .flush({ detail: 'Invalid cart token' }, { status: 401, statusText: 'Unauthorized' });

    const createReq = httpMock.expectOne('/api/v1/cart');
    expect(createReq.request.method).toBe('POST');
    createReq.flush(
      { ...emptyCart({ id: 9 }), token: 'replacement-token' },
      { status: 201, statusText: 'Created' },
    );

    expect(tokens.getToken()).toBe('replacement-token');
    expect(result?.sessionReset).toBe(true);
    expect(result?.cart.id).toBe(9);
  });

  it('adds an item after ensuring a cart', () => {
    tokens.saveToken('ok-token');
    let result: { cart: Cart; sessionReset: boolean } | undefined;
    service.addItem(12, 2).subscribe((value) => (result = value));

    httpMock.expectOne('/api/v1/cart').flush(emptyCart());
    const addReq = httpMock.expectOne('/api/v1/cart/items');
    expect(addReq.request.method).toBe('POST');
    expect(addReq.request.body).toEqual({ product_id: 12, quantity: 2 });
    addReq.flush(cartWithItem());

    expect(result?.cart.total_quantity).toBe(2);
    expect(result?.sessionReset).toBe(false);
  });

  it('propagates 409 stock conflicts from add without clearing the token', () => {
    tokens.saveToken('ok-token');
    let status: number | undefined;
    service.addItem(12, 99).subscribe({
      error: (err: { status?: number }) => (status = err.status),
    });

    httpMock.expectOne('/api/v1/cart').flush(emptyCart());
    httpMock.expectOne('/api/v1/cart/items').flush(
      { detail: 'Insufficient stock: 5 available' },
      { status: 409, statusText: 'Conflict' },
    );

    expect(status).toBe(409);
    expect(tokens.getToken()).toBe('ok-token');
  });

  it('retries add once after a 401 on the items call', () => {
    tokens.saveToken('stale-token');
    let result: { cart: Cart; sessionReset: boolean } | undefined;
    service.addItem(12, 1).subscribe((value) => (result = value));

    httpMock.expectOne('/api/v1/cart').flush(emptyCart());
    httpMock
      .expectOne('/api/v1/cart/items')
      .flush({ detail: 'Invalid cart token' }, { status: 401, statusText: 'Unauthorized' });

    const recreate = httpMock.expectOne('/api/v1/cart');
    expect(recreate.request.method).toBe('POST');
    recreate.flush(
      { ...emptyCart({ id: 3 }), token: 'fresh-token' },
      { status: 201, statusText: 'Created' },
    );

    const retryAdd = httpMock.expectOne('/api/v1/cart/items');
    expect(retryAdd.request.body).toEqual({ product_id: 12, quantity: 1 });
    retryAdd.flush(cartWithItem());

    expect(tokens.getToken()).toBe('fresh-token');
    expect(result?.sessionReset).toBe(true);
  });

  it('updates quantity via PATCH', () => {
    let cart: Cart | undefined;
    service.setItemQuantity(12, 3).subscribe((value) => (cart = value));

    const req = httpMock.expectOne('/api/v1/cart/items/12');
    expect(req.request.method).toBe('PATCH');
    expect(req.request.body).toEqual({ quantity: 3 });
    req.flush(cartWithItem());

    expect(cart?.total_quantity).toBe(2);
  });

  it('clears the stored token on 401 update and does not invent a silent retry', () => {
    tokens.saveToken('dead-token');
    let status: number | undefined;
    service.setItemQuantity(12, 2).subscribe({
      error: (err: { status?: number }) => (status = err.status),
    });

    httpMock
      .expectOne('/api/v1/cart/items/12')
      .flush({ detail: 'Invalid cart token' }, { status: 401, statusText: 'Unauthorized' });

    expect(status).toBe(401);
    expect(tokens.getToken()).toBeNull();
    httpMock.expectNone('/api/v1/cart');
  });

  it('removes an item via DELETE', () => {
    let cart: Cart | undefined;
    service.removeItem(12).subscribe((value) => (cart = value));

    const req = httpMock.expectOne('/api/v1/cart/items/12');
    expect(req.request.method).toBe('DELETE');
    req.flush(emptyCart());

    expect(cart?.items).toEqual([]);
  });

  it('clears the cart via DELETE /cart', () => {
    let cart: Cart | undefined;
    service.clearCart().subscribe((value) => (cart = value));

    const req = httpMock.expectOne('/api/v1/cart');
    expect(req.request.method).toBe('DELETE');
    req.flush(emptyCart());

    expect(cart?.total_quantity).toBe(0);
  });
});
