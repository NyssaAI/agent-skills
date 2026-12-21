# Guide: Triage Signals & Scoring

> [!IMPORTANT] Scope Directive
> Explains how `file-triage` reads frontmatter, file extensions, Ubiquitous Language glossary terms, and schema node metadata (`purpose`, `contentSignals`, `excludeWhen`) to score destinations across `para`, `standard`, and `custom` vaults.

`file-triage` avoids hardcoding PARA folder names by reading the active `VaultLayout` resolved from the 4-layer vaults namespace (`CLI` -> `./.nyssa-ai/vaults.json` -> `~/.nyssa-ai/shared/vaults.json` -> shipped preset). Explicit `filing-hint` frontmatter scores highest (`100`). Next, structured types (`type: daily-plan`), native extensions (`.ics` -> `roles.calendar`, `.eml` -> `roles.email`, `.pdf` -> `documents`/`resources`), explicit `contentSignals` arrays, and `purpose` keyword overlap rank static nodes in ascending spanning-tree `order`. Items scoring below the confidence threshold (`40`) are never forced into a guess and stay held per `triagePolicy.onAmbiguous`.
