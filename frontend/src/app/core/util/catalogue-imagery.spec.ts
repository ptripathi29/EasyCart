import {
  PRODUCT_IMAGE_FALLBACK,
  categoryImageUrl,
  productImageUrl,
} from './catalogue-imagery';

describe('catalogue-imagery', () => {
  it('maps known category and product slugs to public Unsplash URLs', () => {
    expect(categoryImageUrl('electronics')).toContain('unsplash');
    expect(categoryImageUrl('home-kitchen')).toContain('unsplash');
    expect(productImageUrl({ slug: 'minimal-analog-watch', image_url: null })).toContain(
      'unsplash',
    );
    expect(productImageUrl({ slug: 'leather-crossbody-bag', image_url: null })).toContain(
      'unsplash',
    );
  });

  it('falls back to API image_url for unknown product slugs', () => {
    expect(
      productImageUrl({
        slug: 'mystery-novel',
        image_url: 'https://cdn.example/book.jpg',
      }),
    ).toBe('https://cdn.example/book.jpg');
  });

  it('exposes a local SVG fallback for broken remote images', () => {
    expect(PRODUCT_IMAGE_FALLBACK.startsWith('data:image/svg+xml,')).toBe(true);
  });
});
