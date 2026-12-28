"""Responsibility: Classify navigation tools, factory assets, CLI outcomes, and cited rule IDs for cross-plugin ROI spans.
Public interface:
+-- classify_asset(raw_target)
+-- classify_cli_outcome(tool_name)
+-- classify_navigation(tool_name)
+-- classify_observation_type(tool_name)
+-- extract_cited_rule_ids(text)
+-- is_tool_result_transcript_line(raw_line)
`-- resolve_effective_tool(tool_name, args_val)
"""

from __future__ import annotations

from collections.abc import Mapping
import json
import re

_RAW_SCAN_TOOLS = frozenset(
    {
        "bash",
        "exec_command",
        "find",
        "find_by_name",
        "glob",
        "grep",
        "grep_search",
        "list_dir",
        "read_file",
        "rg",
        "ripgrep",
        "run_command",
        "shell",
        "view_code_item",
        "view_file",
        "view_file_outline",
    }
)
_RETRIEVER_TOOLS = frozenset(
    {
        "codegraph_explore",
        "find_by_name",
        "grep_search",
        "list_dir",
        "read_file",
        "read_resource",
        "view_code_item",
        "view_file",
        "view_file_outline",
    }
)
_RULE_ID_RE = re.compile(r"\b(?:R[1-9]\d*|(?:REPO|ARCH|SOLID|CS|GO|PY|TS|CI|SAFE)-[A-Z0-9-]+)\b")
_CLI_CMD_TOOLS = frozenset({"bash", "exec_command", "run_command", "shell"})
_KNOWN_SCRIPT_SUFFIXES: tuple[str, ...] = (
    "_cli.py",
    "_cli.mjs",
    "apm.py",
    "otel_traces.py",
    "lint_style.py",
    "validate_vault.py",
    "file_ops.py",
    "triage_files.py",
    "validate_docs.py",
    "validate_docs.mjs",
    "codegraph_mcp.py",
    "codegraph-mcp.mjs",
    "waza_runner.py",
    "harness_sync.py",
    "migrate.py",
)
_QUOTED_SCRIPT_RE = re.compile(r"""["']([^"'\r\n;&|]+?\.(?:py|mjs))["']""")
_TOKEN_SCRIPT_RE = re.compile(r"""((?:~/|/|[A-Za-z]:/)?[\w./~@+-]+?\.(?:py|mjs))\b""")


def is_tool_result_transcript_line(raw_line: str) -> bool:
    """Return True when a JSONL transcript line is a tool/retriever output record rather than a tool call or prompt."""
    if not raw_line.startswith("{"):
        return False
    try:
        doc: object = json.loads(raw_line)
    except json.JSONDecodeError:
        return False
    if not isinstance(doc, Mapping):
        return False
    rec_type = str(doc.get("type") or "").strip().upper()
    if rec_type in {"GENERIC", "TOOL_RESULT", "FUNCTION_CALL_OUTPUT"}:
        return True
    if str(doc.get("role") or "").strip().lower() == "tool":
        return True
    msg = doc.get("message")
    if isinstance(msg, Mapping):
        mc = msg.get("content")
        if isinstance(mc, list) and mc and all(isinstance(b, Mapping) and b.get("type") == "tool_result" for b in mc):
            return True
    return False


def resolve_effective_tool(tool_name: str, args_val: object) -> tuple[str, str]:
    """Unwrap lazy MCP calls (call_mcp_tool) and extract primary file or command target."""
    effective = tool_name.strip()
    target = ""
    if isinstance(args_val, Mapping):
        if effective == "call_mcp_tool" and isinstance(args_val.get("ToolName"), str):
            effective = str(args_val["ToolName"]).strip() or effective
            inner_args = args_val.get("Arguments")
            if isinstance(inner_args, Mapping):
                args_val = inner_args
        for key in ("Path", "path", "file_path", "TargetFile", "CommandLine", "command", "symbol", "query"):
            val = args_val.get(key)
            if isinstance(val, str) and val.strip():
                target = val.strip()
                break
    return effective, target


def classify_navigation(tool_name: str) -> str:
    """Classify tool navigation into ast_graph (CodeGraph), raw_scan, or other."""
    low = tool_name.strip().lower()
    if "codegraph" in low:
        return "ast_graph"
    if low in _RAW_SCAN_TOOLS:
        return "raw_scan"
    return "other"


def classify_observation_type(tool_name: str) -> str:
    """Map a tool name to Langfuse v4 retriever, agent, or tool observation type."""
    low = tool_name.strip().lower()
    if low == "invoke_subagent":
        return "agent"
    if "codegraph" in low or low in _RETRIEVER_TOOLS:
        return "retriever"
    return "tool"


def _is_known_plugin_script(candidate: str) -> bool:
    low = candidate.lower()
    return ("/skills/" in f"/{low}" and "/scripts/" in low) or low.endswith(_KNOWN_SCRIPT_SUFFIXES)


def _extract_script_from_shell_command(norm: str) -> str:
    if not any(ch in norm for ch in (" ", "\t", "\n", '"', "'", ";", "&", "|")):
        return norm
    candidates: list[str] = [str(m) for m in (*_QUOTED_SCRIPT_RE.findall(norm), *_TOKEN_SCRIPT_RE.findall(norm))]
    for cand in candidates:
        if _is_known_plugin_script(cand):
            return cand
    for cand in candidates:
        if cand.startswith(("~/", "/")) or (len(cand) > 2 and cand[1:3] == ":/"):
            return cand
    return norm


def classify_asset(raw_target: str) -> tuple[str, str]:
    """Classify an accessed path or CLI command into skill, reference, script, subagent, or workspace."""
    norm = _extract_script_from_shell_command(raw_target.strip().replace("\\", "/"))
    if not norm:
        return "", ""
    low = norm.lower()
    short_path = norm[-180:]
    if "/sub-agents/" in low or low.startswith("sub-agents/"):
        return "subagent", short_path
    if low.endswith("/skill.md") or low == "skill.md":
        return "skill", short_path
    if "/skills/" in low and "/references/" in low:
        return "reference", short_path
    if _is_known_plugin_script(low) or any(tok in low for tok in _KNOWN_SCRIPT_SUFFIXES):
        return "script", short_path
    if "/" in norm or "." in norm:
        return "workspace", short_path
    return "", ""


def classify_cli_outcome(tool_name: str, *, failed: bool) -> str:
    """Return harmful_minus or useful_plus for CLI/script command executions."""
    low = tool_name.strip().lower()
    if (
        low in _CLI_CMD_TOOLS
        or low.endswith((".py", ".mjs"))
        or low.startswith(("product-factory.build.", "product-factory.standards."))
    ):
        return "harmful_minus" if failed else "useful_plus"
    return ""


def extract_cited_rule_ids(text: str) -> tuple[str, ...]:
    """Extract sorted unique station and standard rule IDs cited in assistant output."""
    if not text:
        return ()
    found = {m.group(0) for m in _RULE_ID_RE.finditer(text)}
    return tuple(sorted(found))
