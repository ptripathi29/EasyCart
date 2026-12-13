import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { Product } from '../../core/api/models';
import { CartStateService } from '../../core/cart/cart-state.service';
import { ProductCard } from './product-card';

const inStock: Product = {
  id: 7,
  name: 'Polarised Sunglasses',
  slug: 'polarised-sunglasses',
  description: null,
  price: '1299.00',
  stock_quantity: 5,
  image_url: null,
  created_at: '2026-01-01T00:00:00',
  category: { id: 5, name: 'Accessories', slug: 'accessories' },
};

describe('ProductCard', () => {
  let fixture: ComponentFixture<ProductCard>;
  let cartState: CartStateService;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ProductCard],
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        CartStateService,
      ],
    }).compileComponents();

    cartState = TestBed.inject(CartStateService);
    fixture = TestBed.createComponent(ProductCard);
    fixture.componentRef.setInput('product', inStock);
    fixture.detectChanges();
  });

  it('renders product merchandising details and a stock-aware quick add', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Polarised Sunglasses');
    expect(el.textContent).toContain('Accessories');
    expect(el.textContent).toContain('₹1299.00');
    expect(el.querySelector('img')?.getAttribute('src')).toContain('unsplash');
    expect(el.querySelector('button.product-card__add')?.textContent).toContain('Add to cart');
  });

  it('quick-adds via CartStateService without inventing catalogue fields', () => {
    const addSpy = vi.spyOn(cartState, 'addItem').mockReturnValue(
      of({
        id: 1,
        currency: 'INR',
        total_quantity: 1,
        total_amount: '1299.00',
        items: [],
      }),
    );

    const button = (fixture.nativeElement as HTMLElement).querySelector(
      'button.product-card__add',
    ) as HTMLButtonElement;
    button.click();
    fixture.detectChanges();

    expect(addSpy).toHaveBeenCalledWith(7, 1);
    expect(addSpy).toHaveBeenCalledOnce();
    expect(button.textContent).toContain('Added');
  });

  it('shows an error when quick-add fails', () => {
    vi.spyOn(cartState, 'addItem').mockReturnValue(
      throwError(() => new Error('Insufficient stock')),
    );
    const button = (fixture.nativeElement as HTMLElement).querySelector(
      'button.product-card__add',
    ) as HTMLButtonElement;
    button.click();
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Insufficient stock');
  });
});
