"""Responsibility: Manifest-backed shared vaults.json envelope storage with 4-layer precedence (CLI > Project > Global > Preset).
Public interface:
+-- VaultBinding
+-- load_vaults_envelope(path)
+-- register_vaults_manifest(user_home, application_name)
+-- resolve_active_vault()
`-- save_vault_binding()
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import json
from pathlib import Path

from manage_vault.vault_schema import (
    VaultLayout,
    detect_vault_preset,
    load_preset_layout,
    parse_vault_layout,
    resolve_role_path,
)

APPLICATION_NAME = "agent-skills"
_DEFAULT_REGISTRY: dict[str, str] = {
    "otel": "./shared/otel.json",
    "models": "./shared/models.json",
    "vaults": "./shared/vaults.json",
}


@dataclass(frozen=True)
class VaultBinding:
    """Resolved Vault Scope path, active preset/layout, and source layer."""

    vault_root: Path | None
    preset: str
    layout: VaultLayout
    source: str


def _read_json(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {}
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8-sig"))
        return {str(k): v for k, v in loaded.items()} if isinstance(loaded, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def register_vaults_manifest(user_home: Path, application_name: str = APPLICATION_NAME) -> Path:
    """Register namespaceRegistry.vaults in ~/.nyssa-ai/config-manifest.json while preserving configurationDirectory."""
    resolved_home = user_home.resolve()
    nyssa_dir = resolved_home / ".nyssa-ai"
    nyssa_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = nyssa_dir / "config-manifest.json"
    manifest = _read_json(manifest_path)
    manifest.setdefault("version", 1)

    raw_reg = manifest.get("namespaceRegistry")
    reg: dict[str, str] = (
        {str(k): str(v) for k, v in raw_reg.items() if isinstance(v, str)}
        if isinstance(raw_reg, dict)
        else {}
    )
    for k, v in _DEFAULT_REGISTRY.items():
        reg.setdefault(k, v)
    manifest["namespaceRegistry"] = reg

    raw_apps = manifest.get("applications")
    apps: dict[str, object] = {str(k): v for k, v in raw_apps.items()} if isinstance(raw_apps, dict) else {}
    prev_app = apps.get(application_name)
    app_entry: dict[str, object] = {str(k): v for k, v in prev_app.items()} if isinstance(prev_app, dict) else {}
    app_entry.setdefault("configurationDirectory", str(nyssa_dir / application_name))
    app_entry.setdefault("lockTimeoutMs", 10000)
    prev_shared = app_entry.get("sharedNamespaces")
    shared_list = [str(x) for x in prev_shared] if isinstance(prev_shared, list) else []
    if "vaults" not in shared_list:
        shared_list.append("vaults")
    app_entry["sharedNamespaces"] = shared_list
    apps[application_name] = app_entry
    manifest["applications"] = apps

    manifest_path.write_bytes((json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
    vaults_rel = reg["vaults"]
    vaults_path = Path(vaults_rel)
    return vaults_path.resolve() if vaults_path.is_absolute() else (nyssa_dir / vaults_path).resolve()


def _resolve_manifest_vaults_path(base_dir: Path) -> Path:
    manifest = _read_json(base_dir / "config-manifest.json")
    raw_reg = manifest.get("namespaceRegistry")
    if isinstance(raw_reg, dict) and isinstance(raw_reg.get("vaults"), str) and raw_reg["vaults"].strip():
        cand = Path(raw_reg["vaults"].strip())
        return cand.resolve() if cand.is_absolute() else (base_dir / cand).resolve()
    shared_cand = base_dir / "shared" / "vaults.json"
    if shared_cand.is_file():
        return shared_cand.resolve()
    return (base_dir / "vaults.json").resolve()


def load_vaults_envelope(path: Path) -> tuple[str | None, dict[str, dict[str, object]]]:
    """Read defaultVaultRoot and vaults map from a NyssaAI.Configuration envelope vaults.json file."""
    doc = _read_json(path)
    if not doc:
        return None, {}
    raw_def = doc.get("defaultVaultRoot")
    default_root: str | None = None
    if isinstance(raw_def, dict) and isinstance(raw_def.get("value"), str) and raw_def["value"].strip():
        default_root = raw_def["value"].strip()
    elif isinstance(raw_def, str) and raw_def.strip():
        default_root = raw_def.strip()

    raw_vaults = doc.get("vaults")
    vaults_obj: object = raw_vaults.get("value") if isinstance(raw_vaults, dict) and "value" in raw_vaults else raw_vaults
    vaults_map: dict[str, dict[str, object]] = {}
    if isinstance(vaults_obj, dict):
        for k, v in vaults_obj.items():
            if isinstance(v, dict):
                vaults_map[str(k)] = {str(ik): iv for ik, iv in v.items()}
    return default_root, vaults_map


def _legacy_vault_root(user_home: Path, repo_root: Path | None) -> Path | None:
    roots = [r for r in (repo_root, user_home) if r is not None]
    for root in roots:
        cfg = _read_json(root.resolve() / ".nyssa-ai" / "agent-skills" / "config.json")
        if isinstance(cfg.get("vaultRoot"), str) and cfg["vaultRoot"].strip():
            return Path(cfg["vaultRoot"].strip()).expanduser().resolve()
        pv = cfg.get("paraVault")
        if isinstance(pv, dict) and isinstance(pv.get("vaultRoot"), str) and pv["vaultRoot"].strip():
            return Path(pv["vaultRoot"].strip()).expanduser().resolve()
    return None


def resolve_active_vault(
    *,
    user_home: Path,
    repo_root: Path | None = None,
    explicit_vault_root: Path | None = None,
    explicit_preset: str | None = None,
) -> VaultBinding:
    """Resolve active vault_root and VaultLayout across CLI > Project > Global > Legacy > Shipped Preset."""
    resolved_home = user_home.resolve()
    resolved_repo = repo_root.resolve() if repo_root is not None else None

    g_path = _resolve_manifest_vaults_path(resolved_home / ".nyssa-ai")
    g_def, g_map = load_vaults_envelope(g_path)
    p_def: str | None = None
    p_map: dict[str, dict[str, object]] = {}
    if resolved_repo is not None and resolved_repo != resolved_home:
        p_path = _resolve_manifest_vaults_path(resolved_repo / ".nyssa-ai")
        p_def, p_map = load_vaults_envelope(p_path)

    merged_map = {**g_map, **p_map}
    active_root: Path | None = None
    source = "preset:default"
    if explicit_vault_root is not None:
        active_root = explicit_vault_root.expanduser().resolve()
        source = "cli"
    elif p_def:
        active_root = Path(p_def).expanduser().resolve()
        source = "project:vaults.json"
    elif g_def:
        active_root = Path(g_def).expanduser().resolve()
        source = "global:vaults.json"
    else:
        legacy = _legacy_vault_root(resolved_home, resolved_repo)
        if legacy is not None:
            active_root = legacy
            source = "legacy:config.json"

    entry = merged_map.get(active_root.as_posix()) if active_root is not None else None
    if explicit_preset:
        preset = explicit_preset.strip().lower()
        layout = load_preset_layout(preset)
    elif isinstance(entry, dict) and isinstance(entry.get("customLayout"), Mapping):
        layout = parse_vault_layout(entry["customLayout"])
        preset = layout.preset
    elif isinstance(entry, dict) and isinstance(entry.get("preset"), str) and entry["preset"].strip():
        preset = entry["preset"].strip().lower()
        layout = load_preset_layout(preset)
    else:
        preset = detect_vault_preset(active_root)
        layout = load_preset_layout(preset)

    return VaultBinding(vault_root=active_root, preset=preset, layout=layout, source=source)


def save_vault_binding(
    *,
    user_home: Path,
    vault_root: Path,
    preset: str = "standard",
    custom_layout: Mapping[str, object] | None = None,
    scope: str = "global",
    repo_root: Path | None = None,
    application_name: str = APPLICATION_NAME,
) -> Path:
    """Persist vault binding and spanning-tree role paths into canonical vaults.json envelope."""
    resolved_home = user_home.resolve()
    resolved_vault = vault_root.expanduser().resolve()
    layout = parse_vault_layout(custom_layout) if custom_layout is not None else load_preset_layout(preset)
    if scope == "project" and repo_root is not None:
        target_path = (repo_root.resolve() / ".nyssa-ai" / "vaults.json").resolve()
    else:
        target_path = register_vaults_manifest(resolved_home, application_name=application_name)

    _, existing_map = load_vaults_envelope(target_path)
    roles_out = {
        role_key: resolve_role_path(layout, role_key)
        for role_key in ("inbox", "projects", "dailyPlans", "templates", "glossary", "archives")
    }
    existing_map[resolved_vault.as_posix()] = {
        "vaultRoot": resolved_vault.as_posix(),
        "preset": layout.preset,
        "roles": roles_out,
        "customLayout": dict(custom_layout) if custom_layout is not None else None,
    }
    envelope = {
        "defaultVaultRoot": {"value": resolved_vault.as_posix()},
        "vaults": {"value": existing_map, "json": True},
    }
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(envelope, indent=2) + "\n", encoding="utf-8")
    return target_path
