import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CheckoutService } from './checkout.service';
import { CheckoutRequest, OrderConfirmation } from './models/order.model';

const checkoutBody: CheckoutRequest = {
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

const sampleOrder: OrderConfirmation = {
  reference: 'EC-ABC123',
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
  total_amount: '499.00',
  total_quantity: 1,
  created_at: '2026-01-01T00:00:00',
  items: [
    {
      product_id: 12,
      product_name: 'Pixel Phone',
      unit_price: '499.00',
      quantity: 1,
      line_total: '499.00',
    },
  ],
};

describe('CheckoutService', () => {
  let service: CheckoutService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(CheckoutService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('posts checkout fields to /api/v1/checkout', () => {
    let order: OrderConfirmation | undefined;
    service.checkout(checkoutBody).subscribe((value) => (order = value));

    const req = httpMock.expectOne('/api/v1/checkout');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual(checkoutBody);
    req.flush(sampleOrder, { status: 201, statusText: 'Created' });

    expect(order?.reference).toBe('EC-ABC123');
    expect(order?.customer_email).toBe('asha@example.com');
  });
});
