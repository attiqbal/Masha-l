import pytest

from mashal.core.security import PinError, hash_pin, sign, unsign, verify_pin


def test_pin_hash_round_trip():
    stored = hash_pin("4821")
    assert "4821" not in stored
    assert verify_pin("4821", stored)
    assert not verify_pin("4822", stored)


@pytest.mark.parametrize("bad", ["12", "abcd", "123456789", "12 34", ""])
def test_pin_rules(bad):
    with pytest.raises(PinError):
        hash_pin(bad)


def test_signed_token_rejects_tampering_and_expiry():
    secret = b"k"
    token = sign(secret, {"pid": 3}, 60)
    assert unsign(secret, token)["pid"] == 3
    assert unsign(b"other", token) is None
    raw, mac = token.rsplit(".", 1)
    assert unsign(secret, raw[:-2] + "xx." + mac) is None
    assert unsign(secret, sign(secret, {"pid": 3}, -1)) is None
    assert unsign(secret, None) is None
