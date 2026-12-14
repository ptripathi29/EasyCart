import { expect, test } from '@playwright/test';
import { CHECKOUT_VALID, E2E } from './helpers/catalogue';
import { addPixelToCart, expectCartBadge, readCartToken } from './helpers/cart';
import { seedE2eDatabase } from './helpers/db';

async function fillCheckoutForm(
  page: import('@playwright/test').Page,
  values: Partial<Record<keyof typeof CHECKOUT_VALID, string>>,
): Promise<void> {
  for (const [name, value] of Object.entries(values)) {
    await page.locator(`#${name}`).fill(value);
  }
}

test.describe('Checkout and order confirmation', () => {
  test.beforeEach(() => {
    seedE2eDatabase();
  });

  test('invalid form shows field validation and does not clear the cart token', async ({
    page,
  }) => {
    await addPixelToCart(page, 1);
    const tokenBefore = await readCartToken(page);
    await page.goto('/checkout');

    await page.getByRole('button', { name: 'Place order' }).click();
    await expect(page.getByText('This field is required.').first()).toBeVisible();
    expect(await readCartToken(page)).toBe(tokenBefore);
    await expectCartBadge(page, 1);
  });

  test('valid checkout creates an order, clears cart state, and shows confirmation', async ({
    page,
  }) => {
    await addPixelToCart(page, 2);
    const tokenBefore = await readCartToken(page);
    expect(tokenBefore).toBeTruthy();

    await page.goto('/checkout');
    await expect(page.getByRole('heading', { name: 'Order summary' })).toBeVisible();
    await expect(page.getByText(E2E.pixel.name)).toBeVisible();
    await expect(page.getByText(/2 ×/)).toBeVisible();

    await fillCheckoutForm(page, CHECKOUT_VALID);
    await page.getByRole('button', { name: 'Place order' }).click();

    await expect(page).toHaveURL(/\/orders\/EC-/);
    const reference = page.url().split('/orders/')[1];
    expect(reference).toMatch(/^EC-/);

    expect(await readCartToken(page)).toBeNull();
    await expectCartBadge(page, 0);

    await expect(page.getByRole('heading', { name: reference })).toBeVisible();
    await expect(page.getByText('Confirmed', { exact: true })).toBeVisible();
    await expect(page.getByText(E2E.pixel.name)).toBeVisible();
    await expect(page.locator('.order-total .ec-price')).toHaveText('₹998.00');
    await expect(page.getByText(CHECKOUT_VALID.customer_name)).toHaveCount(0);
    await expect(page.getByText(CHECKOUT_VALID.customer_email)).toHaveCount(0);
    await expect(page.getByText(CHECKOUT_VALID.shipping_address_line1)).toHaveCount(0);

    await page.reload();
    await expect(page.getByRole('heading', { name: reference })).toBeVisible();
    await expect(page.getByText(E2E.pixel.name)).toBeVisible();
  });

  test('invalid order reference shows not-found state', async ({ page }) => {
    await page.goto('/orders/EC-DOESNOTEXIST');
    await expect(page.getByRole('heading', { name: 'Order not found' })).toBeVisible();
  });

  test('empty cart cannot check out', async ({ page }) => {
    await page.goto('/');
    await page.evaluate(() => localStorage.clear());
    await page.goto('/checkout');
    await expect(page.getByText(/cart session is missing|Nothing to check out/i)).toBeVisible();
  });
});
