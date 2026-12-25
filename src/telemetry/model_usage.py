"""Responsibility: Normalize cross-host exclusive token usage, canonicalize Antigravity Gemini 4 model IDs, and parse tool execution windows.
Public interface:
+-- build_exclusive_usage_json(input_tokens, output_tokens, cache_read_tokens, cache_write_tokens)
+-- canonicalize_langfuse_model(raw_model)
+-- extract_normalized_usage(obj)
+-- extract_tool_window_ns(text_val, fallback_start_ns, fallback_end_ns)
`-- parse_iso_or_epoch_ns(raw_ts)
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
import json
import re

_AGY_GEMINI_MODEL_RE = re.compile(
    r"(?i)^((?:google(?:ai)?/)?)(gemini(?:-4)?-(?:neon|carbon|argon|hydrogen|helium))(?:-(low|medium|high|xhigh))?$"
)
_CREATED_AT_RE = re.compile(r"Created At:\s*([^\r\n]+)")
_COMPLETED_AT_RE = re.compile(r"Completed At:\s*([^\r\n]+)")


def parse_iso_or_epoch_ns(raw_ts: object) -> int:
    """Convert an ISO-8601 string or seconds/milliseconds/nanoseconds epoch number to Unix nanoseconds."""
    if isinstance(raw_ts, (int, float)) and raw_ts > 0:
        val = float(raw_ts)
        if val > 1e17:
            return int(val)
        if val > 1e14:
            return int(val * 1_000)
        return int(val * 1_000_000) if val > 1e11 else int(val * 1_000_000_000)
    if isinstance(raw_ts, str) and raw_ts.strip():
        txt = raw_ts.strip()
        if txt.isdigit():
            return parse_iso_or_epoch_ns(int(txt))
        iso_txt = txt[:-1] + "+00:00" if txt.endswith("Z") else txt
        try:
            dt = datetime.fromisoformat(iso_txt)
            return int((dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)).timestamp() * 1_000_000_000)
        except ValueError:
            return 0
    return 0


def _as_nonneg_int(val: object) -> int:
    return max(0, int(val)) if isinstance(val, (int, float)) and not isinstance(val, bool) else 0


def extract_normalized_usage(obj: Mapping[str, object]) -> tuple[str, int, int, int, int]:
    """Extract (model, exclusive_uncached_input, output, cache_read, cache_write) across Antigravity, Claude, and Codex."""
    model = next(
        (str(obj[mk]).strip() for mk in ("model", "modelId", "model_name") if isinstance(obj.get(mk), str) and str(obj[mk]).strip()),
        "",
    )
    usage_raw = obj.get("usage") if isinstance(obj.get("usage"), Mapping) else (obj.get("token_usage") if isinstance(obj.get("token_usage"), Mapping) else obj)
    usage = usage_raw if isinstance(usage_raw, Mapping) else obj
    prompt_details = usage.get("prompt_tokens_details")
    details_cached = prompt_details.get("cached_tokens") if isinstance(prompt_details, Mapping) else None

    cache_read = _as_nonneg_int(
        usage.get("cache_read_tokens")
        or usage.get("cache_read_input_tokens")
        or usage.get("cacheReadInputTokens")
        or details_cached
        or usage.get("cached_tokens")
        or 0
    )
    cache_write = _as_nonneg_int(
        usage.get("cache_creation_input_tokens")
        or usage.get("cacheCreationInputTokens")
        or usage.get("cache_write_tokens")
        or 0
    )
    if usage.get("input_tokens") is not None:
        uncached_in = _as_nonneg_int(usage.get("input_tokens"))
    elif usage.get("inputTokens") is not None:
        uncached_in = _as_nonneg_int(usage.get("inputTokens"))
    elif usage.get("prompt_tokens") is not None:
        # OpenAI / Codex prompt_tokens is inclusive of prompt_tokens_details.cached_tokens.
        uncached_in = max(0, _as_nonneg_int(usage.get("prompt_tokens")) - cache_read)
    else:
        uncached_in = 0

    out_tok = _as_nonneg_int(usage.get("output_tokens") or usage.get("completion_tokens") or usage.get("outputTokens") or 0)
    return model, uncached_in, out_tok, cache_read, cache_write


def canonicalize_langfuse_model(raw_model: str) -> tuple[str, dict[str, str]]:
    """Strip Antigravity thinking-level suffixes so Langfuse built-in Gemini 4 pricing matches while preserving thinking_level."""
    cleaned = raw_model.strip()
    if not cleaned:
        return "", {}
    m = _AGY_GEMINI_MODEL_RE.match(cleaned)
    if not m:
        return cleaned, {}
    prefix = m.group(1) or ""
    family = m.group(2).lower().replace("gemini-4-", "").replace("gemini-", "")
    base_slug = "gemini-helium" if family == "helium" else f"gemini-4-{family}"
    effort = (m.group(3) or "").lower()
    canonical = f"{prefix}{base_slug}"
    params: dict[str, str] = {}
    if effort:
        params["thinking_level"] = effort
    if canonical.lower() != cleaned.lower():
        params["raw_model"] = cleaned
    return canonical, params


def build_exclusive_usage_json(
    input_tokens: int,
    output_tokens: int,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
) -> str:
    """Serialize mutually exclusive Langfuse usage_details buckets without OTLP subtraction side effects."""
    in_v, out_v, cr_v, cw_v = max(0, input_tokens), max(0, output_tokens), max(0, cache_read_tokens), max(0, cache_write_tokens)
    if in_v == 0 and out_v == 0 and cr_v == 0 and cw_v == 0:
        return ""
    buckets: dict[str, int] = {"input": in_v, "output": out_v}
    if cr_v > 0:
        buckets["input_cached_tokens"] = cr_v
    if cw_v > 0:
        buckets["input_cache_creation"] = cw_v
    return json.dumps(buckets, separators=(",", ":"))


def extract_tool_window_ns(text_val: str, fallback_start_ns: int, fallback_end_ns: int) -> tuple[int, int]:
    """Extract Antigravity Created At / Completed At tool timestamps in Unix nanoseconds when present."""
    cm = _CREATED_AT_RE.search(text_val) if text_val else None
    em = _COMPLETED_AT_RE.search(text_val) if text_val else None
    c_ns = parse_iso_or_epoch_ns(cm.group(1)) if cm else 0
    e_ns = parse_iso_or_epoch_ns(em.group(1)) if em else 0
    start_ns = c_ns if c_ns > 0 else fallback_start_ns
    end_ns = e_ns if e_ns >= start_ns and e_ns > 0 else max(start_ns, fallback_end_ns)
    return start_ns, end_ns
