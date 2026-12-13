import re

from app.core.security import (
    generate_cart_token,
    generate_order_reference,
    hash_cart_token,
)


def test_cart_tokens_are_random_and_url_safe() -> None:
    tokens = {generate_cart_token() for _ in range(50)}

    assert len(tokens) == 50
    assert all(len(token) == 43 for token in tokens)
    assert all(re.fullmatch(r"[A-Za-z0-9_-]+", token) for token in tokens)


def test_hash_is_sha256_hex_and_not_the_raw_token() -> None:
    token = generate_cart_token()

    digest = hash_cart_token(token)

    assert re.fullmatch(r"[0-9a-f]{64}", digest)
    assert digest != token
    assert token not in digest


def test_hash_is_deterministic_and_distinct_per_token() -> None:
    assert hash_cart_token("abc") == hash_cart_token("abc")
    assert hash_cart_token("abc") != hash_cart_token("abd")
    # Known SHA-256 test vector for "abc".
    assert hash_cart_token("abc") == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_order_references_are_unpredictable_and_bounded() -> None:
    refs = {generate_order_reference() for _ in range(50)}

    assert len(refs) == 50
    assert all(ref.startswith("EC-") for ref in refs)
    assert all(len(ref) <= 20 for ref in refs)
    assert all(re.fullmatch(r"EC-[0-9A-F]+", ref) for ref in refs)
