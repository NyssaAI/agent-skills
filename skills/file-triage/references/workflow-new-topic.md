# Workflow: Propose a New Topic or Dated-Topic Folder

> [!IMPORTANT] Scope Directive
> Handles creation of new `topic` (`kebab-case`) or `dated-topic` (`YYYY.MM.DD-<slug>`) folders during triage under `triagePolicy.autoCreateTopicFolders`.

## Steps

1. **Check Schema Policy**:
   - If `autoCreateTopicFolders` is `"deny"`, hold the capture in `roles.inbox` and explain why.
   - If `"confirm"`, present the proposed parent node, folder name (`YYYY.MM.DD-<slug>` for `dated-topic` using true creation/event date, lowercase `kebab-case` for `topic`), and optional `indexFile` (`project-index.md`) or MOC (`moc` defaults to `true`) before creating anything.
2. **Create & Register**:
   - Create the approved folder, move the capture, and refresh the parent MOC via `manage-vault`.

## Verification

- [ ] New folder name obeys lowercase `kebab-case` (and `YYYY.MM.DD-<slug>` on `dated-topic` nodes).
- [ ] User confirmation was obtained whenever `autoCreateTopicFolders` is `"confirm"`.
