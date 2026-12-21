---
id: F-03.04
group: "03"
status: completed
---

# F-03.04 Import Source Record Snapshots with Immutable Native Payloads

## Summary

Place `.eml`, `.ics`, and meeting transcript `Source Record` snapshots into canonical `2-areas/` folders without altering native bytes, timestamps, or protocol identifiers.

## User Need

Users capturing external emails, calendar invitations, and meeting transcripts as durable vault evidence need companion summaries linked to untouched native records rather than rewritten payloads that destroy provenance.

## Conceptual Context

- [C-05: PARA Vault Lifecycle Aligned to Structured Work Records](../../concepts/c-05-manage-vault-lifecycle-and-work-record-alignment.md): Files `.eml`, `.ics`, and meeting transcripts into `2-areas/` without mutating native payloads or headers.

## Use Cases

None yet.

## Scope

- Import external communication, calendar, and meeting snapshots into canonical `2-areas/` subdirectories: `2-areas/email/YYYY.MM.DD/`, `2-areas/calendar/we-YYYY.MM.DD/`, and `2-areas/meetings/YYYY.MM.DD-<slug>/`.
- Keep native `.eml`, `.ics`, and `-transcript.<ext>` payloads byte-identical, preserving `Message-ID`, `UID`, `SEQUENCE`, `DTSTAMP`, and original timestamps unchanged.
- Author companion Markdown summaries (`YYYY.MM.DD-email-summary.md`, `we-YYYY.MM.DD-calendar-summary.md`, `YYYY.MM.DD-<slug>-notes.md`) linking to the preserved `Source Record` files without applying `write-like-me` voice rewrites to raw payloads or quotes.
- Surface candidate follow-ups or action items in summary notes without creating unapproved `daily-tasks` `Task` files automatically.

## Out of Scope

- Acting as a live two-way IMAP, Exchange, or Google Calendar sync daemon.

## Inputs

- Source `.eml`, `.ics`, or transcript files (or `0-inbox/` captures) and target `vault_root`.

## Outputs

- Immutable `Source Record` files stored at canonical `2-areas/` paths alongside linked companion summary notes.

## Acceptance

- Imported `.eml`, `.ics`, and transcript files match their original source SHA-256 digests and protocol identifiers (`Message-ID`, `UID`, `SEQUENCE`, `DTSTAMP`) byte-for-byte.
- Directory and companion Markdown filenames conform to `validate_vault.py` naming rules (`email/YYYY.MM.DD/`, `calendar/we-YYYY.MM.DD/`, `meetings/YYYY.MM.DD-<slug>/`).
- Zero unapproved `Task` files are created inside `1-projects/` during record import.

## Dependencies

- `F-00.01`
- `F-02.01`
