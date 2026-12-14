import { expect, test } from '@playwright/test';
import { mainAddToCartButton } from './helpers/cart';
import { E2E } from './helpers/catalogue';
import { seedE2eDatabase } from './helpers/db';

test.describe('Homepage and catalogue', () => {
  test.beforeAll(() => {
    seedE2eDatabase();
  });

  test('homepage loads with categories and products', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('heading', { level: 1 })).toContainText(/Everyday essentials/i);
    await expect(page.getByRole('heading', { name: 'Shop by category' })).toBeVisible();
    await expect(page.getByRole('link', { name: E2E.electronics.name })).toBeVisible();
    await expect(page.getByRole('link', { name: E2E.grocery.name })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Latest arrivals' })).toBeVisible();
    await expect(page.getByRole('link', { name: new RegExp(E2E.pixel.name) })).toBeVisible();
  });

  test('search filters products by name', async ({ page }) => {
    await page.goto('/products');
    await page.getByLabel('Search products').fill('Pixel');
    await page.getByRole('button', { name: 'Search' }).click();
    await expect(page).toHaveURL(/q=Pixel/);
    await expect(page.getByText(/1 product/)).toBeVisible();
    await expect(page.getByRole('link', { name: new RegExp(E2E.pixel.name) })).toBeVisible();
    await expect(page.getByRole('link', { name: new RegExp(E2E.rice.name) })).toHaveCount(0);
  });

  test('category filtering works', async ({ page }) => {
    await page.goto('/products');
    await page.getByRole('button', { name: E2E.grocery.name }).click();
    await expect(page).toHaveURL(new RegExp(`category=${E2E.grocery.slug}`));
    await expect(page.getByRole('link', { name: new RegExp(E2E.rice.name) })).toBeVisible();
    await expect(page.getByRole('link', { name: new RegExp(E2E.pixel.name) })).toHaveCount(0);
  });

  test('pagination moves between pages', async ({ page }) => {
    await page.goto('/products');
    await expect(page.getByText(/Page 1 of/)).toBeVisible();
    await page.getByRole('button', { name: 'Next' }).click();
    await expect(page).toHaveURL(/page=2/);
    await expect(page.getByText(/Page 2 of/)).toBeVisible();
    await page.getByRole('button', { name: 'Previous' }).click();
    await expect(page).toHaveURL(/page=1|\/products$/);
  });

  test('product detail page opens', async ({ page }) => {
    await page.goto(`/products/${E2E.pixel.slug}`);
    await expect(page.getByRole('heading', { name: E2E.pixel.name })).toBeVisible();
    await expect(page.getByText(E2E.pixel.price)).toBeVisible();
    await expect(mainAddToCartButton(page)).toBeVisible();
  });

  test('invalid product slug shows not-found state', async ({ page }) => {
    await page.goto('/products/does-not-exist-e2e');
    await expect(page.getByRole('heading', { name: 'Product not found' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Browse products' })).toBeVisible();
  });
});
