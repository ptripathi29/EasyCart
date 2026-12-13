import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { App } from './app';
import { CartTokenStore } from './core/cart/cart-token.store';

describe('App', () => {
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    localStorage.clear();
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
  });

  it('should create the app', () => {
    const fixture = TestBed.createComponent(App);
    expect(fixture.componentInstance).toBeTruthy();
  });

  it('should render the brand name and primary navigation', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const compiled = fixture.nativeElement as HTMLElement;
    expect(compiled.querySelector('.brand')?.textContent).toContain('EasyCart');
    const links = Array.from(compiled.querySelectorAll('.primary-nav__link')).map((el) =>
      (el.textContent ?? '').replace(/\s+/g, ' ').trim(),
    );
    expect(links).toEqual(['Home', 'Products', 'Cart']);
    expect(compiled.querySelector('.cart-badge')).toBeNull();
  });

  it('shows a synchronized cart badge after hydrate', async () => {
    TestBed.inject(CartTokenStore).saveToken('header-token');
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();

    httpMock.expectOne('/api/v1/cart').flush({
      id: 1,
      items: [
        {
          product_id: 12,
          quantity: 4,
          unit_price: '10.00',
          line_total: '40.00',
          product: {
            id: 12,
            name: 'Widget',
            slug: 'widget',
            image_url: null,
            stock_quantity: 9,
            is_available: true,
          },
        },
      ],
      currency: 'INR',
      total_amount: '40.00',
      total_quantity: 4,
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const badge = fixture.nativeElement.querySelector('.cart-badge') as HTMLElement | null;
    expect(badge?.textContent?.trim()).toBe('4');
    const cartLink = fixture.nativeElement.querySelector(
      '.primary-nav__link--cart',
    ) as HTMLElement;
    expect(cartLink.getAttribute('aria-label')).toBe('Cart, 4 items');
  });
});
