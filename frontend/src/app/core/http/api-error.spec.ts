import { HttpErrorResponse } from '@angular/common/http';
import { readApiErrorMessage } from './api-error';

describe('readApiErrorMessage', () => {
  it('returns backend string detail when present', () => {
    const error = new HttpErrorResponse({
      status: 409,
      error: { detail: 'Insufficient stock: 2 available' },
    });
    expect(readApiErrorMessage(error)).toBe('Insufficient stock: 2 available');
  });

  it('formats FastAPI validation detail arrays', () => {
    const error = new HttpErrorResponse({
      status: 422,
      error: {
        detail: [
          { loc: ['body', 'customer_email'], msg: 'Invalid email address' },
          { loc: ['body', 'shipping_city'], msg: 'Field required' },
        ],
      },
    });
    expect(readApiErrorMessage(error)).toContain('customer_email: Invalid email address');
    expect(readApiErrorMessage(error)).toContain('shipping_city: Field required');
  });

  it('falls back when detail is missing', () => {
    const error = new HttpErrorResponse({ status: 500, statusText: 'Server Error' });
    expect(readApiErrorMessage(error, 'Checkout failed')).toBe('Checkout failed');
  });
});
