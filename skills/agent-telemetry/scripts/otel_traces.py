"""CLI wrapper for skills/agent-telemetry/scripts/otel_traces.py forwarding to telemetry.telemetry_tui."""

from __future__ import annotations

from pathlib import Path
import sys

HERE = Path(__file__).resolve()
for parent in HERE.parents:
    if (parent / "src" / "telemetry" / "telemetry_tui.py").is_file():
        if str(parent / "src") not in sys.path:
            sys.path.insert(0, str(parent / "src"))
        break

from telemetry.telemetry_tui import (  # noqa: E402
    build_telemetry_viewmodel,
    configure_telemetry_sink,
    main,
)

__all__ = ["build_telemetry_viewmodel", "configure_telemetry_sink", "main"]


if __name__ == "__main__":
    raise SystemExit(main())
