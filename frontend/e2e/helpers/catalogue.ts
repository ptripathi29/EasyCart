/** Stable E2E catalogue — must match backend/scripts/e2e_db.py */
export const E2E = {
  electronics: { name: 'E2E Electronics', slug: 'e2e-electronics' },
  grocery: { name: 'E2E Grocery', slug: 'e2e-grocery' },
  pixel: { name: 'E2E Pixel Phone', slug: 'e2e-pixel-phone', price: '₹499.00' },
  rice: { name: 'E2E Organic Rice', slug: 'e2e-organic-rice', price: '₹120.00' },
  outOfStock: { name: 'E2E Out Of Stock', slug: 'e2e-out-of-stock' },
  lowStock: { name: 'E2E Low Stock', slug: 'e2e-low-stock', price: '₹75.00' },
} as const;

export const CART_TOKEN_KEY = 'easycart.cartToken';

export const CHECKOUT_VALID = {
  customer_name: 'Asha Rao',
  customer_email: 'asha.e2e@example.com',
  customer_phone: '+919876543210',
  shipping_address_line1: '12 MG Road',
  shipping_address_line2: 'Apt 4',
  shipping_city: 'Bengaluru',
  shipping_state: 'KA',
  shipping_postal_code: '560001',
  shipping_country: 'India',
} as const;
