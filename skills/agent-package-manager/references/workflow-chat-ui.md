# Workflow: Interactive Chat UI Configurator and Platform-Aware Web UI Handoff

> [!IMPORTANT] Scope Directive
> Governs the conversational **Chat UI** configurator for `Skills`, `Home & Doctor`, `Guided Setup`, and `Telemetry & Stores`, including automatic platform selection (**Linux defaults to Chat UI and offers Web UI**; Windows and macOS offer both Web UI and Chat UI). Does NOT own authoring or publishing catalog packages (see [workflow-publish-package.md](workflow-publish-package.md)).

## Procedure

1. **Detect Platform & Select Default UI (`apm.py chat --json`)**:
   - Run `python "<skill-dir>/scripts/apm.py" chat --json` (or omit `--json` to render the ready-to-display Markdown Chat UI dashboard).
   - Inspect `ui_mode.is_linux` and `ui_mode.default_ui`:
     - **Linux (`is_linux: true`, `default_ui: "chat"`)**: Start in the **Chat UI** by presenting the 4-section configuration summary and numbered action choices in chat, and offer the **Web UI** alongside it (*"Running on Linux, so I opened the Chat UI here by default. Reply `open web UI` anytime if you prefer the Local Web Console on `127.0.0.1`."*).
     - **Windows / macOS (`is_linux: false`, `default_ui: "web"`)**: If the user did not specify `"in chat"` or `"web"`, offer both choices up front (using interactive multiple-choice `ask_question` tools where available): **(1) Open Local Web Console (`127.0.0.1`)** or **(2) Configure here in Chat UI**.

2. **Drive the 4 Chat UI Screens in Chat**:
   - **Screen 1 (`Skills` Toggles)**: Present the numbered skill rows (`[ON]` / `[OFF]`, package version, companion rules, and startup token budget). When the user picks skills to toggle, run `python "<skill-dir>/scripts/apm.py" skills disable <name> --json` or `skills enable <name> --json` and show the updated token savings.
   - **Screen 2 (`Home & Doctor`)**: Present `Global`, `Project`, and `Vault` scope status plus the installed host matrix. To repair drifted hosts, confirm with the user and run `python "<skill-dir>/scripts/apm.py" doctor --repair <host|all> --json`.
   - **Screen 3 (`Guided Setup`)**: Walk through Default PARA Vault path (`--vault-root`), configuration scope (`--install-scope global|project`), Writing Voice Profile (`--voice-scope global|baseline`), target coding hosts (`--hosts ...`), and telemetry opt-in (`--enable-telemetry` / `--disable-telemetry`). Preview planned changes first (`apm.py setup ... --json`), then apply in one transaction after confirmation (`apm.py setup ... --apply --json`).
   - **Screen 4 (`Telemetry & Stores`)**: Accept pasted Langfuse `.env` snippets or store keys, seal them with AES-256-GCM via `otel_traces.py configure-sink --from-stdin --json`, install the official Langfuse companion skills via Microsoft `apm` (`apm install -g langfuse/skills --skill langfuse --skill migrate-to-langfuse` or `otel_traces.py install-skills --json`), preview/apply host hooks (`otel_traces.py hooks diff|apply --json`), and test live HTTP 2xx connectivity (`otel_traces.py validate --json`).

3. **Launch Web UI on Request (Including Headless Linux)**:
   - Whenever the user asks for the Web UI, run `python "<skill-dir>/scripts/apm.py" web` (as a background daemon). On headless Linux without `DISPLAY` or `WAYLAND_DISPLAY`, `apm.py web` skips `xdg-open` and prints the loopback `http://127.0.0.1:<port>/#skills` URL for local browser or SSH port-forwarded access.

## Verification

- [ ] On Linux, setup defaults to the interactive **Chat UI** without attempting to spawn an unprompted GUI browser, while explicitly offering the **Web UI** option.
- [ ] Every Guided Setup, Skill Toggle, Doctor repair, and Telemetry mutation previews or confirms changes and leaves `scripts/apm.py verify --json` at `"passed": true` (`0` drift).
- [ ] Switching between Chat UI and Web UI preserves identical state in `~/.nyssa-ai/agent-skills/config.json` and `~/.nyssa-ai/packages/lock.json`.
