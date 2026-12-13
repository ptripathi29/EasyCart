import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { HomePage } from './home.page';

describe('HomePage', () => {
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [HomePage],
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('renders the EasyCart hero and featured products from the API', async () => {
    const fixture = TestBed.createComponent(HomePage);
    fixture.detectChanges();

    httpMock.expectOne('/api/v1/categories').flush({
      items: [
        {
          id: 1,
          name: 'Books',
          slug: 'books',
          description: null,
          created_at: '2026-01-01T00:00:00',
        },
      ],
    });
    httpMock.expectOne('/api/v1/products?page=1&page_size=8').flush({
      items: [
        {
          id: 2,
          name: 'Mystery Novel',
          slug: 'mystery-novel',
          description: null,
          price: '399.00',
          stock_quantity: 4,
          image_url: null,
          created_at: '2026-01-02T00:00:00',
          category: { id: 1, name: 'Books', slug: 'books' },
        },
      ],
      page: 1,
      page_size: 8,
      total: 1,
    });
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.hero__brand')?.textContent).toContain('EasyCart');
    expect(el.querySelector('.ec-btn')?.textContent).toContain('Shop now');
    expect(el.textContent).toContain('Mystery Novel');
    expect(el.textContent).toContain('Books');
  });

  it('shows an error banner when the catalogue request fails', async () => {
    const fixture = TestBed.createComponent(HomePage);
    fixture.detectChanges();

    httpMock.expectOne('/api/v1/categories').flush({ items: [] });
    httpMock
      .expectOne('/api/v1/products?page=1&page_size=8')
      .flush({ detail: 'Database unavailable' }, { status: 503, statusText: 'Unavailable' });

    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Database unavailable');
  });
});
