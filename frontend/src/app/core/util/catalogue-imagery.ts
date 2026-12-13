/**
 * Merchandising imagery for the EasyCart storefront.
 * Category tiles have no API image field — map by slug.
 * Product cards prefer API `image_url`, then this slug map, then placeholder.
 */

const u = (photoId: string, w = 800) =>
  `https://images.unsplash.com/${photoId}?auto=format&fit=crop&w=${w}&q=80`;

/** Full-bleed homepage hero (lifestyle shopping). */
export const HOME_HERO_IMAGE = u('photo-1483985988355-763728e1935b', 1600);

/** Shown when a remote product image 404s or fails to decode. */
export const PRODUCT_IMAGE_FALLBACK =
  'data:image/svg+xml,' +
  encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="800" viewBox="0 0 640 800" role="img">
      <rect width="640" height="800" fill="#e7eee9"/>
      <rect x="180" y="250" width="280" height="220" rx="24" fill="#d5ded7"/>
      <text x="320" y="560" text-anchor="middle" fill="#1b5e45" font-family="Georgia, serif" font-size="36">EasyCart</text>
    </svg>`,
  );

export const CATEGORY_IMAGES: Readonly<Record<string, string>> = {
  electronics: u('photo-1498049794561-7780e7231661'),
  fashion: u('photo-1445205170230-053b83016050'),
  // Kitchen counter lifestyle — framed for 4:3 tiles.
  'home-kitchen': u('photo-1556909114-f6e7ad7d3136'),
  beauty: u('photo-1596462502278-27bfdc403348'),
  accessories: u('photo-1524592094714-0f0654e20314'),
};

export const PRODUCT_IMAGES: Readonly<Record<string, string>> = {
  'wireless-bluetooth-earbuds': u('photo-1590658268037-6bf12165a8df'),
  'usb-c-fast-charger-65w': u('photo-1583863788434-e58a36330cf0'),
  'portable-power-bank-20000mah': u('photo-1592899677977-9c10ca588bbd'),
  'noise-cancelling-headphones': u('photo-1505740420928-5e560c06d30e'),
  'cotton-crew-neck-tshirt': u('photo-1521572163474-6864f9cf17ab'),
  'slim-fit-denim-jeans': u('photo-1542272604-787c3835535d'),
  'lightweight-running-shoes': u('photo-1542291026-7eec264c27ff'),
  'quilted-winter-jacket': u('photo-1551028719-00167b16eac5'),
  'stainless-steel-cookware-set': u('photo-1556910103-1c02745aae4d'),
  'ceramic-nonstick-frying-pan': u('photo-1556911220-bff31c812dce'),
  'electric-kettle-1-7l': u('photo-1571934811356-5cc061b6821f'),
  'bamboo-cutting-board': u('photo-1606313564200-e75d5e30476c'),
  'vitamin-c-face-serum': u('photo-1611930022073-b7a4ba5fcccd'),
  'hydrating-moisturiser-50ml': u('photo-1556228578-0d85b1a4d571'),
  'gentle-foaming-face-wash': u('photo-1556228720-195a672e8a03'),
  'hair-care-shampoo-250ml': u('photo-1535585209827-a15fcdbc4c2d'),
  'leather-crossbody-bag': u('photo-1584917865442-de89df76afd3'),
  // Higher-contrast watch (avoids near-white-on-white crop that looked “blank”).
  'minimal-analog-watch': u('photo-1524592094714-0f0654e20314'),
  'polarised-sunglasses': u('photo-1572635196237-14b3f281503f'),
  'canvas-weekender-tote': u('photo-1547949003-9792a18a2601'),
};

export function categoryImageUrl(slug: string): string | null {
  return CATEGORY_IMAGES[slug] ?? null;
}

export function productImageUrl(product: {
  slug: string;
  image_url: string | null;
}): string | null {
  const mapped = PRODUCT_IMAGES[product.slug];
  if (mapped) {
    return mapped;
  }
  const fromApi = product.image_url?.trim();
  return fromApi || null;
}
