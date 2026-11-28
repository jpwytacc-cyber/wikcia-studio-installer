"""Optional offline licence validation for future release integration.
No network, no Stripe keys, no automatic enforcement. Trusted Ed25519 public key
must be supplied by a reviewed application release, not by an untrusted token.
"""
import base64
import json
import re
import time

PLANS = {"starter": (79, 199, 1), "business": (149, 299, 3), "agency": (299, 599, 5), "founding_business": (99, 199, 3)}
MAX_AGE_MS = 7 * 24 * 60 * 60 * 1000
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)

def _decode(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid base64url")
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))

def verify_license(token, organization, device, trusted_public_key_pem, now_ms=None):
    """Return verified claims or None; never unlock features solely from a checkout."""
    try:
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        if not isinstance(token, str) or len(token) > 4096:
            return None
        body, signature = token.split(".")
        raw, sig = _decode(body), _decode(signature)
        key = load_pem_public_key(trusted_public_key_pem)
        if not isinstance(key, Ed25519PublicKey):
            return None
        key.verify(sig, body.encode("ascii"))
        claims = json.loads(raw)
        now = int(time.time() * 1000) if now_ms is None else now_ms
        if not isinstance(claims, dict) or type(now) is not int:
            return None
        if claims.get("v") != 1 or claims.get("iss") != "wikcia-one" or claims.get("aud") != "wikcia-desktop":
            return None
        if claims.get("org") != organization or claims.get("device") != device or not UUID.fullmatch(organization) or not UUID.fullmatch(device):
            return None
        if claims.get("plan") not in PLANS or type(claims.get("iat")) is not int or type(claims.get("exp")) is not int:
            return None
        if not (claims["iat"] <= now < claims["exp"]) or claims["exp"] - claims["iat"] > MAX_AGE_MS:
            return None
        return claims
    except Exception:
        return None

def enforcement_enabled():
    # Deliberately disabled pending signed release, device activation and legacy review.
    return False
