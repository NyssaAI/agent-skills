"""Responsibility: Spanning-tree Vault Folder Schema loader, O(N) tree validator, and preset/role path resolver.
Public interface:
+-- VaultConventions
+-- VaultFolderNode
+-- VaultLayout
+-- VaultTriagePolicy
+-- detect_vault_preset(vault_root)
+-- effective_moc_enabled(node)
+-- load_preset_layout(preset)
+-- parse_vault_layout(raw)
+-- resolve_node_path(layout, node_id)
+-- resolve_role_path(layout, role_name)
`-- validate_spanning_tree(layout)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import json
from pathlib import Path
import re

_ASSETS_DIR = Path(__file__).resolve().parents[2] / "skills" / "manage-vault" / "assets"
_KEBAB_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_VALID_NODE_KINDS = frozenset({"static", "dated-topic", "topic", "date-bucket"})


@dataclass(frozen=True)
class VaultConventions:
    """Universal naming and scratch invariants for a Vault Scope directory."""

    folder_case: str = "kebab-case"
    time_bound_folder_pattern: str = "YYYY.MM.DD-<slug>"
    non_kebab_diagnostic: str = "warn-and-offer-fix"
    single_working_home: bool = True
    ignored_dot_dirs: tuple[str, ...] = (".temp", ".git", ".obsidian", ".trash")


@dataclass(frozen=True)
class VaultTriagePolicy:
    """Ambiguity handling and dynamic topic creation policy for vault triage."""

    on_ambiguous: str = "hold-in-inbox"
    auto_create_topic_folders: str = "confirm"


@dataclass(frozen=True)
class VaultFolderNode:
    """Single vertex in the rooted spanning tree describing a vault folder hierarchy."""

    id: str
    parent_id: str | None
    node_kind: str
    order: int
    segment: str | None = None
    segment_pattern: str | None = None
    required: bool = False
    moc: bool | None = None
    allow_l1_split: bool = True
    index_file: str | None = None
    file_naming_pattern: str | None = None
    purpose: str = ""
    content_signals: tuple[str, ...] = ()
    exclude_when: tuple[str, ...] = ()
    preserve_raw_bytes: bool = False


@dataclass(frozen=True)
class VaultLayout:
    """Complete declarative spanning-tree layout for a Vault Scope directory."""

    schema_version: int
    preset: str
    conventions: VaultConventions
    roles: Mapping[str, str | None]
    triage_policy: VaultTriagePolicy
    folders: tuple[VaultFolderNode, ...]


def effective_moc_enabled(node: VaultFolderNode) -> bool:
    """Resolve effective MOC policy: omitted moc defaults True on static/topic nodes without indexFile."""
    if node.moc is not None:
        return node.moc
    if node.index_file:
        return False
    return node.node_kind in {"static", "topic"}


def parse_vault_layout(raw: Mapping[str, object]) -> VaultLayout:
    """Parse a JSON mapping into an immutable VaultLayout."""
    conv_raw = raw.get("conventions")
    conv_map = conv_raw if isinstance(conv_raw, Mapping) else {}
    ignored_raw = conv_map.get("ignoredDotDirs")
    ignored = (
        tuple(str(x) for x in ignored_raw if isinstance(x, str) and x.strip())
        if isinstance(ignored_raw, list)
        else (".temp", ".git", ".obsidian", ".trash")
    )
    conventions = VaultConventions(
        folder_case=str(conv_map.get("folderCase") or "kebab-case"),
        time_bound_folder_pattern=str(conv_map.get("timeBoundFolderPattern") or "YYYY.MM.DD-<slug>"),
        non_kebab_diagnostic=str(conv_map.get("nonKebabDiagnostic") or "warn-and-offer-fix"),
        single_working_home=bool(conv_map.get("singleWorkingHome", True)),
        ignored_dot_dirs=ignored,
    )
    triage_raw = raw.get("triagePolicy")
    triage_map = triage_raw if isinstance(triage_raw, Mapping) else {}
    triage_policy = VaultTriagePolicy(
        on_ambiguous=str(triage_map.get("onAmbiguous") or "hold-in-inbox"),
        auto_create_topic_folders=str(triage_map.get("autoCreateTopicFolders") or "confirm"),
    )
    roles_raw = raw.get("roles")
    roles: dict[str, str | None] = {}
    if isinstance(roles_raw, Mapping):
        for k, v in roles_raw.items():
            roles[str(k)] = str(v).strip() if isinstance(v, str) and v.strip() else None

    nodes: list[VaultFolderNode] = []
    folders_raw = raw.get("folders")
    if isinstance(folders_raw, list):
        for item in folders_raw:
            if not isinstance(item, Mapping):
                continue
            raw_moc = item.get("moc")
            moc_val = raw_moc if isinstance(raw_moc, bool) else None
            sig_raw = item.get("contentSignals")
            exc_raw = item.get("excludeWhen")
            nodes.append(
                VaultFolderNode(
                    id=str(item.get("id") or "").strip(),
                    parent_id=str(item["parentId"]).strip() if isinstance(item.get("parentId"), str) and item["parentId"].strip() else None,
                    node_kind=str(item.get("nodeKind") or "static").strip(),
                    order=int(item.get("order", 0)) if isinstance(item.get("order", 0), int) else 0,
                    segment=str(item["segment"]).strip() if isinstance(item.get("segment"), str) and item["segment"].strip() else None,
                    segment_pattern=str(item["segmentPattern"]).strip() if isinstance(item.get("segmentPattern"), str) and item["segmentPattern"].strip() else None,
                    required=bool(item.get("required", False)),
                    moc=moc_val,
                    allow_l1_split=bool(item.get("allowL1Split", True)),
                    index_file=str(item["indexFile"]).strip() if isinstance(item.get("indexFile"), str) and item["indexFile"].strip() else None,
                    file_naming_pattern=str(item["fileNamingPattern"]).strip() if isinstance(item.get("fileNamingPattern"), str) and item["fileNamingPattern"].strip() else None,
                    purpose=str(item.get("purpose") or ""),
                    content_signals=tuple(str(x) for x in sig_raw if isinstance(x, str)) if isinstance(sig_raw, list) else (),
                    exclude_when=tuple(str(x) for x in exc_raw if isinstance(x, str)) if isinstance(exc_raw, list) else (),
                    preserve_raw_bytes=bool(item.get("preserveRawBytes", False)),
                )
            )

    raw_ver = raw.get("schemaVersion", 1)
    schema_ver = int(raw_ver) if isinstance(raw_ver, int) else 1
    return VaultLayout(
        schema_version=schema_ver,
        preset=str(raw.get("preset") or "custom"),
        conventions=conventions,
        roles=roles,
        triage_policy=triage_policy,
        folders=tuple(nodes),
    )


def validate_spanning_tree(layout: VaultLayout) -> tuple[str, ...]:
    """Validate rooted spanning-tree invariants in O(N): unique IDs, valid parentId, zero cycles, unique static siblings."""
    errors: list[str] = []
    by_id: dict[str, VaultFolderNode] = {}
    for node in layout.folders:
        if not node.id or not _KEBAB_RE.fullmatch(node.id):
            errors.append(f"Invalid folder node id '{node.id}'; must be lowercase kebab-case.")
            continue
        if node.id in by_id:
            errors.append(f"Duplicate folder node id '{node.id}'.")
            continue
        if node.node_kind not in _VALID_NODE_KINDS:
            errors.append(f"Node '{node.id}' has unsupported nodeKind '{node.node_kind}'.")
        if node.node_kind == "static":
            if not node.segment or not _KEBAB_RE.fullmatch(node.segment):
                errors.append(f"Static node '{node.id}' requires lowercase kebab-case segment.")
        elif not node.segment_pattern:
            errors.append(f"Dynamic node '{node.id}' ({node.node_kind}) requires segmentPattern.")
        if node.moc is True and node.index_file:
            errors.append(f"Node '{node.id}' sets both moc=true and indexFile='{node.index_file}'.")
        by_id[node.id] = node

    siblings: set[tuple[str | None, str]] = set()
    for node in by_id.values():
        if node.parent_id is not None and node.parent_id not in by_id:
            errors.append(f"Orphan node '{node.id}' references missing parentId '{node.parent_id}'.")
        if node.node_kind == "static" and node.segment:
            key = (node.parent_id, node.segment)
            if key in siblings:
                errors.append(f"Duplicate static sibling segment '{node.segment}' under parent '{node.parent_id}'.")
            siblings.add(key)

    for node_id in by_id:
        seen: set[str] = set()
        curr: str | None = node_id
        while curr is not None:
            if curr in seen:
                errors.append(f"Cycle detected in spanning tree involving node '{curr}'.")
                break
            seen.add(curr)
            parent_node = by_id.get(curr)
            curr = parent_node.parent_id if parent_node is not None else None

    for role_name, target_id in layout.roles.items():
        if target_id is not None and target_id not in by_id:
            errors.append(f"Role '{role_name}' references missing folder node id '{target_id}'.")
    return tuple(errors)


def resolve_node_path(layout: VaultLayout, node_id: str) -> str | None:
    """Compute vault-relative POSIX path for a static folder node by walking parentId to null."""
    by_id = {n.id: n for n in layout.folders}
    parts: list[str] = []
    seen: set[str] = set()
    curr: str | None = node_id
    while curr is not None:
        if curr in seen or curr not in by_id:
            return None
        seen.add(curr)
        node = by_id[curr]
        if not node.segment:
            return None
        parts.append(node.segment)
        curr = node.parent_id
    return "/".join(reversed(parts)) if parts else None


def resolve_role_path(layout: VaultLayout, role_name: str) -> str | None:
    """Resolve a logical role name (inbox, projects, dailyPlans, templates, glossary, archives) to its relative path."""
    target_id = layout.roles.get(role_name)
    if not target_id:
        return None
    return resolve_node_path(layout, target_id)


def load_preset_layout(preset: str = "para") -> VaultLayout:
    """Load a shipped base VaultLayout preset ('para' or 'standard') from plugin assets."""
    clean = preset.strip().lower()
    filename = "preset-standard.json" if clean == "standard" else "preset-para.json"
    asset_path = _ASSETS_DIR / filename
    raw: object = json.loads(asset_path.read_text(encoding="utf-8"))
    assert isinstance(raw, Mapping)
    return parse_vault_layout(raw)


def detect_vault_preset(vault_root: Path | None) -> str:
    """Auto-detect whether an existing vault_root uses 'para' or 'standard' layout."""
    if vault_root is None or not vault_root.is_dir():
        return "standard"
    if any((vault_root / d).is_dir() for d in ("1-projects", "2-areas", "3-resources", "0-inbox", "4-archives")):
        return "para"
    return "standard"
