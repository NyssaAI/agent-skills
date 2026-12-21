# Rule: Spanning-Tree Schema Matching

> [!IMPORTANT] Scope Directive
> Normative scoring and precedence rules for evaluating candidate destination nodes across any `vault-schema.schema.json` layout.

- **Precedence**: Honor explicit user destination first, then frontmatter `filing-hint` / `filing-destination`, then spanning-tree traversal from `parentId: null` to children in ascending `order`.
- **Single Working Home**: Every triaged item gets exactly one active home (`conventions.singleWorkingHome: true`); never create `inbox/archive/` shadow duplicates.
- **Exclusions & Ambiguity**: Skip any node whose `excludeWhen` triggers match; never route uncertain items into `roles.archives`; apply `triagePolicy.onAmbiguous` (`hold-in-inbox` or `ask-user`).
- **Vault Boundary**: Never read or write `.nyssa-ai/` files inside `vault_root`.
