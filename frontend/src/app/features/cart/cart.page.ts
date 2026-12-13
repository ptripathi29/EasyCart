import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { CartItemProduct } from '../../core/api/models';
import { CartStateService } from '../../core/cart/cart-state.service';
import { PRODUCT_IMAGE_FALLBACK, productImageUrl } from '../../core/util/catalogue-imagery';
import { formatInr } from '../../core/util/money';

const SKELETON_LINES = 3;

@Component({
  selector: 'app-cart-page',
  imports: [RouterLink],
  templateUrl: './cart.page.html',
  styleUrl: './cart.page.scss',
})
export class CartPage implements OnInit {
  private readonly cartState = inject(CartStateService);

  protected readonly formatInr = formatInr;
  protected readonly cart = this.cartState.snapshot;
  protected readonly loading = this.cartState.isLoading;
  protected readonly error = this.cartState.errorMessage;
  protected readonly notice = this.cartState.sessionNotice;
  protected readonly busyProductId = signal<number | null>(null);
  protected readonly clearing = signal(false);
  protected readonly clearConfirmOpen = signal(false);
  protected readonly imageFailedIds = signal<ReadonlySet<number>>(new Set());
  protected readonly skeletonSlots = Array.from({ length: SKELETON_LINES }, (_, i) => i);

  protected readonly hasUnavailable = computed(
    () => this.cart()?.items.some((item) => !item.product.is_available) ?? false,
  );

  protected readonly canCheckout = computed(() => {
    const cart = this.cart();
    return (
      !!cart &&
      cart.items.length > 0 &&
      !this.hasUnavailable() &&
      !this.loading() &&
      !this.clearing()
    );
  });

  protected readonly isInitialLoading = computed(
    () => this.loading() && !this.cart() && !this.error(),
  );

  /** True when the cart never loaded and an error is present. */
  protected readonly loadFailed = computed(
    () => !this.cart() && !!this.error() && !this.loading(),
  );

  /** True only after a successful load of an empty cart. */
  protected readonly isEmptyCart = computed(
    () => !!this.cart() && this.cart()!.items.length === 0,
  );

  protected readonly showUpdatingCheckoutHint = computed(
    () =>
      !!this.cart() &&
      this.cart()!.items.length > 0 &&
      this.loading() &&
      !this.hasUnavailable() &&
      !this.clearing(),
  );

  protected readonly showSessionExpiryHint = computed(() => {
    const note = this.notice();
    if (!note) {
      return false;
    }
    const lower = note.toLowerCase();
    return lower.includes('expired') || lower.includes('session');
  });

  ngOnInit(): void {
    this.retryLoad();
  }

  protected imageSrc(product: CartItemProduct): string {
    if (this.imageFailedIds().has(product.id)) {
      return PRODUCT_IMAGE_FALLBACK;
    }
    return productImageUrl(product) ?? PRODUCT_IMAGE_FALLBACK;
  }

  protected onImageError(productId: number): void {
    this.imageFailedIds.update((ids) => {
      const next = new Set(ids);
      next.add(productId);
      return next;
    });
  }

  protected retryLoad(): void {
    this.cartState.clearError();
    this.cartState.loadCart().subscribe({ error: () => undefined });
  }

  protected dismissNotice(): void {
    this.cartState.clearNotice();
  }

  protected dismissError(): void {
    this.cartState.clearError();
  }

  protected isLineBusy(productId: number): boolean {
    return (
      this.busyProductId() === productId ||
      this.loading() ||
      this.clearing()
    );
  }

  protected decrease(productId: number, quantity: number): void {
    if (this.isLineBusy(productId)) {
      return;
    }
    if (quantity <= 1) {
      this.remove(productId);
      return;
    }
    this.setQuantity(productId, quantity - 1);
  }

  protected increase(productId: number, quantity: number, stock: number): void {
    if (this.isLineBusy(productId) || quantity >= stock) {
      return;
    }
    this.setQuantity(productId, quantity + 1);
  }

  protected setQuantity(productId: number, quantity: number): void {
    if (this.isLineBusy(productId)) {
      return;
    }
    this.busyProductId.set(productId);
    this.cartState.setItemQuantity(productId, quantity).subscribe({
      next: () => this.busyProductId.set(null),
      error: () => this.busyProductId.set(null),
    });
  }

  protected remove(productId: number): void {
    if (this.isLineBusy(productId)) {
      return;
    }
    this.busyProductId.set(productId);
    this.cartState.removeItem(productId).subscribe({
      next: () => this.busyProductId.set(null),
      error: () => this.busyProductId.set(null),
    });
  }

  protected requestClear(): void {
    if (this.clearing() || this.loading()) {
      return;
    }
    this.clearConfirmOpen.set(true);
  }

  protected cancelClear(): void {
    this.clearConfirmOpen.set(false);
  }

  protected confirmClear(): void {
    if (this.clearing() || this.loading()) {
      return;
    }
    this.clearConfirmOpen.set(false);
    this.clearing.set(true);
    this.cartState.clearCart().subscribe({
      next: () => this.clearing.set(false),
      error: () => this.clearing.set(false),
    });
  }
}
