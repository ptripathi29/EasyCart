import { expect, type Page } from '@playwright/test';
import { CART_TOKEN_KEY, E2E } from './catalogue';

/**
 * The product page's own purchase button, inside `.detail__buy`.
 * Recommendation cards under "More from …" also expose "Add to cart";
 * those live in `.related` and are not included here.
 */
export function mainAddToCartButton(page: Page) {
  return page.locator('.detail__buy').getByRole('button', { name: 'Add to cart' });
}

export async function addPixelToCart(page: Page, quantity = 1): Promise<void> {
  await page.goto(`/products/${E2E.pixel.slug}`);
  await expect(page.getByRole('heading', { name: E2E.pixel.name })).toBeVisible();

  if (quantity > 1) {
    const input = page.locator('#detail-qty');
    await input.fill(String(quantity));
    await input.blur();
  }

  await mainAddToCartButton(page).click();
  await expect(page.getByRole('status').filter({ hasText: /Added|Cart updated/i })).toBeVisible();
}

export async function expectCartBadge(page: Page, count: number): Promise<void> {
  const cartLink = page.locator('.primary-nav__link--cart');
  if (count <= 0) {
    await expect(cartLink.locator('.cart-badge')).toHaveCount(0);
    await expect(cartLink).toHaveAttribute('aria-label', /empty/i);
    return;
  }
  await expect(cartLink.locator('.cart-badge')).toHaveText(String(count));
}

export async function readCartToken(page: Page): Promise<string | null> {
  return page.evaluate((key) => localStorage.getItem(key), CART_TOKEN_KEY);
}

export async function setCartToken(page: Page, token: string | null): Promise<void> {
  await page.evaluate(
    ({ key, token: value }) => {
      if (value == null || value === '') {
        localStorage.removeItem(key);
      } else {
        localStorage.setItem(key, value);
      }
    },
    { key: CART_TOKEN_KEY, token },
  );
}
