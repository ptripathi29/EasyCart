/** Format a backend Decimal JSON string (e.g. "499.00") for INR display. */
export function formatInr(amount: string): string {
  const normalized = amount.trim();
  if (!normalized) {
    return '₹0.00';
  }
  return `₹${normalized}`;
}
