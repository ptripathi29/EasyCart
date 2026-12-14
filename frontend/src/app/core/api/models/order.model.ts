/**
 * Mirrors backend `CheckoutRequest`, `OrderItemRead`, `OrderResponse` (checkout),
 * and `PublicOrderResponse` (GET by reference).
 * Money fields are JSON strings (Pydantic Decimal). Internal numeric order id is not exposed.
 */

export interface CheckoutRequest {
  customer_name: string;
  customer_email: string;
  customer_phone?: string | null;
  shipping_address_line1: string;
  shipping_address_line2?: string | null;
  shipping_city: string;
  shipping_state?: string | null;
  shipping_postal_code: string;
  shipping_country: string;
}

export interface OrderItem {
  product_id: number;
  product_name: string;
  /** Decimal string */
  unit_price: string;
  quantity: number;
  /** Decimal string */
  line_total: string;
}

/** Full checkout response — includes customer PII. Not used for public GET. */
export interface OrderConfirmation {
  reference: string;
  status: string;
  currency: string;
  customer_name: string;
  customer_email: string;
  customer_phone: string | null;
  shipping_address_line1: string;
  shipping_address_line2: string | null;
  shipping_city: string;
  shipping_state: string | null;
  shipping_postal_code: string;
  shipping_country: string;
  /** Decimal string */
  total_amount: string;
  total_quantity: number;
  created_at: string;
  items: OrderItem[];
}

/**
 * Public order lookup (`GET /api/v1/orders/{reference}`).
 * Omits customer email, phone, name, and shipping address fields.
 */
export interface PublicOrder {
  reference: string;
  status: string;
  currency: string;
  /** Decimal string */
  total_amount: string;
  total_quantity: number;
  created_at: string;
  items: OrderItem[];
}

/** @deprecated Prefer PublicOrder or OrderConfirmation — kept as alias for PublicOrder. */
export type Order = PublicOrder;
