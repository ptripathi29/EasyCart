import hashlib
import secrets

CART_TOKEN_BYTES = 32
ORDER_REFERENCE_PREFIX = "EC-"
ORDER_REFERENCE_SUFFIX_BYTES = 5  # 10 hex chars → total reference length 13 (<= 20)


def generate_cart_token() -> str:
    """Create a new random guest-cart token (URL-safe, 43 characters, 256 bits of entropy).

    The raw token is given to the browser only (ideally an HttpOnly cookie) and is never stored.
    """
    return secrets.token_urlsafe(CART_TOKEN_BYTES)


def hash_cart_token(token: str) -> str:
    """SHA-256 hex digest (64 chars) of a cart token: the value stored in carts.token_hash.

    A plain, unsalted hash is appropriate here because the token is already a high-entropy
    random secret (not a guessable password), and a deterministic hash allows an indexed
    equality lookup.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_order_reference() -> str:
    """Public, non-sequential order reference (e.g. EC-A1B2C3D4E5), max 20 ASCII chars.

    Uses ``secrets`` so references are unpredictable; sequential database IDs are never used
    as the public order number.
    """
    suffix = secrets.token_hex(ORDER_REFERENCE_SUFFIX_BYTES).upper()
    return f"{ORDER_REFERENCE_PREFIX}{suffix}"
