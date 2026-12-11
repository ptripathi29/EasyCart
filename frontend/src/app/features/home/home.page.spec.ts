import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { HomePage } from './home.page';

describe('HomePage', () => {
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [HomePage],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
    httpMock = TestBed.inject(HttpTestingController);
  });

  function statusText(fixture: ReturnType<typeof TestBed.createComponent<HomePage>>): string {
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    return el.querySelector('[data-testid="backend-status"]')?.textContent?.trim() ?? '';
  }

  it('shows the checking state first', () => {
    const fixture = TestBed.createComponent(HomePage);
    expect(statusText(fixture)).toContain('Checking');
  });

  it('shows online when the backend reports ok', () => {
    const fixture = TestBed.createComponent(HomePage);
    fixture.detectChanges();
    httpMock
      .expectOne('/api/health')
      .flush({ status: 'ok', database: 'ok', version: '0.1.0', environment: 'test' });
    expect(statusText(fixture)).toContain('online');
  });

  it('shows offline when the request fails', () => {
    const fixture = TestBed.createComponent(HomePage);
    fixture.detectChanges();
    httpMock.expectOne('/api/health').flush('error', { status: 503, statusText: 'Unavailable' });
    expect(statusText(fixture)).toContain('offline');
  });
});
