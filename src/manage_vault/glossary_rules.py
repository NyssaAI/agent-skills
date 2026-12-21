"""Responsibility: Deterministic validation of the Ubiquitous Language glossary index, synonyms, and typed term relationships.
Public interface:
+-- check_glossary_structure(vault_root, findings, glossary_rel)
`-- glossary_rules()
"""

from __future__ import annotations

from pathlib import Path
import re

from manage_vault.vault_finding import VaultFinding

_FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n|\Z)", re.S)
_WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
_TRACKED_KEYS = frozenset({
    "aliases",
    "avoid-synonyms",
    "broader",
    "narrower",
    "related",
    "contrasts-with",
    "title",
})
_RELATION_KEYS = ("broader", "narrower", "related", "contrasts-with")


def _add(
    findings: list[VaultFinding],
    rule_id: str,
    severity: str,
    rel_path: str,
    message: str,
    suggestion: str = "",
) -> None:
    findings.append(VaultFinding(rule_id, severity, rel_path, message, suggestion))


def _unquote(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {"'", '"'}:
        return cleaned[1:-1].strip()
    return cleaned


def _parse_frontmatter(text: str) -> dict[str, list[str]]:
    match = _FRONTMATTER_RE.match(text)
    if match is None:
        return {}
    result: dict[str, list[str]] = {}
    current_key: str | None = None
    for raw_line in match.group(1).splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") and current_key is not None:
            item = _unquote(stripped[2:])
            if item:
                result.setdefault(current_key, []).append(item)
            continue
        if ":" not in stripped:
            current_key = None
            continue
        key, _, rest = stripped.partition(":")
        key = key.strip().lower()
        rest = rest.strip()
        if key not in _TRACKED_KEYS:
            current_key = None
            continue
        current_key = key
        if not rest:
            result.setdefault(key, [])
        elif rest.startswith("[") and rest.endswith("]"):
            inner = rest[1:-1].strip()
            items = [_unquote(part) for part in inner.split(",") if _unquote(part)] if inner else []
            result[key] = items
            current_key = None
        else:
            val = _unquote(rest)
            result[key] = [val] if val else []
            current_key = None
    return result


def _slugify(label: str) -> str:
    lowered = label.strip().lower()
    return re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")


def _extract_wikilink_target(raw: str) -> str | None:
    match = _WIKILINK_RE.search(raw)
    target = match.group(1) if match is not None else raw
    target = target.split("|", 1)[0].split("#", 1)[0].strip()
    if not target:
        return None
    if "/" in target:
        target = target.rsplit("/", 1)[-1]
    if target.lower().endswith(".md"):
        target = target[:-3]
    return target.strip().lower() or None


def _extract_glossary_md_terms(glossary_md: Path) -> set[str]:
    terms: set[str] = set()
    if not glossary_md.is_file():
        return terms
    text = glossary_md.read_text(encoding="utf-8", errors="ignore")
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            if not cells:
                continue
            first = cells[0]
            if not first or set(first) <= {"-", ":", " "} or first.lower() == "term":
                continue
            link_target = _extract_wikilink_target(first)
            if link_target:
                terms.add(link_target)
            plain = re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", lambda m: m.group(2) or m.group(1), first)
            plain = plain.strip("*` ").strip()
            if plain:
                terms.add(plain.lower())
                terms.add(_slugify(plain))
        elif stripped.startswith("## ") or stripped.startswith("### "):
            heading = stripped.lstrip("#").strip()
            if heading:
                terms.add(heading.lower())
                terms.add(_slugify(heading))
    return {t for t in terms if t}


def check_glossary_structure(
    vault_root: Path,
    findings: list[VaultFinding],
    *,
    glossary_rel: str = "3-resources/glossary",
) -> None:
    """Validate <glossary_rel>/glossary.md, synonym uniqueness, and typed term relationships."""
    clean_rel = glossary_rel.strip("/")
    glossary_dir = vault_root / clean_rel
    if not glossary_dir.is_dir():
        return

    glossary_md_rel = f"{clean_rel}/glossary.md"
    glossary_md = glossary_dir / "glossary.md"
    if not glossary_md.is_file():
        _add(
            findings,
            "missing-glossary-file",
            "error",
            glossary_md_rel,
            f"Missing mandatory Ubiquitous Language glossary index '{glossary_md_rel}'.",
            f"Create {glossary_md_rel} (or run 'init').",
        )

    glossary_table_terms = _extract_glossary_md_terms(glossary_md)
    term_files = sorted(
        path
        for path in glossary_dir.rglob("*.md")
        if path.is_file()
        and path.name != "glossary.md"
        and not path.name.startswith("00-")
        and not any(part.startswith(".") for part in path.relative_to(glossary_dir).parts)
    )

    parsed_notes: list[tuple[Path, str, dict[str, list[str]]]] = []
    known_targets: set[str] = set(glossary_table_terms)
    alias_owners: dict[str, str] = {}

    for path in term_files:
        rel_str = path.relative_to(vault_root).as_posix()
        stem = path.stem.lower()
        known_targets.add(stem)
        alias_owners.setdefault(stem, rel_str)
        meta = _parse_frontmatter(path.read_text(encoding="utf-8", errors="ignore"))
        parsed_notes.append((path, rel_str, meta))
        for title in meta.get("title", ()):
            norm_title = title.strip().lower()
            if norm_title:
                known_targets.add(norm_title)
                known_targets.add(_slugify(norm_title))

    for path, rel_str, meta in parsed_notes:
        stem = path.stem.lower()
        own_names = {stem}
        for title in meta.get("title", ()):
            if title.strip():
                own_names.add(title.strip().lower())
                own_names.add(_slugify(title))

        aliases_norm: set[str] = set()
        for alias in meta.get("aliases", ()):
            norm = alias.strip().lower()
            if not norm:
                continue
            aliases_norm.add(norm)
            known_targets.add(norm)
            owner = alias_owners.get(norm)
            if owner is not None and owner != rel_str:
                _add(
                    findings,
                    "glossary-duplicate-alias",
                    "error",
                    rel_str,
                    f"Glossary alias '{alias}' collides with '{owner}'.",
                    "Assign each alias to a single canonical term note.",
                )
            else:
                alias_owners[norm] = rel_str

        for avoid in meta.get("avoid-synonyms", ()):
            norm = avoid.strip().lower()
            if not norm:
                continue
            if norm in aliases_norm or norm in own_names:
                _add(
                    findings,
                    "glossary-synonym-conflict",
                    "error",
                    rel_str,
                    f"Term '{avoid}' appears in both avoid-synonyms and accepted aliases/canonical name.",
                    "Keep each synonym in either aliases (accepted) or avoid-synonyms (retired), not both.",
                )

    for path, rel_str, meta in parsed_notes:
        stem = path.stem.lower()
        own_ids = {stem}
        for title in meta.get("title", ()):
            if title.strip():
                own_ids.add(title.strip().lower())
                own_ids.add(_slugify(title))
        for alias in meta.get("aliases", ()):
            if alias.strip():
                own_ids.add(alias.strip().lower())

        for rel_key in _RELATION_KEYS:
            for raw_val in meta.get(rel_key, ()):
                target = _extract_wikilink_target(raw_val)
                if not target:
                    continue
                if target in own_ids:
                    _add(
                        findings,
                        "glossary-self-reference",
                        "error",
                        rel_str,
                        f"Glossary relationship '{rel_key}' references itself ('{raw_val}').",
                        f"Remove self-reference from '{rel_key}'.",
                    )
                elif target not in known_targets and _slugify(target) not in known_targets:
                    _add(
                        findings,
                        "glossary-broken-term-link",
                        "warning",
                        rel_str,
                        f"Glossary relationship '{rel_key}' target '{raw_val}' does not match any term in 3-resources/glossary/.",
                        "Create the target term note or add it to 3-resources/glossary/glossary.md.",
                    )


def glossary_rules() -> tuple[str, ...]:
    """Primary export matching module filename glossary_rules.py."""
    return (
        "missing-glossary-file",
        "glossary-duplicate-alias",
        "glossary-synonym-conflict",
        "glossary-self-reference",
        "glossary-broken-term-link",
    )
