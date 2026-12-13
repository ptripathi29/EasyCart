import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Cart } from '../api/models';
import { CartTokenStore } from './cart-token.store';
import { CartStateService } from './cart-state.service';

const sampleCart = (qty = 2): Cart => ({
  id: 1,
  currency: 'INR',
  total_amount: '998.00',
  total_quantity: qty,
  items: [
    {
      product_id: 12,
      quantity: qty,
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

describe('CartStateService', () => {
  let state: CartStateService;
  let httpMock: HttpTestingController;
  let tokens: CartTokenStore;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    state = TestBed.inject(CartStateService);
    httpMock = TestBed.inject(HttpTestingController);
    tokens = TestBed.inject(CartTokenStore);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
  });

  it('keeps totalQuantity at 0 when hydrate has no token', () => {
    state.hydrate();
    expect(state.totalQuantity()).toBe(0);
    expect(state.snapshot()).toBeNull();
    httpMock.expectNone('/api/v1/cart');
  });

  it('hydrates the badge from an existing cart token', () => {
    tokens.saveToken('badge-token');
    state.hydrate();

    httpMock.expectOne('/api/v1/cart').flush(sampleCart(3));
    expect(state.totalQuantity()).toBe(3);
  });

  it('updates the badge after add, update, remove and clear', () => {
    tokens.saveToken('ok');

    state.addItem(12, 2).subscribe();
    httpMock.expectOne('/api/v1/cart').flush({
      id: 1,
      items: [],
      currency: 'INR',
      total_amount: '0.00',
      total_quantity: 0,
    });
    httpMock.expectOne('/api/v1/cart/items').flush(sampleCart(2));
    expect(state.totalQuantity()).toBe(2);

    state.setItemQuantity(12, 1).subscribe();
    httpMock.expectOne('/api/v1/cart/items/12').flush(sampleCart(1));
    expect(state.totalQuantity()).toBe(1);

    state.removeItem(12).subscribe();
    httpMock.expectOne('/api/v1/cart/items/12').flush({
      id: 1,
      items: [],
      currency: 'INR',
      total_amount: '0.00',
      total_quantity: 0,
    });
    expect(state.totalQuantity()).toBe(0);

    state.clearCart().subscribe();
    httpMock.expectOne('/api/v1/cart').flush({
      id: 1,
      items: [],
      currency: 'INR',
      total_amount: '0.00',
      total_quantity: 0,
    });
    expect(state.totalQuantity()).toBe(0);
  });

  it('surfaces 409 stock conflicts on the error signal', () => {
    tokens.saveToken('ok');
    state.addItem(12, 99).subscribe({ error: () => undefined });

    httpMock.expectOne('/api/v1/cart').flush({
      id: 1,
      items: [],
      currency: 'INR',
      total_amount: '0.00',
      total_quantity: 0,
    });
    httpMock.expectOne('/api/v1/cart/items').flush(
      { detail: 'Insufficient stock: 5 available' },
      { status: 409, statusText: 'Conflict' },
    );

    expect(state.errorMessage()).toBe('Insufficient stock: 5 available');
    expect(state.totalQuantity()).toBe(0);
  });

  it('resetAfterCheckout clears token and badge without calling the API', () => {
    tokens.saveToken('done-token');
    state.addItem(12, 1).subscribe();
    httpMock.expectOne('/api/v1/cart').flush({
      id: 1,
      items: [],
      currency: 'INR',
      total_amount: '0.00',
      total_quantity: 0,
    });
    httpMock.expectOne('/api/v1/cart/items').flush(sampleCart(1));
    expect(state.totalQuantity()).toBe(1);

    state.resetAfterCheckout();
    expect(tokens.getToken()).toBeNull();
    expect(state.snapshot()).toBeNull();
    expect(state.totalQuantity()).toBe(0);
    httpMock.expectNone('/api/v1/cart');
  });

  it('clears badge and shows a session notice on 401 update', () => {
    tokens.saveToken('dead');
    state.addItem(12, 1).subscribe();
    httpMock.expectOne('/api/v1/cart').flush({
      id: 1,
      items: [],
      currency: 'INR',
      total_amount: '0.00',
      total_quantity: 0,
    });
    httpMock.expectOne('/api/v1/cart/items').flush(sampleCart(1));
    expect(state.totalQuantity()).toBe(1);

    state.setItemQuantity(12, 2).subscribe({ error: () => undefined });
    httpMock
      .expectOne('/api/v1/cart/items/12')
      .flush({ detail: 'Invalid cart token' }, { status: 401, statusText: 'Unauthorized' });

    expect(state.snapshot()).toBeNull();
    expect(state.totalQuantity()).toBe(0);
    expect(state.sessionNotice()).toContain('expired');
    expect(tokens.getToken()).toBeNull();
  });
});
