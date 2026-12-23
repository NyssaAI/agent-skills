"""Responsibility: Register shared otel configuration namespace and resolve authenticated OTLP/Langfuse collector headers.
Public interface:
+-- APPLICATION_NAME
+-- CollectorConnection
+-- OtelNamespaceStatus
+-- inspect_otel_status(user_home, repo_root, env)
+-- register_otel_namespace(user_home, secrets, namespaces)
+-- resolve_collector_connection(user_home, repo_root, env)
`-- resolve_otel_secret(user_home, key, env)
"""

from __future__ import annotations

import base64
from collections.abc import Mapping
from dataclasses import dataclass
import importlib.util
import json
import os
from pathlib import Path

from telemetry.secret_cipher import derive_local_key, open_secret, seal_secret

APPLICATION_NAME = "agent-skills"
DEFAULT_SHARED_NAMESPACES: tuple[str, ...] = ("otel",)
_FORMAT_VERSION = 2


@dataclass(frozen=True)
class OtelNamespaceStatus:
    """Registration summary for shared NyssaAI.Configuration otel namespace."""

    application_name: str
    manifest_path: str
    shared_namespaces: tuple[str, ...]
    provider: str
    encrypted_keys: tuple[str, ...]


@dataclass(frozen=True)
class CollectorConnection:
    """Resolved OTLP collector endpoint and HTTP headers."""

    endpoint: str | None
    headers: dict[str, str]
    auth_source: str
    configured: bool


def register_otel_namespace(
    user_home: Path,
    secrets: Mapping[str, str] | None = None,
    namespaces: tuple[str, ...] = DEFAULT_SHARED_NAMESPACES,
) -> OtelNamespaceStatus:
    """Register agent-skills shared otel namespace and encrypt provided collector secrets."""
    resolved_home = user_home.resolve()
    nyssa_dir = resolved_home / ".nyssa-ai"
    nyssa_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = nyssa_dir / "config-manifest.json"
    manifest: dict[str, object] = {}
    if manifest_path.is_file():
        loaded: object = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            manifest = {str(k): v for k, v in loaded.items()}

    manifest.setdefault("version", 1)
    raw_reg = manifest.get("namespaceRegistry")
    reg_map: dict[str, str] = (
        {str(k): str(v) for k, v in raw_reg.items() if isinstance(v, str)}
        if isinstance(raw_reg, dict)
        else {}
    )
    for ns_name, ns_rel in (
        ("otel", "./shared/otel.json"),
        ("models", "./shared/models.json"),
        ("vaults", "./shared/vaults.json"),
    ):
        reg_map.setdefault(ns_name, ns_rel)
    manifest["namespaceRegistry"] = reg_map

    raw_apps = manifest.get("applications")
    apps_map: dict[str, object] = {str(k): v for k, v in raw_apps.items()} if isinstance(raw_apps, dict) else {}
    prev_app = apps_map.get(APPLICATION_NAME)
    app_entry: dict[str, object] = {str(k): v for k, v in prev_app.items()} if isinstance(prev_app, dict) else {}
    app_entry.setdefault("configurationDirectory", str(nyssa_dir / APPLICATION_NAME))
    app_entry.setdefault("lockTimeoutMs", 10000)
    prev_shared = app_entry.get("sharedNamespaces")
    prev_list = prev_shared if isinstance(prev_shared, list) else []
    merged_shared = list(dict.fromkeys([*(str(x) for x in prev_list), *namespaces, "vaults"]))
    app_entry["sharedNamespaces"] = merged_shared
    app_entry["formatVersion"] = _FORMAT_VERSION
    apps_map[APPLICATION_NAME] = app_entry
    manifest["applications"] = apps_map
    manifest_path.write_bytes((json.dumps(manifest, indent=2) + "\n").encode("utf-8"))

    provider_used = "aes256gcm" if importlib.util.find_spec("cryptography") is not None else "stdlib-hmac-v2"
    encrypted_keys: list[str] = []
    if secrets:
        key_bytes = derive_local_key(resolved_home)
        ns_file = nyssa_dir / APPLICATION_NAME / "otel.json"
        ns_file.parent.mkdir(parents=True, exist_ok=True)
        values_map: dict[str, str] = {}
        for sec_key, sec_val in secrets.items():
            sealed_tok, provider_used = seal_secret(key_bytes, sec_val, "otel", sec_key)
            values_map[sec_key] = sealed_tok
            encrypted_keys.append(f"otel.{sec_key}")
        doc: dict[str, object] = {
            "formatVersion": _FORMAT_VERSION,
            "provider": provider_used,
            "values": values_map,
        }
        ns_file.write_bytes((json.dumps(doc, indent=2) + "\n").encode("utf-8"))

    return OtelNamespaceStatus(
        application_name=APPLICATION_NAME,
        manifest_path=str(manifest_path),
        shared_namespaces=namespaces,
        provider=provider_used,
        encrypted_keys=tuple(sorted(encrypted_keys)),
    )


def resolve_otel_secret(
    user_home: Path,
    key: str,
    env: Mapping[str, str] | None = None,
) -> str | None:
    """Resolve an otel secret from environment override or encrypted namespace store."""
    active_env = env if env is not None else os.environ
    env_name = f"OTEL_{key}".upper().replace("-", "_")
    if env_name in active_env and active_env[env_name].strip():
        return active_env[env_name].strip()
    resolved_home = user_home.resolve()
    for app_dir, key_name in (
        (APPLICATION_NAME, ".agent-skills-local-key"),
        ("product-factory", ".product-factory-local-key"),
    ):
        ns_file = resolved_home / ".nyssa-ai" / app_dir / "otel.json"
        if not ns_file.is_file():
            continue
        loaded: object = json.loads(ns_file.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            continue
        values = loaded.get("values")
        if not isinstance(values, dict):
            continue
        raw_val = values.get(key)
        if not isinstance(raw_val, str) or not raw_val.strip():
            continue
        key_path = resolved_home / ".nyssa-ai" / key_name
        key_bytes = key_path.read_bytes() if key_path.is_file() else derive_local_key(resolved_home)
        opened = open_secret(key_bytes, raw_val, "otel", key)
        if opened is not None:
            return opened
    return None


def _parse_header_list(raw_headers: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for pair in raw_headers.split(","):
        item = pair.strip()
        if "=" not in item:
            continue
        h_key, h_val = item.split("=", 1)
        if h_key.strip() and h_val.strip():
            parsed[h_key.strip()] = h_val.strip()
    return parsed


def _layered_config_endpoint(user_home: Path, repo_root: Path | None) -> str | None:
    roots = [user_home.resolve() / ".nyssa-ai"]
    if repo_root is not None and repo_root.resolve() != user_home.resolve():
        roots.append(repo_root.resolve() / ".nyssa-ai")
    endpoint: str | None = None
    for root in roots:
        cfg_file = root / APPLICATION_NAME / "config.json"
        if not cfg_file.is_file():
            continue
        try:
            loaded: object = json.loads(cfg_file.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(loaded, dict):
            tel = loaded.get("telemetry")
            if isinstance(tel, dict):
                if isinstance(tel.get("endpoint"), str) and tel["endpoint"].strip():
                    endpoint = tel["endpoint"].strip()
                elif tel.get("enabled") is True:
                    lf = tel.get("langfuse")
                    ot = tel.get("otlp")
                    if isinstance(lf, dict) and lf.get("enabled") is not False and isinstance(lf.get("baseUrl"), str) and lf["baseUrl"].strip():
                        endpoint = f"{lf['baseUrl'].strip().rstrip('/')}/api/public/otel/v1/traces"
                    elif isinstance(ot, dict) and ot.get("enabled") is not False and isinstance(ot.get("endpoint"), str) and ot["endpoint"].strip():
                        endpoint = ot["endpoint"].strip()
    return endpoint


def resolve_collector_connection(
    user_home: Path,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> CollectorConnection:
    """Resolve OTLP endpoint and authenticated headers across env, config.json, and encrypted otel store."""
    active_env = env if env is not None else os.environ
    headers: dict[str, str] = {"Content-Type": "application/json"}
    auth_source = "none"

    endpoint: str | None = None
    for env_ep in ("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "OTEL_EXPORTER_OTLP_ENDPOINT"):
        val = active_env.get(env_ep, "").strip()
        if val:
            endpoint = val
            break
    if endpoint is None:
        lf_base = (active_env.get("LANGFUSE_BASE_URL") or active_env.get("LANGFUSE_HOST") or "").strip().rstrip("/")
        if lf_base:
            endpoint = f"{lf_base}/api/public/otel/v1/traces"
    if endpoint is None:
        endpoint = _layered_config_endpoint(user_home, repo_root)
    if endpoint is None:
        endpoint = resolve_otel_secret(user_home, "endpoint", env=active_env)

    raw_otlp_hdrs = active_env.get("OTEL_EXPORTER_OTLP_HEADERS", "").strip()
    if raw_otlp_hdrs:
        headers.update(_parse_header_list(raw_otlp_hdrs))
        auth_source = "env:OTEL_EXPORTER_OTLP_HEADERS"
    else:
        lf_pk = active_env.get("LANGFUSE_PUBLIC_KEY", "").strip()
        lf_sk = active_env.get("LANGFUSE_SECRET_KEY", "").strip()
        if lf_pk and lf_sk:
            token = base64.b64encode(f"{lf_pk}:{lf_sk}".encode("utf-8")).decode("ascii")
            headers["Authorization"] = f"Basic {token}"
            auth_source = "env:LANGFUSE_BASIC_AUTH"
        else:
            stored_hdrs = resolve_otel_secret(user_home, "headers", env=active_env)
            stored_auth = resolve_otel_secret(user_home, "authorization", env=active_env)
            stored_pk = resolve_otel_secret(user_home, "langfuse_public_key", env=active_env)
            stored_sk = resolve_otel_secret(user_home, "langfuse_secret_key", env=active_env)
            if stored_hdrs:
                headers.update(_parse_header_list(stored_hdrs))
                auth_source = "nyssa-ai:otel.headers"
            elif stored_auth:
                headers["Authorization"] = stored_auth
                auth_source = "nyssa-ai:otel.authorization"
            elif stored_pk and stored_sk:
                token = base64.b64encode(f"{stored_pk}:{stored_sk}".encode("utf-8")).decode("ascii")
                headers["Authorization"] = f"Basic {token}"
                auth_source = "nyssa-ai:otel.langfuse_basic_auth"

    return CollectorConnection(
        endpoint=endpoint,
        headers=headers,
        auth_source=auth_source,
        configured=bool(endpoint),
    )


def inspect_otel_status(
    user_home: Path,
    repo_root: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Return masked OTLP collector status without exposing secret header values."""
    conn = resolve_collector_connection(user_home, repo_root=repo_root, env=env)
    manifest_path = user_home.resolve() / ".nyssa-ai" / "config-manifest.json"
    registered = False
    if manifest_path.is_file():
        try:
            loaded: object = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("applications"), dict):
                registered = APPLICATION_NAME in loaded["applications"]
        except (OSError, json.JSONDecodeError):
            registered = False
    return {
        "configured": conn.configured,
        "endpoint": conn.endpoint,
        "header_names": sorted(conn.headers.keys()),
        "auth_source": conn.auth_source,
        "manifest_registered": registered,
    }
