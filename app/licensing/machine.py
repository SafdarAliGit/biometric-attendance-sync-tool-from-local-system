"""Stable machine fingerprint used to bind a license to one computer.

Linux: /etc/machine-id · Windows: HKLM\\SOFTWARE\\Microsoft\\Cryptography\\MachineGuid ·
macOS: IOPlatformUUID. The raw id never leaves the machine: only a salted hash is shown."""
from __future__ import annotations

import hashlib
import platform
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

_SALT = b"BiometricAttendanceSync/machine/v1"


def _raw_id() -> str:
    if sys.platform.startswith("linux"):
        for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            try:
                v = Path(p).read_text().strip()
                if v:
                    return v
            except OSError:
                pass
    elif sys.platform.startswith("win"):
        try:
            import winreg  # type: ignore
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography",
                                0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                return winreg.QueryValueEx(k, "MachineGuid")[0]
        except OSError:
            pass
    elif sys.platform == "darwin":
        try:
            out = subprocess.run(["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
                                 capture_output=True, text=True, timeout=5).stdout
            for line in out.splitlines():
                if "IOPlatformUUID" in line:
                    return line.split('"')[-2]
        except (OSError, subprocess.SubprocessError):
            pass
    import uuid
    return f"{platform.node()}-{uuid.getnode():012x}"


@lru_cache(maxsize=1)
def machine_id() -> str:
    """e.g. BAS-7F3A-91C2-0B4E-D6A8-55E1"""
    h = hashlib.sha256(_SALT + _raw_id().encode()).hexdigest().upper()
    return "BAS-" + "-".join(h[i:i + 4] for i in range(0, 20, 4))
