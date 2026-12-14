import { expect, test } from '@playwright/test';
import { CHECKOUT_VALID, E2E } from './helpers/catalogue';
import { addPixelToCart, expectCartBadge, readCartToken } from './helpers/cart';
import { seedE2eDatabase } from './helpers/db';

/**
 * Successful customer journey with video + trace always retained
 * (see playwright.config.ts project `chromium-journey-recording`).
 */
test.describe('Recorded customer journey', () => {
  test('browse → cart → checkout → order confirmation', async ({ page }, testInfo) => {
    seedE2eDatabase();

    await page.goto('/');
    await expect(page.getByRole('link', { name: new RegExp(E2E.pixel.name) })).toBeVisible();

    await addPixelToCart(page, 1);
    await expectCartBadge(page, 1);

    await page.goto('/cart');
    await expect(page.locator('.cart-line__name', { hasText: E2E.pixel.name })).toBeVisible();
    await page.getByRole('link', { name: 'Proceed to checkout' }).click();

    for (const [name, value] of Object.entries(CHECKOUT_VALID)) {
      await page.locator(`#${name}`).fill(value);
    }
    await page.getByRole('button', { name: 'Place order' }).click();

    await expect(page).toHaveURL(/\/orders\/EC-/);
    expect(await readCartToken(page)).toBeNull();
    await expect(page.getByText(E2E.pixel.name)).toBeVisible();
    await expect(page.getByText(CHECKOUT_VALID.customer_email)).toHaveCount(0);

    await testInfo.attach('journey-note', {
      body: 'Successful guest journey recording retained via project video: on',
      contentType: 'text/plain',
    });
  });
});
