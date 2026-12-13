import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CategoryService } from './category.service';

describe('CategoryService', () => {
  let service: CategoryService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    service = TestBed.inject(CategoryService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('requests GET /api/v1/categories and returns items', () => {
    let items: unknown;
    service.listCategories().subscribe((value) => (items = value));

    const req = httpMock.expectOne('/api/v1/categories');
    expect(req.request.method).toBe('GET');
    req.flush({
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

    expect(items).toEqual([
      {
        id: 1,
        name: 'Books',
        slug: 'books',
        description: null,
        created_at: '2026-01-01T00:00:00',
      },
    ]);
  });
});
