"""Generate the macOS user agent plist for this checkout."""

import plistlib
import sys
from pathlib import Path

LABEL = "local.rentpulse.receiver"


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    python = root / ".venv" / "bin" / "python"
    if not python.is_file():
        sys.exit(
            "Install the RentPulse virtual environment before generating the plist."
        )
    agent = {
        "Label": LABEL,
        "ProgramArguments": [str(python), "-u", "-m", "rentpulse"],
        "WorkingDirectory": str(root),
        "KeepAlive": True,
        "ThrottleInterval": 15,
        "StandardOutPath": str(root / "rentpulse-service.log"),
        "StandardErrorPath": str(root / "rentpulse-service-errors.log"),
    }
    plistlib.dump(agent, sys.stdout.buffer)


if __name__ == "__main__":
    main()
