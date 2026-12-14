"""License verification, installation and enforcement.

A license file (data/license.json) is {"payload": {...}, "code": "<hex>"} (see check.py) with
payload = {license_id, product, machine_id, erpnext_url, issued, note}.

The license is valid only when
  * its code matches its payload (the file has not been edited),
  * machine_id matches this computer,
  * erpnext_url matches the ERPNext URL in Settings (scheme, letter case and a trailing slash
    are ignored; host, port and path must be the same).
Without a valid license nothing is synced and the GUI shows only the license screen."""
from __future__ import annotations

import json
import threading

from .. import config, db
from ..errors import TaskError
from .check import PRODUCT, code_ok, normalize_url  # noqa: F401  (normalize_url is re-exported)
from .machine import machine_id

_lock = threading.Lock()
_file_cache: tuple[float, dict | None, bool, str] | None = None  # (mtime, lic, code_ok, reason)


class LicenseError(TaskError):
    def __init__(self, message: str):
        super().__init__(message, retryable=False)


def _check_code(lic: dict) -> tuple[bool, str]:
    if not isinstance(lic, dict) or not isinstance(lic.get("payload"), dict):
        return False, "This is not a license file."
    if not code_ok(lic):
        return False, "The license is not valid (the file was changed or is not genuine)."
    if lic["payload"].get("product") != PRODUCT:
        return False, "This license is for a different product."
    return True, ""


def verify(lic: dict, erpnext_url: str | None) -> tuple[bool, str]:
    ok, reason = _check_code(lic)
    if not ok:
        return False, reason
    return _check_terms(lic["payload"], erpnext_url)


def _check_terms(payload: dict, erpnext_url: str | None) -> tuple[bool, str]:
    if payload.get("machine_id") != machine_id():
        return False, "This license belongs to another computer."
    licensed = normalize_url(payload.get("erpnext_url"))
    if not licensed:
        return False, "The license has no ERPNext URL."
    if normalize_url(erpnext_url) != licensed:
        return False, (f"The ERPNext URL in Settings ({erpnext_url or 'empty'}) is not the "
                       f"licensed URL ({payload.get('erpnext_url')}).")
    return True, "Valid"


def _load_file() -> tuple[dict | None, bool, str]:
    """The installed license with its code check, re-read only when the file changes."""
    global _file_cache
    try:
        mtime = config.LICENSE_PATH.stat().st_mtime
    except OSError:
        _file_cache = None
        return None, False, "No license installed."
    with _lock:
        if _file_cache and _file_cache[0] == mtime:
            return _file_cache[1], _file_cache[2], _file_cache[3]
        try:
            lic = json.loads(config.LICENSE_PATH.read_text("utf-8"))
            ok, reason = _check_code(lic)
        except (OSError, ValueError):
            lic, ok, reason = None, False, "The installed license file is damaged."
        _file_cache = (mtime, lic, ok, reason)
        return lic, ok, reason


def status() -> dict:
    """{valid, reason, machine_id, payload, configured_url}"""
    url = db.get_setting("erpnext_url") or ""
    out: dict = {"machine_id": machine_id(), "valid": False, "payload": None,
                 "configured_url": url}
    lic, lic_ok, reason = _load_file()
    if lic is None or not lic_ok:
        out["reason"] = reason
        return out
    payload = lic["payload"]
    ok, reason = _check_terms(payload, url)
    out.update(valid=ok, reason=reason, payload=payload)
    return out


def is_valid() -> bool:
    return status()["valid"]


def require_valid(action: str = "sync") -> None:
    st = status()
    if not st["valid"]:
        raise LicenseError(f"{st['reason']} A valid license is needed to {action}.")


def url_allowed(url: str | None) -> bool:
    """True when the installed license is valid for this computer and for this ERPNext URL."""
    lic, lic_ok, _ = _load_file()
    return bool(lic and lic_ok and _check_terms(lic["payload"], url)[0])


def licensed_url() -> str | None:
    lic, lic_ok, _ = _load_file()
    return lic["payload"].get("erpnext_url") if lic and lic_ok else None


def install(lic: dict | str) -> dict:
    """Verify and store a license. The ERPNext URL in Settings is set to the licensed URL."""
    if isinstance(lic, str):
        try:
            lic = json.loads(lic)
        except ValueError:
            raise LicenseError("The license file is not valid JSON.")
    if not isinstance(lic, dict):
        raise LicenseError("This is not a license file.")
    ok, reason = _check_code(lic)
    if ok:
        ok, reason = _check_terms(lic["payload"], lic["payload"].get("erpnext_url"))
    if not ok:
        raise LicenseError(reason)
    url = lic["payload"]["erpnext_url"].strip().rstrip("/")
    current = db.get_setting("erpnext_url") or ""
    if normalize_url(current) != normalize_url(url):
        db.set_settings({"erpnext_url": url})
        from ..erpnext import _method_cache
        _method_cache.clear()
    config.ensure_dirs()
    config.LICENSE_PATH.write_text(json.dumps(lic, indent=2), "utf-8")
    return status()


def remove() -> None:
    try:
        config.LICENSE_PATH.unlink()
    except OSError:
        pass
