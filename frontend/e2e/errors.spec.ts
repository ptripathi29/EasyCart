import { expect, test } from '@playwright/test';
import { E2E } from './helpers/catalogue';
import {
  addPixelToCart,
  expectCartBadge,
  mainAddToCartButton,
  readCartToken,
  setCartToken,
} from './helpers/cart';
import { seedE2eDatabase, setProductStock } from './helpers/db';

test.describe('Error scenarios', () => {
  test.beforeEach(() => {
    seedE2eDatabase();
  });

  test('out-of-stock product cannot be added to cart', async ({ page }) => {
    await page.goto(`/products/${E2E.outOfStock.slug}`);
    await expect(page.getByText('Out of stock', { exact: true })).toBeVisible();
    await expect(
      page.getByRole('status').filter({ hasText: /cannot be added to the cart/i }),
    ).toBeVisible();
    await expect(mainAddToCartButton(page)).toHaveCount(0);
  });

  test('unavailable cart line blocks checkout without creating an order', async ({ page }) => {
    await page.goto(`/products/${E2E.lowStock.slug}`);
    await mainAddToCartButton(page).click();
    await expect(page.getByRole('status').filter({ hasText: /Added|Cart updated/i })).toBeVisible();
    const tokenBefore = await readCartToken(page);
    expect(tokenBefore).toBeTruthy();

    // Deplete stock after the item is already in the cart (test DB only).
    setProductStock(E2E.lowStock.slug, 0);

    const checkoutPosts: string[] = [];
    page.on('request', (request) => {
      if (request.method() === 'POST' && request.url().includes('/api/v1/checkout')) {
        checkoutPosts.push(request.url());
      }
    });

    await page.goto('/checkout');
    await expect(page.getByText(E2E.lowStock.name)).toBeVisible();
    await expect(
      page.getByRole('status').filter({ hasText: /no longer available/i }),
    ).toBeVisible();
    await expect(page.getByText('Unavailable', { exact: true })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Place order' })).toBeDisabled();
    await expect(page.getByRole('link', { name: 'Review cart' }).first()).toBeVisible();
    expect(await readCartToken(page)).toBe(tokenBefore);
    await expect(page).toHaveURL(/\/checkout/);
    expect(checkoutPosts).toEqual([]);

    await page.getByRole('link', { name: 'Review cart' }).first().click();
    await expect(page).toHaveURL(/\/cart/);
    expect(await readCartToken(page)).toBe(tokenBefore);
    expect(checkoutPosts).toEqual([]);
  });

  test('invalid cart token is handled without pretending the old cart remains', async ({
    page,
  }) => {
    await addPixelToCart(page, 1);
    await setCartToken(page, 'definitely-not-a-valid-token');
    await page.goto('/cart');

    await expect(
      page.getByText(/expired|new empty cart|cart is empty|Invalid cart token/i).first(),
    ).toBeVisible();
    await expectCartBadge(page, 0);
  });

  test('backend unavailable shows an API error on the catalogue', async ({ page }) => {
    await page.route('**/api/v1/products**', (route) => route.abort('failed'));
    await page.route('**/api/v1/categories**', (route) => route.abort('failed'));
    await page.goto('/products');
    await expect(page.getByRole('alert')).toBeVisible();
  });
});
