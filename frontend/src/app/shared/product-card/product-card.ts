import { Component, effect, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Product } from '../../core/api/models';
import { CartStateService } from '../../core/cart/cart-state.service';
import { readApiErrorMessage } from '../../core/http/api-error';
import { PRODUCT_IMAGE_FALLBACK, productImageUrl } from '../../core/util/catalogue-imagery';
import { formatInr } from '../../core/util/money';

@Component({
  selector: 'app-product-card',
  imports: [RouterLink],
  templateUrl: './product-card.html',
  styleUrl: './product-card.scss',
})
export class ProductCard {
  private readonly cartState = inject(CartStateService);

  readonly product = input.required<Product>();

  protected readonly formatInr = formatInr;
  protected readonly adding = signal(false);
  protected readonly feedback = signal<'idle' | 'added' | 'error'>('idle');
  protected readonly feedbackMessage = signal<string | null>(null);
  protected readonly imageFailed = signal(false);

  constructor() {
    effect(() => {
      this.product();
      this.imageFailed.set(false);
    });
  }

  protected imageUrl(product: Product): string | null {
    if (this.imageFailed()) {
      return PRODUCT_IMAGE_FALLBACK;
    }
    return productImageUrl(product) ?? PRODUCT_IMAGE_FALLBACK;
  }

  protected onImageError(): void {
    this.imageFailed.set(true);
  }

  protected canQuickAdd(product: Product): boolean {
    return product.stock_quantity > 0 && !this.adding();
  }

  protected quickAdd(event: Event, product: Product): void {
    event.preventDefault();
    event.stopPropagation();
    if (!this.canQuickAdd(product)) {
      return;
    }

    this.adding.set(true);
    this.feedback.set('idle');
    this.feedbackMessage.set(null);

    this.cartState.addItem(product.id, 1).subscribe({
      next: () => {
        this.adding.set(false);
        this.feedback.set('added');
        this.feedbackMessage.set('Added to cart');
        window.setTimeout(() => {
          if (this.feedback() === 'added') {
            this.feedback.set('idle');
            this.feedbackMessage.set(null);
          }
        }, 1800);
      },
      error: (err: unknown) => {
        this.adding.set(false);
        this.feedback.set('error');
        this.feedbackMessage.set(
          this.cartState.errorMessage() ??
            readApiErrorMessage(err, 'Could not add the item to your cart.'),
        );
      },
    });
  }
}
