import { expect, test } from '@playwright/test';
import { E2E } from './helpers/catalogue';
import { addPixelToCart, expectCartBadge, readCartToken } from './helpers/cart';
import { seedE2eDatabase } from './helpers/db';

test.describe('Guest cart', () => {
  test.beforeEach(() => {
    seedE2eDatabase();
  });

  test('add to cart updates badge and persists across refresh', async ({ page }) => {
    await addPixelToCart(page, 1);
    await expectCartBadge(page, 1);

    const token = await readCartToken(page);
    expect(token).toBeTruthy();

    await page.reload();
    await expectCartBadge(page, 1);
    expect(await readCartToken(page)).toBe(token);

    await page.goto('/cart');
    await expect(page.getByRole('heading', { name: 'Your cart' })).toBeVisible();
    await expect(page.locator('.cart-line__name', { hasText: E2E.pixel.name })).toBeVisible();
    await expect(page.getByRole('complementary', { name: 'Cart summary' }).getByText(E2E.pixel.price)).toBeVisible();
  });

  test('quantity controls, remove, and clear cart', async ({ page }) => {
    await addPixelToCart(page, 1);
    await page.goto('/cart');

    await page.getByRole('button', { name: new RegExp(`Increase quantity of ${E2E.pixel.name}`) }).click();
    await expect(page.locator('.qty__value')).toHaveText('2');
    await expectCartBadge(page, 2);

    await page.getByRole('button', { name: new RegExp(`Decrease quantity of ${E2E.pixel.name}`) }).click();
    await expect(page.locator('.qty__value')).toHaveText('1');
    await expectCartBadge(page, 1);

    await page.getByRole('button', { name: new RegExp(`Remove ${E2E.pixel.name}`) }).click();
    await expect(page.getByRole('heading', { name: 'Your cart is empty' })).toBeVisible();
    await expectCartBadge(page, 0);

    await addPixelToCart(page, 1);
    await page.goto('/cart');
    await page.getByRole('button', { name: 'Clear cart' }).click();
    await page.getByRole('button', { name: 'Yes, clear cart' }).click();
    await expect(page.getByRole('heading', { name: 'Your cart is empty' })).toBeVisible();
    await expectCartBadge(page, 0);
  });
});
