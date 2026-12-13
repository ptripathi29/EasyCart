import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import {
  formatOrderDate,
  OrderConfirmationPage,
  parseOrderCreatedAt,
} from './order-confirmation.page';

const publicOrderPayload = {
  reference: 'EC-ABC123',
  status: 'confirmed',
  currency: 'INR',
  total_amount: '499.00',
  total_quantity: 1,
  created_at: '2026-01-01T07:00:00',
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

describe('order confirmation timestamps', () => {
  it('treats timezone-naive API timestamps as UTC (UTC → local display)', () => {
    const naiveUtc = '2026-12-13T17:41:00';
    const parsed = parseOrderCreatedAt(naiveUtc);
    const explicitUtc = new Date('2026-12-13T17:41:00Z');

    expect(parsed.getTime()).toBe(explicitUtc.getTime());
    expect(formatOrderDate(naiveUtc)).toBe(
      new Intl.DateTimeFormat('en-IN', {
        dateStyle: 'medium',
        timeStyle: 'short',
      }).format(explicitUtc),
    );
  });

  it('respects timestamps that already include timezone information', () => {
    const withZ = parseOrderCreatedAt('2026-12-13T17:41:00Z');
    const withOffset = parseOrderCreatedAt('2026-12-13T23:11:00+05:30');

    expect(withZ.getTime()).toBe(withOffset.getTime());
    expect(formatOrderDate('2026-12-13T17:41:00Z')).toBe(formatOrderDate('2026-12-13T23:11:00+05:30'));
  });
});

describe('OrderConfirmationPage', () => {
  let httpMock: HttpTestingController;
  let paramMap$: BehaviorSubject<ReturnType<typeof convertToParamMap>>;

  beforeEach(async () => {
    paramMap$ = new BehaviorSubject(convertToParamMap({ reference: 'EC-ABC123' }));
    await TestBed.configureTestingModule({
      imports: [OrderConfirmationPage],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: paramMap$.asObservable(),
            get snapshot() {
              return { paramMap: paramMap$.value };
            },
          },
        },
      ],
    }).compileComponents();
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  function flushOrder(reference = 'EC-ABC123'): void {
    httpMock.expectOne(`/api/v1/orders/${reference}`).flush(publicOrderPayload);
  }

  it('shows a loading skeleton before the order loads', () => {
    const fixture = TestBed.createComponent(OrderConfirmationPage);
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.order-skeleton')).toBeTruthy();
    expect(root.textContent).toContain('Loading order');
    httpMock.expectOne('/api/v1/orders/EC-ABC123');
  });

  it('renders safe public order fields and does not show PII', async () => {
    const fixture = TestBed.createComponent(OrderConfirmationPage);
    fixture.detectChanges();
    flushOrder();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('EC-ABC123');
    expect(text).toContain('Pixel Phone');
    expect(text).toContain('₹499.00');
    expect(text).toContain('Order placed successfully');
    expect(text).toContain('Save this order reference');
    expect(text).toContain('No confirmation email is sent');
    expect(text).toContain('Placed on');
    expect(text).toContain(formatOrderDate('2026-01-01T07:00:00'));
    expect(text).toContain('Confirmed');
    expect(text).not.toMatch(/Confirmedconfirmed/i);
    expect((text.match(/\bConfirmed\b/g) ?? []).length).toBe(1);
    expect(text).toContain('not shown on this page');
    expect(text).not.toContain('confirmation email was sent');
    expect(text).not.toContain('Asha Rao');
    expect(text).not.toContain('asha@example.com');
    expect(text).not.toContain('12 MG Road');
    expect(text).not.toContain('Bengaluru');
    expect(text).toContain('Home');
    expect(text).toContain('Order Confirmation');
  });

  it('shows the friendly status label once without duplicating the raw API value', async () => {
    const fixture = TestBed.createComponent(OrderConfirmationPage);
    fixture.detectChanges();
    flushOrder();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect((text.match(/\bConfirmed\b/g) ?? []).length).toBe(1);
    expect(text).not.toContain('Confirmedconfirmed');
    expect(text).not.toMatch(/\bconfirmed\b/);
  });

  it('does not call the API for empty or whitespace-only references', () => {
    paramMap$.next(convertToParamMap({ reference: '   ' }));
    const fixture = TestBed.createComponent(OrderConfirmationPage);
    fixture.detectChanges();

    httpMock.expectNone('/api/v1/orders');
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('No order reference was provided');
    expect(text).toContain('Order not found');
  });

  it('shows not-found for unknown references', async () => {
    paramMap$.next(convertToParamMap({ reference: 'EC-MISSING' }));
    const fixture = TestBed.createComponent(OrderConfirmationPage);
    fixture.detectChanges();

    httpMock
      .expectOne('/api/v1/orders/EC-MISSING')
      .flush({ detail: 'Order not found' }, { status: 404, statusText: 'Not Found' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Order not found');
    expect(text).not.toContain('Order placed successfully');
    expect(text).not.toContain('Save this order reference');
  });

  it('shows an error state with recovery actions and retries after server failure', async () => {
    const fixture = TestBed.createComponent(OrderConfirmationPage);
    fixture.detectChanges();

    httpMock
      .expectOne('/api/v1/orders/EC-ABC123')
      .flush({ detail: 'Server error' }, { status: 500, statusText: 'Server Error' });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    let text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Could not load order');
    expect(text).toContain('Server error');
    expect(text).not.toContain('Order placed successfully');
    expect(text).toContain('Retry');
    expect(text).toContain('Continue shopping');
    expect(text).toContain('Back home');

    const retryBtn = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('button'),
    ).find((btn) => (btn.textContent ?? '').includes('Retry')) as HTMLButtonElement;
    expect(retryBtn).toBeTruthy();
    retryBtn.click();
    fixture.detectChanges();

    httpMock.expectOne('/api/v1/orders/EC-ABC123').flush(publicOrderPayload);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Order placed successfully');
    expect(text).toContain('EC-ABC123');
  });
});