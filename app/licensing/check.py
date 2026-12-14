"""License code: shared by the app and the license generator. Standard library only.

The generator (kept outside this project) has a copy of this file, license_check.py.
Any change here must be copied there too, or new licenses will be rejected.

A license is {"payload": {license_id, product, machine_id, erpnext_url, issued, note},
"code": "<hex>"}. The code is an HMAC-SHA256 of the payload with a secret built into the app,
so editing the machine ID or URL in a license file makes it invalid. There is no key pair to
create or keep: the generator loads this same file."""
from __future__ import annotations

import hashlib
import hmac
import json
from urllib.parse import urlsplit

PRODUCT = "biometric-attendance-sync"

# Changing this invalidates every license issued so far.
_SECRET = bytes.fromhex("ab215f25f96560e5e6ecd089dba6b0d9e03876695f9a810399c9b2b54200c01a")


def canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def license_code(payload: dict) -> str:
    return hmac.new(_SECRET, canonical(payload), hashlib.sha256).hexdigest().upper()


def code_ok(lic: dict) -> bool:
    try:
        return hmac.compare_digest(str(lic["code"]).upper(), license_code(lic["payload"]))
    except (KeyError, TypeError, ValueError):
        return False


def normalize_url(url: str | None) -> str:
    """'HTTPS://ERP.Example.com:443/' -> 'erp.example.com'. Empty string when no host."""
    url = (url or "").strip()
    if not url:
        return ""
    if "://" not in url:
        url = "https://" + url
    try:
        p = urlsplit(url)
        host = (p.hostname or "").lower()
        port = p.port
    except ValueError:
        return ""
    if not host:
        return ""
    netloc = host if port in (None, 80, 443) else f"{host}:{port}"
    return netloc + p.path.rstrip("/")
