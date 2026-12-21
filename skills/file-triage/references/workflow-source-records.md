# Workflow: Triage Source Records & Binary Attachments

> [!IMPORTANT] Scope Directive
> Routes `.eml`, `.ics`, transcripts, PDFs, and media attachments into matching Vault Folder Schema nodes while preserving native bytes unchanged.

## Steps

1. **Extract True Event or Creation Date**:
   - Read `DTSTART` from `.ics`, `Date` from `.eml`, or existing `YYYY.MM.DD-` filename prefix. Never substitute the import date as the creation date.
2. **Preserve Raw Bytes**:
   - Route to the matching schema node (`roles.calendar`, `roles.email`, `documents`, or custom `preserveRawBytes: true` node).
   - Verify destination SHA-256 equals source SHA-256 before removing any moved source file.

## Verification

- [ ] Native bytes of `.eml`, `.ics`, PDFs, and media attachments match original SHA-256 digests.
- [ ] No Markdown frontmatter was injected into binary or native RFC 5322 / iCalendar payloads.
