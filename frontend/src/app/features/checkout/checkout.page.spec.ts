import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { CartTokenStore } from '../../core/cart/cart-token.store';
import { CartStateService } from '../../core/cart/cart-state.service';
import { CheckoutPage } from './checkout.page';

@Component({ selector: 'app-order-stub', template: '' })
class OrderStubPage {}

const cartPayload = {
  id: 1,
  currency: 'INR',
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
};

const unavailableCartPayload = {
  ...cartPayload,
  items: [
    {
      ...cartPayload.items[0],
      product: {
        ...cartPayload.items[0].product,
        is_available: false,
        stock_quantity: 0,
      },
    },
  ],
};

const validForm = {
  customer_name: 'Asha Rao',
  customer_email: 'asha@example.com',
  customer_phone: '+919876543210',
  shipping_address_line1: '12 MG Road',
  shipping_address_line2: 'Apt 4',
  shipping_city: 'Bengaluru',
  shipping_state: 'KA',
  shipping_postal_code: '560001',
  shipping_country: 'India',
};

const orderResponse = {
  reference: 'EC-REF999',
  status: 'confirmed',
  currency: 'INR',
  customer_name: 'Asha Rao',
  customer_email: 'asha@example.com',
  customer_phone: '+919876543210',
  shipping_address_line1: '12 MG Road',
  shipping_address_line2: 'Apt 4',
  shipping_city: 'Bengaluru',
  shipping_state: 'KA',
  shipping_postal_code: '560001',
  shipping_country: 'India',
  total_amount: '998.00',
  total_quantity: 2,
  created_at: '2026-01-01T00:00:00',
  items: [
    {
      product_id: 12,
      product_name: 'Pixel Phone',
      unit_price: '499.00',
      quantity: 2,
      line_total: '998.00',
    },
  ],
};

describe('CheckoutPage', () => {
  let httpMock: HttpTestingController;
  let tokens: CartTokenStore;
  let router: Router;

  beforeEach(async () => {
    localStorage.clear();
    await TestBed.configureTestingModule({
      imports: [CheckoutPage, OrderStubPage],
      providers: [
        provideRouter([{ path: 'orders/:reference', component: OrderStubPage }]),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    }).compileComponents();
    httpMock = TestBed.inject(HttpTestingController);
    tokens = TestBed.inject(CartTokenStore);
    router = TestBed.inject(Router);
  });

  afterEach(() => {
    httpMock.verify();
    localStorage.clear();
  });

  function loadWithCart(
    payload: typeof cartPayload = cartPayload,
  ): { page: CheckoutPage; fixture: ReturnType<typeof TestBed.createComponent<CheckoutPage>> } {
    tokens.saveToken('checkout-token');
    const fixture = TestBed.createComponent(CheckoutPage);
    fixture.detectChanges();
    httpMock.expectOne('/api/v1/cart').flush(payload);
    fixture.detectChanges();
    return { page: fixture.componentInstance, fixture };
  }

  it('validates required fields and email format', () => {
    const { page } = loadWithCart();
    page.form.patchValue({
      customer_name: '',
      customer_email: 'not-an-email',
      shipping_address_line1: '',
      shipping_city: '',
      shipping_postal_code: '',
      shipping_country: '',
    });
    page.submit();

    expect(page.form.invalid).toBe(true);
    expect(page.fieldError('customer_name')).toBe('This field is required.');
    expect(page.fieldError('customer_email')).toBe('Enter a valid email address.');
    expect(page.fieldError('shipping_city')).toBe('This field is required.');
    httpMock.expectNone('/api/v1/checkout');
  });

  it('labels mobile number and state as optional and keeps them optional in the form', () => {
    const { page, fixture } = loadWithCart();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';

    expect(text).toContain('Mobile Number');
    expect(text).toContain('State');
    expect(text).toMatch(/Mobile Number\s*\(Optional\)/);
    expect(text).toMatch(/State\s*\(Optional\)/);

    expect(page.form.controls.customer_phone.hasError('required')).toBe(false);
    expect(page.form.controls.shipping_state.hasError('required')).toBe(false);

    page.form.controls.customer_phone.setValue('');
    page.form.controls.shipping_state.setValue('');
    page.form.controls.customer_phone.updateValueAndValidity();
    page.form.controls.shipping_state.updateValueAndValidity();

    expect(page.form.controls.customer_phone.valid).toBe(true);
    expect(page.form.controls.shipping_state.valid).toBe(true);
    expect(page.fieldError('customer_phone')).toBeNull();
    expect(page.fieldError('shipping_state')).toBeNull();
  });

  it('allows checkout when mobile number and state are blank', async () => {
    const navigateSpy = vi.spyOn(router, 'navigate');
    const { page } = loadWithCart();
    page.form.setValue({
      ...validForm,
      customer_phone: '',
      shipping_state: '',
    });

    expect(page.form.valid).toBe(true);
    page.submit();

    const req = httpMock.expectOne('/api/v1/checkout');
    expect(req.request.body).toEqual({
      ...validForm,
      customer_phone: null,
      shipping_state: null,
    });
    req.flush(orderResponse, { status: 201, statusText: 'Created' });
    await Promise.resolve();

    expect(navigateSpy).toHaveBeenCalledWith(['/orders', 'EC-REF999']);
  });

  it('places an order, clears the token only after success, and navigates by reference', async () => {
    const navigateSpy = vi.spyOn(router, 'navigate');
    const { page } = loadWithCart();
    page.form.setValue(validForm);
    page.submit();

    expect(tokens.getToken()).toBe('checkout-token');
    const req = httpMock.expectOne('/api/v1/checkout');
    expect(req.request.body).toEqual(validForm);
    req.flush(orderResponse, { status: 201, statusText: 'Created' });
    await Promise.resolve();

    expect(tokens.getToken()).toBeNull();
    expect(TestBed.inject(CartStateService).snapshot()).toBeNull();
    expect(TestBed.inject(CartStateService).totalQuantity()).toBe(0);
    expect(navigateSpy).toHaveBeenCalledWith(['/orders', 'EC-REF999']);
  });

  it('allows order placement when all cart items are available', () => {
    const { page, fixture } = loadWithCart();
    page.form.setValue(validForm);
    fixture.detectChanges();

    expect(page.hasUnavailable()).toBe(false);
    expect(page.canSubmit()).toBe(true);

    const submitBtn = (fixture.nativeElement as HTMLElement).querySelector(
      'button[type="submit"]',
    ) as HTMLButtonElement | null;
    expect(submitBtn?.disabled).toBe(false);

    page.submit();
    const req = httpMock.expectOne('/api/v1/checkout');
    req.flush(orderResponse, { status: 201, statusText: 'Created' });
  });

  it('blocks order placement when any cart item is unavailable', () => {
    const { page, fixture } = loadWithCart(unavailableCartPayload);
    page.form.setValue(validForm);
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('no longer available');
    expect(text).toContain('Review cart');
    expect(text).toContain('Unavailable');
    expect(page.hasUnavailable()).toBe(true);
    expect(page.canSubmit()).toBe(false);

    const submitBtn = (fixture.nativeElement as HTMLElement).querySelector(
      'button[type="submit"]',
    ) as HTMLButtonElement | null;
    expect(submitBtn?.disabled).toBe(true);

    page.submit();
    httpMock.expectNone('/api/v1/checkout');
    expect(page.submitError()).toContain('no longer available');
    expect(tokens.getToken()).toBe('checkout-token');
  });

  it('does not clear the cart token on 401', () => {
    const { page } = loadWithCart();
    page.form.setValue(validForm);
    page.submit();

    httpMock
      .expectOne('/api/v1/checkout')
      .flush({ detail: 'Invalid cart token' }, { status: 401, statusText: 'Unauthorized' });

    expect(tokens.getToken()).toBe('checkout-token');
    expect(TestBed.inject(CartStateService).snapshot()).not.toBeNull();
    expect(page.submitError()).toContain('Invalid cart token');
    expect(page.submitError()).toContain('cart session may have expired');
    expect(page.showReviewCartHint()).toBe(true);
  });

  it('surfaces 409 stock conflicts without clearing the token', () => {
    const { page } = loadWithCart();
    page.form.setValue(validForm);
    page.submit();

    httpMock.expectOne('/api/v1/checkout').flush(
      { detail: 'Insufficient stock: 1 available' },
      { status: 409, statusText: 'Conflict' },
    );

    expect(tokens.getToken()).toBe('checkout-token');
    expect(TestBed.inject(CartStateService).snapshot()).not.toBeNull();
    expect(page.submitError()).toContain('Insufficient stock: 1 available');
    expect(page.submitError()).toContain('Review your cart');
    expect(page.showReviewCartHint()).toBe(true);
  });

  it('surfaces 422 validation detail without clearing the token', () => {
    const { page } = loadWithCart();
    page.form.setValue(validForm);
    page.submit();

    httpMock.expectOne('/api/v1/checkout').flush(
      {
        detail: [{ loc: ['body', 'customer_email'], msg: 'Invalid email address' }],
      },
      { status: 422, statusText: 'Unprocessable Entity' },
    );

    expect(tokens.getToken()).toBe('checkout-token');
    expect(page.submitError()).toContain('Please fix the highlighted details');
    expect(page.submitError()).toContain('customer_email: Invalid email address');
  });

  it('prevents duplicate submissions while a request is in flight', () => {
    const { page } = loadWithCart();
    page.form.setValue(validForm);
    page.submit();
    page.submit();

    const requests = httpMock.match('/api/v1/checkout');
    expect(requests.length).toBe(1);
    requests[0].flush(orderResponse, { status: 201, statusText: 'Created' });
  });

  it('guides the user back when the cart token is missing', () => {
    const fixture = TestBed.createComponent(CheckoutPage);
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('cart session is missing');
    httpMock.expectNone('/api/v1/cart');
  });

  it('blocks checkout when the cart is empty', () => {
    tokens.saveToken('empty-token');
    const fixture = TestBed.createComponent(CheckoutPage);
    fixture.detectChanges();
    httpMock.expectOne('/api/v1/cart').flush({
      id: 1,
      items: [],
      currency: 'INR',
      total_amount: '0.00',
      total_quantity: 0,
    });
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Nothing to check out');
    expect(text).not.toContain('Could not load your cart');
  });

  it('does not present a failed cart load as an empty cart', () => {
    tokens.saveToken('fail-token');
    const fixture = TestBed.createComponent(CheckoutPage);
    fixture.detectChanges();
    httpMock
      .expectOne('/api/v1/cart')
      .flush({ detail: 'Server unavailable' }, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Could not load your cart');
    expect(text).toContain('Retry');
    expect(text).toContain('Back to cart');
    expect(text).not.toContain('Nothing to check out');
    expect(fixture.componentInstance.loadFailed()).toBe(true);
    expect(fixture.componentInstance.isEmptyCart()).toBe(false);
  });

  it('retries after a failed cart load', () => {
    tokens.saveToken('retry-token');
    const fixture = TestBed.createComponent(CheckoutPage);
    fixture.detectChanges();
    httpMock
      .expectOne('/api/v1/cart')
      .flush({ detail: 'Temporary failure' }, { status: 503, statusText: 'Unavailable' });
    fixture.detectChanges();

    expect(fixture.componentInstance.loadFailed()).toBe(true);

    const retryBtn = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((btn) => (btn.textContent ?? '').includes('Retry')) as HTMLButtonElement | undefined;
    expect(retryBtn).toBeTruthy();
    retryBtn!.click();
    fixture.detectChanges();

    httpMock.expectOne('/api/v1/cart').flush(cartPayload);
    fixture.detectChanges();

    expect(fixture.componentInstance.loadFailed()).toBe(false);
    expect(fixture.componentInstance.cart()?.items.length).toBe(1);
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Order summary');
    expect(text).toContain('Simulated checkout');
  });

  it('shows breadcrumb and simulated checkout note when ready', () => {
    const { fixture } = loadWithCart();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Home');
    expect(text).toContain('Cart');
    expect(text).toContain('Checkout');
    expect(text).toContain('Simulated checkout');
    expect(text).toContain('No card details are collected');
  });
});
