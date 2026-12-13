import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import {
  FormBuilder,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { CheckoutService } from '../../core/api/checkout.service';
import { CheckoutRequest } from '../../core/api/models/order.model';
import { CartStateService } from '../../core/cart/cart-state.service';
import { CartTokenStore } from '../../core/cart/cart-token.store';
import { readApiErrorMessage } from '../../core/http/api-error';
import { formatInr } from '../../core/util/money';

const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const SKELETON_FIELDS = 6;

@Component({
  selector: 'app-checkout-page',
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './checkout.page.html',
  styleUrl: './checkout.page.scss',
})
export class CheckoutPage implements OnInit {
  private readonly fb = inject(FormBuilder);
  private readonly checkoutApi = inject(CheckoutService);
  private readonly cartState = inject(CartStateService);
  private readonly tokens = inject(CartTokenStore);
  private readonly router = inject(Router);

  readonly formatInr = formatInr;
  readonly cart = this.cartState.snapshot;
  readonly loadingCart = this.cartState.isLoading;
  readonly cartError = this.cartState.errorMessage;
  readonly submitting = signal(false);
  readonly submitError = signal<string | null>(null);
  readonly showReviewCartHint = signal(false);
  readonly submitted = signal(false);
  readonly tokenMissing = signal(false);
  readonly skeletonSlots = Array.from({ length: SKELETON_FIELDS }, (_, i) => i);

  /** Field names match backend `CheckoutRequest` exactly. */
  readonly form = this.fb.nonNullable.group({
    customer_name: ['', [Validators.required, Validators.maxLength(120)]],
    customer_email: [
      '',
      [Validators.required, Validators.maxLength(254), Validators.pattern(EMAIL_PATTERN)],
    ],
    customer_phone: ['', [Validators.maxLength(30)]],
    shipping_address_line1: ['', [Validators.required, Validators.maxLength(200)]],
    shipping_address_line2: ['', [Validators.maxLength(200)]],
    shipping_city: ['', [Validators.required, Validators.maxLength(100)]],
    shipping_state: ['', [Validators.maxLength(100)]],
    shipping_postal_code: ['', [Validators.required, Validators.maxLength(20)]],
    shipping_country: ['India', [Validators.required, Validators.maxLength(100)]],
  });

  readonly hasUnavailable = computed(
    () => this.cart()?.items.some((item) => !item.product.is_available) ?? false,
  );

  readonly isInitialLoading = computed(
    () =>
      !this.tokenMissing() &&
      this.loadingCart() &&
      !this.cart() &&
      !this.cartError(),
  );

  /** True when the cart never loaded and an error is present. */
  readonly loadFailed = computed(
    () =>
      !this.tokenMissing() &&
      !this.cart() &&
      !!this.cartError() &&
      !this.loadingCart(),
  );

  /** True only after a successful load of an empty cart. */
  readonly isEmptyCart = computed(
    () => !!this.cart() && this.cart()!.items.length === 0,
  );

  ngOnInit(): void {
    if (!this.tokens.getToken()) {
      this.tokenMissing.set(true);
      return;
    }
    this.retryLoad();
  }

  retryLoad(): void {
    this.cartState.clearError();
    this.cartState.loadCart().subscribe({ error: () => undefined });
  }

  fieldError(controlName: keyof CheckoutRequest): string | null {
    const control = this.form.controls[controlName];
    if (!control || (!control.touched && !this.submitted())) {
      return null;
    }
    if (control.hasError('required')) {
      return 'This field is required.';
    }
    if (control.hasError('pattern') || control.hasError('email')) {
      return 'Enter a valid email address.';
    }
    if (control.hasError('maxlength')) {
      return 'This value is too long.';
    }
    return null;
  }

  canSubmit(): boolean {
    return (
      !this.submitting() &&
      !this.tokenMissing() &&
      !!this.cart() &&
      (this.cart()?.items.length ?? 0) > 0 &&
      !this.hasUnavailable()
    );
  }

  submit(): void {
    this.submitted.set(true);
    this.submitError.set(null);
    this.showReviewCartHint.set(false);

    if (!this.canSubmit()) {
      if (this.hasUnavailable()) {
        this.submitError.set(
          'One or more items are no longer available. Review your cart to remove or replace them before placing the order.',
        );
        this.showReviewCartHint.set(true);
      }
      return;
    }

    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    if (this.submitting()) {
      return;
    }

    const raw = this.form.getRawValue();
    const body: CheckoutRequest = {
      customer_name: raw.customer_name.trim(),
      customer_email: raw.customer_email.trim(),
      customer_phone: blankToNull(raw.customer_phone),
      shipping_address_line1: raw.shipping_address_line1.trim(),
      shipping_address_line2: blankToNull(raw.shipping_address_line2),
      shipping_city: raw.shipping_city.trim(),
      shipping_state: blankToNull(raw.shipping_state),
      shipping_postal_code: raw.shipping_postal_code.trim(),
      shipping_country: raw.shipping_country.trim(),
    };

    this.submitting.set(true);
    this.checkoutApi.checkout(body).subscribe({
      next: (order) => {
        // Clear guest cart only after a successful order response.
        this.cartState.resetAfterCheckout();
        this.submitting.set(false);
        void this.router.navigate(['/orders', order.reference]);
      },
      error: (error: unknown) => {
        this.submitting.set(false);
        const mapped = mapCheckoutSubmitError(error);
        this.submitError.set(mapped.message);
        this.showReviewCartHint.set(mapped.reviewCart);
      },
    });
  }
}

function blankToNull(value: string): string | null {
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function mapCheckoutSubmitError(error: unknown): {
  message: string;
  reviewCart: boolean;
} {
  const detail = readApiErrorMessage(error, 'Checkout failed. Please try again.');

  if (!(error instanceof HttpErrorResponse)) {
    return { message: detail, reviewCart: false };
  }

  if (error.status === 401) {
    return {
      message: `${detail} Your cart session may have expired — return to the cart and try again.`,
      reviewCart: true,
    };
  }

  if (error.status === 409) {
    return {
      message: `${detail} Review your cart to update quantities or remove unavailable items, then try again.`,
      reviewCart: true,
    };
  }

  if (error.status === 422) {
    return {
      message: `Please fix the highlighted details and try again. ${detail}`,
      reviewCart: false,
    };
  }

  return { message: detail, reviewCart: false };
}
