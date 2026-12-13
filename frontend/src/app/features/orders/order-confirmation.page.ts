import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { catchError, combineLatest, map, of, startWith, switchMap } from 'rxjs';
import { PublicOrder } from '../../core/api/models/order.model';
import { OrderService } from '../../core/api/order.service';
import { readApiErrorMessage } from '../../core/http/api-error';
import { formatInr } from '../../core/util/money';

type OrderState =
  | { status: 'loading' }
  | { status: 'notfound'; message: string }
  | { status: 'error'; message: string }
  | { status: 'ok'; order: PublicOrder };

const SKELETON_LINES = 3;

@Component({
  selector: 'app-order-confirmation-page',
  imports: [RouterLink],
  templateUrl: './order-confirmation.page.html',
  styleUrl: './order-confirmation.page.scss',
})
export class OrderConfirmationPage {
  private readonly route = inject(ActivatedRoute);
  private readonly orders = inject(OrderService);
  private readonly reloadTick = signal(0);

  protected readonly formatInr = formatInr;
  protected readonly formatOrderDate = formatOrderDate;
  protected readonly formatStatusLabel = formatStatusLabel;
  protected readonly skeletonLines = Array.from({ length: SKELETON_LINES }, (_, i) => i);

  private readonly loadTrigger$ = combineLatest([
    this.route.paramMap,
    toObservable(this.reloadTick),
  ]).pipe(map(([params]) => params.get('reference')?.trim() ?? ''));

  protected readonly detail = toSignal(
    this.loadTrigger$.pipe(
      switchMap((reference) => {
        if (!reference) {
          return of<OrderState>({
            status: 'notfound',
            message: 'No order reference was provided',
          });
        }
        return this.orders.getByReference(reference).pipe(
          map((order): OrderState => ({ status: 'ok', order })),
          catchError((error: unknown) => {
            const message = readApiErrorMessage(
              error,
              'Could not load this order. Please try again.',
            );
            if (error instanceof HttpErrorResponse && error.status === 404) {
              return of<OrderState>({ status: 'notfound', message });
            }
            return of<OrderState>({ status: 'error', message });
          }),
          startWith<OrderState>({ status: 'loading' }),
        );
      }),
    ),
    { initialValue: { status: 'loading' } as OrderState },
  );

  protected retryLoad(): void {
    const reference = this.route.snapshot.paramMap.get('reference')?.trim() ?? '';
    if (!reference) {
      return;
    }
    this.reloadTick.update((count) => count + 1);
  }
}

/**
 * Parse API `created_at` values. Backend stores naive UTC (MySQL `time_zone +00:00`);
 * JSON often omits `Z`, which makes `Date` treat the value as local time — fix that here.
 */
export function parseOrderCreatedAt(raw: string): Date {
  const trimmed = raw.trim();
  if (!trimmed) {
    return new Date(Number.NaN);
  }
  const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(trimmed);
  const normalized =
    !hasTimezone && trimmed.includes('T') ? `${trimmed}Z` : trimmed;
  return new Date(normalized);
}

export function formatOrderDate(iso: string): string {
  const date = parseOrderCreatedAt(iso);
  if (Number.isNaN(date.getTime())) {
    return iso;
  }
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date);
}

/** Human-friendly label; raw API value stays visible in the template. */
function formatStatusLabel(status: string): string {
  const normalized = status.trim().toLowerCase().replace(/_/g, ' ');
  if (!normalized) {
    return status;
  }
  return normalized.charAt(0).toUpperCase() + normalized.slice(1);
}