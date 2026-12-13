/**
 * Mirrors backend cart schemas (`CartResponse`, `CartCreateResponse`, line items).
 * Money fields are JSON strings (Pydantic Decimal).
 */

export interface CartItemProduct {
  id: number;
  name: string;
  slug: string;
  image_url: string | null;
  stock_quantity: number;
  is_available: boolean;
}

export interface CartItem {
  product_id: number;
  quantity: number;
  /** Decimal string */
  unit_price: string;
  /** Decimal string */
  line_total: string;
  product: CartItemProduct;
}

export interface Cart {
  id: number;
  items: CartItem[];
  currency: string;
  /** Decimal string */
  total_amount: string;
  total_quantity: number;
}

/** Returned only when `POST /api/v1/cart` creates a new guest cart. */
export interface CartCreateResponse extends Cart {
  token: string;
}

export interface AddCartItemRequest {
  product_id: number;
  quantity?: number;
}

export interface UpdateCartItemRequest {
  quantity: number;
}
