from __future__ import annotations

import os
import shutil
import subprocess
import sys


def ok(label: str, value: str) -> None:
    print(f"[OK] {label}: {value}")


def fail(label: str, value: str) -> None:
    print(f"[ERROR] {label}: {value}")


def main() -> int:
    print("GenStress-SUMO - environment check\n")
    ok("Python", sys.version.split()[0])

    sumo_home = os.environ.get("SUMO_HOME")
    if not sumo_home:
        fail("SUMO_HOME", "variable not defined")
        return 1
    ok("SUMO_HOME", sumo_home)

    sumo_bin = shutil.which("sumo")
    if not sumo_bin:
        candidate = os.path.join(sumo_home, "bin", "sumo.exe" if os.name == "nt" else "sumo")
        if os.path.exists(candidate):
            sumo_bin = candidate
        else:
            fail("SUMO binary", "not found in PATH or SUMO_HOME/bin")
            return 1
    ok("SUMO binary", sumo_bin)

    result = subprocess.run([sumo_bin, "--version"], capture_output=True, text=True, check=False)
    version_text = (result.stdout or result.stderr).splitlines()[0] if (result.stdout or result.stderr) else "unknown"
    if result.returncode != 0:
        fail("sumo --version", version_text)
        return 1
    ok("SUMO version", version_text)

    try:
        import traci  # noqa: F401
        ok("TraCI import", "successful")
    except Exception as exc:
        fail("TraCI import", repr(exc))
        return 1

    try:
        import sumolib  # noqa: F401
        ok("sumolib import", "successful")
    except Exception as exc:
        fail("sumolib import", repr(exc))
        return 1

    print("\nEnvironment ready for Phase 2.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
