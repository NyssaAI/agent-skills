"""Responsibility: Parse pasted Langfuse, PostHog, and OTLP .env blocks or key-modal snippets while ignoring masked placeholders.
Public interface:
`-- parse_telemetry_env_block(raw_text)
"""

from __future__ import annotations

import re

_ENV_LINE_RE = re.compile(r"^\s*(?:export\s+|\$env:)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+?)\s*$")
_STANDALONE_LF_SK_RE = re.compile(r"\b(sk-lf-[A-Za-z0-9-]{16,})\b")
_MASK_MARKERS: tuple[str, ...] = ("\u2022", "***", "...", "\u2026")


def _is_masked_value(val: str) -> bool:
    return any(marker in val for marker in _MASK_MARKERS)


def parse_telemetry_env_block(raw_text: str) -> dict[str, str]:
    """Extract Langfuse, PostHog, or OTLP settings from a pasted .env snippet or Langfuse key modal."""
    kv: dict[str, str] = {}
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = _ENV_LINE_RE.match(stripped)
        if not m:
            continue
        key, raw_val = m.group(1).upper(), m.group(2).strip()
        if len(raw_val) >= 2 and raw_val[0] == raw_val[-1] and raw_val[0] in {'"', "'"}:
            raw_val = raw_val[1:-1].strip()
        if raw_val and not _is_masked_value(raw_val):
            kv[key] = raw_val

    out: dict[str, str] = {}
    if any(k in kv for k in ("LANGFUSE_SECRET_KEY", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_BASE_URL", "LANGFUSE_HOST")):
        out["sink"] = "langfuse"
        if kv.get("LANGFUSE_BASE_URL") or kv.get("LANGFUSE_HOST"):
            out["url"] = kv.get("LANGFUSE_BASE_URL") or kv["LANGFUSE_HOST"]
        if kv.get("LANGFUSE_PUBLIC_KEY"):
            out["public_key"] = kv["LANGFUSE_PUBLIC_KEY"]
        if kv.get("LANGFUSE_SECRET_KEY"):
            out["secret_key"] = kv["LANGFUSE_SECRET_KEY"]

    if "secret_key" not in out:
        m_sk = _STANDALONE_LF_SK_RE.search(raw_text)
        if m_sk and not _is_masked_value(m_sk.group(1)):
            out.setdefault("sink", "langfuse")
            out["secret_key"] = m_sk.group(1)

    if any(k in kv for k in ("POSTHOG_API_KEY", "NEXT_PUBLIC_POSTHOG_KEY", "POSTHOG_HOST", "NEXT_PUBLIC_POSTHOG_HOST")):
        out.setdefault("sink", "posthog")
        if kv.get("POSTHOG_HOST") or kv.get("NEXT_PUBLIC_POSTHOG_HOST"):
            out.setdefault("url", kv.get("POSTHOG_HOST") or kv["NEXT_PUBLIC_POSTHOG_HOST"])
        if kv.get("POSTHOG_API_KEY") or kv.get("NEXT_PUBLIC_POSTHOG_KEY"):
            out["api_key"] = kv.get("POSTHOG_API_KEY") or kv["NEXT_PUBLIC_POSTHOG_KEY"]

    if "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT" in kv:
        out.setdefault("sink", "otlp")
        out.setdefault("url", kv["OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"])
    return out
