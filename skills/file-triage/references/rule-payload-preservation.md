# Rule: Payload Preservation & Move Safety

> [!IMPORTANT] Scope Directive
> Normative safety guarantees for raw payloads, move-by-default semantics, collision handling, and rollback journals during triage.

- **Move by Default**: Move approved items from both `roles.inbox` and external drop folders via hash-verified operations with a `.temp/` rollback journal; copy external originals only when `--copy` is explicitly requested.
- **Collision Stop**: Never overwrite an existing destination file; mark collisions `collision-hold` for user resolution.
- **Byte Immutability**: Keep `.eml`, `.ics`, PDFs, transcripts, and files routed to `preserveRawBytes: true` nodes byte-identical (`SHA-256` verified).
- **No Unaccepted Task Fabrication**: Surface candidate action items found in triaged notes without creating unaccepted `daily-tasks` `Task` records.
