import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { PublicOrder } from './models/order.model';
import { OrderService } from './order.service';

describe('OrderService', () => {
  let service: OrderService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(OrderService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('loads a public order by reference without requiring PII fields', () => {
    let order: PublicOrder | undefined;
    service.getByReference('EC-ABC123').subscribe((value) => (order = value));

    const req = httpMock.expectOne('/api/v1/orders/EC-ABC123');
    expect(req.request.method).toBe('GET');
    req.flush({
      reference: 'EC-ABC123',
      status: 'confirmed',
      currency: 'INR',
      total_amount: '100.00',
      total_quantity: 1,
      created_at: '2026-01-01T00:00:00',
      items: [],
    });

    expect(order?.reference).toBe('EC-ABC123');
    expect(order && 'customer_email' in order).toBe(false);
  });
});
