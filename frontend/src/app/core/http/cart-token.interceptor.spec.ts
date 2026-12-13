import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CartTokenStore } from '../cart/cart-token.store';
import { cartTokenInterceptor, shouldAttachCartToken } from './cart-token.interceptor';

describe('cartTokenInterceptor', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;
  let tokenStore: CartTokenStore;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([cartTokenInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
    tokenStore = TestBed.inject(CartTokenStore);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
  });

  it('attaches X-Cart-Token to cart and checkout requests when a token exists', () => {
    tokenStore.saveToken('guest-token');

    http.get('/api/v1/cart').subscribe();
    http.post('/api/v1/checkout', {}).subscribe();

    const cartReq = httpMock.expectOne('/api/v1/cart');
    const checkoutReq = httpMock.expectOne('/api/v1/checkout');
    expect(cartReq.request.headers.get('X-Cart-Token')).toBe('guest-token');
    expect(checkoutReq.request.headers.get('X-Cart-Token')).toBe('guest-token');
    cartReq.flush({});
    checkoutReq.flush({});
  });

  it('does not attach the header to unrelated requests', () => {
    tokenStore.saveToken('guest-token');

    http.get('/api/health').subscribe();
    http.get('/api/v1/products').subscribe();

    const health = httpMock.expectOne('/api/health');
    const products = httpMock.expectOne('/api/v1/products');
    expect(health.request.headers.has('X-Cart-Token')).toBe(false);
    expect(products.request.headers.has('X-Cart-Token')).toBe(false);
    health.flush({});
    products.flush({});
  });

  it('skips the header when no token is stored', () => {
    http.get('/api/v1/cart').subscribe();
    const req = httpMock.expectOne('/api/v1/cart');
    expect(req.request.headers.has('X-Cart-Token')).toBe(false);
    req.flush({});
  });
});

describe('shouldAttachCartToken', () => {
  it('matches cart and checkout paths only', () => {
    expect(shouldAttachCartToken('/api/v1/cart')).toBe(true);
    expect(shouldAttachCartToken('/api/v1/cart/items')).toBe(true);
    expect(shouldAttachCartToken('/api/v1/checkout')).toBe(true);
    expect(shouldAttachCartToken('/api/v1/products')).toBe(false);
    expect(shouldAttachCartToken('/api/health')).toBe(false);
  });
});
