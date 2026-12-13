import { HttpErrorResponse } from '@angular/common/http';
import { Component, effect, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { catchError, map, of, startWith, switchMap } from 'rxjs';
import { ProductService } from '../../core/api/product.service';
import { Product } from '../../core/api/models';
import { CartStateService } from '../../core/cart/cart-state.service';
import { readApiErrorMessage } from '../../core/http/api-error';
import { PRODUCT_IMAGE_FALLBACK, productImageUrl } from '../../core/util/catalogue-imagery';
import { formatInr } from '../../core/util/money';
import { ProductCard } from '../../shared/product-card/product-card';

const RELATED_PAGE_SIZE = 8;

type DetailState =
  | { status: 'loading' }
  | { status: 'notfound'; message: string }
  | { status: 'error'; message: string }
  | { status: 'ok'; product: Product };

type RelatedState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'ok'; items: Product[] }
  | { status: 'error' };

@Component({
  selector: 'app-product-detail-page',
  imports: [RouterLink, ProductCard],
  templateUrl: './product-detail.page.html',
  styleUrl: './product-detail.page.scss',
})
export class ProductDetailPage {
  private readonly route = inject(ActivatedRoute);
  private readonly products = inject(ProductService);
  private readonly cartState = inject(CartStateService);

  protected readonly formatInr = formatInr;
  protected readonly quantity = signal(1);
  protected readonly adding = signal(false);
  protected readonly addError = signal<string | null>(null);
  protected readonly addSuccess = signal<string | null>(null);
  protected readonly imageFailed = signal(false);
  protected readonly related = signal<RelatedState>({ status: 'idle' });

  protected readonly detail = toSignal(
    this.route.paramMap.pipe(
      map((params) => params.get('slug')?.trim() ?? ''),
      switchMap((slug) => {
        this.resetAddFeedback();
        this.quantity.set(1);
        this.imageFailed.set(false);
        this.related.set({ status: 'idle' });
        if (!slug) {
          return of<DetailState>({
            status: 'notfound',
            message: 'Product not found',
          });
        }
        return this.products.getProductBySlug(slug).pipe(
          map((product): DetailState => ({ status: 'ok', product })),
          catchError((error: unknown) => {
            const message = readApiErrorMessage(error, 'Product not found');
            if (error instanceof HttpErrorResponse && error.status === 404) {
              return of<DetailState>({ status: 'notfound', message });
            }
            return of<DetailState>({ status: 'error', message });
          }),
          startWith<DetailState>({ status: 'loading' }),
        );
      }),
    ),
    { initialValue: { status: 'loading' } as DetailState },
  );

  constructor() {
    effect(() => {
      const state = this.detail();
      if (state.status !== 'ok') {
        return;
      }
      this.loadRelated(state.product);
    });
  }

  protected imageSrc(product: Product): string {
    if (this.imageFailed()) {
      return PRODUCT_IMAGE_FALLBACK;
    }
    return productImageUrl(product) ?? PRODUCT_IMAGE_FALLBACK;
  }

  protected onImageError(): void {
    this.imageFailed.set(true);
  }

  protected canAdd(product: Product): boolean {
    return product.stock_quantity > 0 && !this.adding();
  }

  protected maxQuantity(product: Product): number {
    return Math.max(1, Math.min(999, product.stock_quantity));
  }

  protected decreaseQuantity(): void {
    this.quantity.update((value) => Math.max(1, value - 1));
  }

  protected increaseQuantity(product: Product): void {
    const max = this.maxQuantity(product);
    this.quantity.update((value) => Math.min(max, value + 1));
  }

  protected onQuantityInput(event: Event, product: Product): void {
    const raw = (event.target as HTMLInputElement).value;
    const parsed = Number.parseInt(raw, 10);
    if (!Number.isFinite(parsed)) {
      this.quantity.set(1);
      return;
    }
    const max = this.maxQuantity(product);
    this.quantity.set(Math.min(max, Math.max(1, parsed)));
  }

  protected addToCart(product: Product): void {
    if (!this.canAdd(product) || this.adding()) {
      return;
    }

    const qty = Math.min(this.quantity(), this.maxQuantity(product));
    if (qty < 1 || product.stock_quantity < 1) {
      this.addError.set('This product is out of stock.');
      this.addSuccess.set(null);
      return;
    }

    this.adding.set(true);
    this.addError.set(null);
    this.addSuccess.set(null);

    this.cartState.addItem(product.id, qty).subscribe({
      next: (cart) => {
        this.adding.set(false);
        const line = cart.items.find((item) => item.product_id === product.id);
        const inCart = line?.quantity ?? qty;
        this.addSuccess.set(
          inCart === qty
            ? `Added ${qty} to your cart.`
            : `Cart updated — ${inCart} of this item now in your cart.`,
        );
      },
      error: (error: unknown) => {
        this.adding.set(false);
        this.addSuccess.set(null);
        this.addError.set(
          readApiErrorMessage(error, 'Could not add the item to your cart.'),
        );
      },
    });
  }

  private loadRelated(product: Product): void {
    this.related.set({ status: 'loading' });
    this.products
      .listProducts({
        category: product.category.slug,
        page: 1,
        page_size: RELATED_PAGE_SIZE,
      })
      .pipe(
        map((response) =>
          response.items.filter((item) => item.id !== product.id).slice(0, 4),
        ),
        catchError(() => of<Product[] | null>(null)),
      )
      .subscribe((items) => {
        if (items === null) {
          this.related.set({ status: 'error' });
          return;
        }
        this.related.set({ status: 'ok', items });
      });
  }

  private resetAddFeedback(): void {
    this.adding.set(false);
    this.addError.set(null);
    this.addSuccess.set(null);
  }
}
