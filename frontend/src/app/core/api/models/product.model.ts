import { CategorySummary } from './category.model';

/**
 * Mirrors backend `ProductRead` / `ProductListResponse`.
 * Money fields are JSON strings (Pydantic Decimal) — never use number for INR math.
 */

export interface Product {
  id: number;
  name: string;
  slug: string;
  description: string | null;
  /** Decimal string, e.g. "499.00" */
  price: string;
  stock_quantity: number;
  image_url: string | null;
  created_at: string;
  category: CategorySummary;
}

export interface ProductListResponse {
  items: Product[];
  page: number;
  page_size: number;
  total: number;
}
