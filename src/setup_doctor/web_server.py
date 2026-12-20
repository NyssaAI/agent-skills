"""Responsibility: Loopback-only (127.0.0.1) HTTP server and CSRF-guarded JSON API powering the 3-tab Local Web Console.
Public interface:
+-- WebConsoleHandle
+-- run_web_console()
`-- start_web_console_server()
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
import webbrowser

from package_manager.hook_toggles import build_hooks_viewmodel
from package_manager.skill_toggles import build_skills_viewmodel, set_all_skills_enabled, set_skill_enabled
from setup_doctor.directory_picker import list_local_directories, pick_local_directory
from setup_doctor.doctor_dashboard import build_doctor_viewmodel, repair_host_drift
from setup_doctor.setup_wizard import apply_setup_plan, build_setup_plan
from setup_doctor.web_hooks_api import dispatch_hooks_post
from setup_doctor.web_script import build_web_console_html
from telemetry.capture_rules import configure_capture_rules
from telemetry.host_hooks import (
    SUPPORTED_TELEMETRY_HOSTS,
    apply_host_telemetry_hooks,
    preview_host_telemetry_hooks,
)
from telemetry.langfuse_companion import install_or_sync_langfuse_skills, prune_duplicate_langfuse_projections
from telemetry.transcript_backfill import (
    export_historical_transcripts,
    validate_store_connectivity,
)


@dataclass(frozen=True)
class WebConsoleHandle:
    """Running background loopback Web Console handle."""

    host: str
    port: int
    base_url: str
    csrf_token: str
    server: ThreadingHTTPServer
    thread: threading.Thread

    def close(self) -> None:
        """Shut down the background HTTP server cleanly."""
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def _as_str_list(value: object, fallback: tuple[str, ...]) -> list[str]:
    if isinstance(value, list):
        return [str(x) for x in value if str(x).strip()]
    return list(fallback)


def _build_combined_state(
    *,
    user_home: Path,
    repo_root: Path,
    vault_root: Path | None,
    runtime_root: Path | None,
) -> dict[str, object]:
    from telemetry.telemetry_tui import build_telemetry_viewmodel

    return {
        "skills": build_skills_viewmodel(user_home=user_home, repo_root=repo_root),
        "hooks": build_hooks_viewmodel(user_home=user_home, repo_root=repo_root),
        "doctor": build_doctor_viewmodel(repo_root=repo_root, user_home=user_home, vault_root=vault_root),
        "setup": build_setup_plan(user_home=user_home, repo_root=repo_root, vault_root=vault_root),
        "telemetry": build_telemetry_viewmodel(user_home=user_home, runtime_root=runtime_root, repo_root=repo_root),
    }


def _dispatch_post(
    path: str,
    payload: dict[str, object],
    *,
    user_home: Path,
    repo_root: Path,
    runtime_root: Path | None,
    shutdown_cb: threading.Event,
    directory_picker: Callable[[str | None], str | None] | None = None,
    langfuse_skill_source: str = "github:langfuse/skills",
) -> tuple[int, dict[str, object]]:
    from telemetry.telemetry_tui import configure_telemetry_sink

    if path == "/api/shutdown":
        shutdown_cb.set()
        return 200, {"passed": True}
    if path.startswith("/api/hooks/"):
        return dispatch_hooks_post(path, payload, user_home=user_home, repo_root=repo_root)

    if path == "/api/skills/toggle":
        enabled_flag = bool(payload.get("enabled", True))
        if payload.get("all") is True:
            return 200, set_all_skills_enabled(user_home=user_home, enabled=enabled_flag, repo_root=repo_root)
        return 200, set_skill_enabled(user_home=user_home, skill_name=str(payload.get("skill") or ""), enabled=enabled_flag, repo_root=repo_root)

    if path == "/api/pick-directory":
        init_raw = payload.get("initial_dir")
        init_dir = str(init_raw).strip() if isinstance(init_raw, str) and str(init_raw).strip() else None
        if directory_picker is not None:
            chosen = directory_picker(init_dir)
            return 200, {"passed": True, "cancelled": not bool(chosen), "path": chosen, "fallback_modal": False}
        return 200, pick_local_directory(init_dir)

    if path == "/api/list-directories":
        p_raw = payload.get("path")
        p_str = str(p_raw).strip() if isinstance(p_raw, str) and str(p_raw).strip() else None
        return 200, list_local_directories(p_str)

    if path == "/api/doctor/repair":
        raw_host = payload.get("host")
        target_host = None if raw_host in {None, "", "all"} else str(raw_host)
        return 200, repair_host_drift(repo_root=repo_root, user_home=user_home, host=target_host)

    if path == "/api/setup/apply":
        v_raw = payload.get("vault_root")
        v_path = Path(str(v_raw)).expanduser().resolve() if isinstance(v_raw, str) and v_raw.strip() else None
        hosts = _as_str_list(payload.get("selected_hosts"), ("antigravity", "claude-code", "codex", "cursor"))
        res = apply_setup_plan(
            user_home=user_home,
            repo_root=repo_root,
            vault_root=v_path,
            voice_scope=str(payload.get("voice_scope") or "global"),
            selected_hosts=hosts,
            install_scope=str(payload.get("install_scope") or "global"),
            telemetry_enabled=bool(payload.get("telemetry_enabled", False)),
        )
        return 200, res

    if path == "/api/telemetry/configure-rules":
        return 200, configure_capture_rules(
            user_home=user_home,
            when=str(payload.get("when") or "plugin-used"),
            watch_plugins=_as_str_list(payload.get("watch_plugins"), ()),
            watch_skills=_as_str_list(payload.get("watch_skills"), ()),
            exclude_paths=_as_str_list(payload.get("exclude_paths"), ()),
            capture_detail=str(payload.get("capture_detail") or "debug"),
        )

    if path == "/api/telemetry/configure-sink":
        res = configure_telemetry_sink(
            user_home=user_home,
            sink=str(payload.get("sink") or "langfuse"),
            url=str(payload["url"]) if isinstance(payload.get("url"), str) and str(payload["url"]).strip() else None,
            public_key=str(payload["public_key"]) if isinstance(payload.get("public_key"), str) and str(payload["public_key"]).strip() else None,
            secret_key=str(payload["secret_key"]) if isinstance(payload.get("secret_key"), str) and str(payload["secret_key"]).strip() else None,
            api_key=str(payload["api_key"]) if isinstance(payload.get("api_key"), str) and str(payload["api_key"]).strip() else None,
            env_block=str(payload["env_block"]) if isinstance(payload.get("env_block"), str) and str(payload["env_block"]).strip() else None,
            enable_mcp=bool(payload.get("enable_mcp", True)),
            enable_docs_mcp=bool(payload.get("enable_docs_mcp", True)),
            mcp_toolsets=str(payload.get("mcp_toolsets") or "") if "mcp_toolsets" in payload else None,
        )
        return 200, res

    if path == "/api/telemetry/install-langfuse-skill":
        if payload.get("dedupe_only") is True:
            return 200, prune_duplicate_langfuse_projections(user_home=user_home, repo_root=repo_root)
        hosts = _as_str_list(payload.get("hosts"), ("antigravity", "claude-code", "codex", "cursor"))
        return 200, install_or_sync_langfuse_skills(
            user_home=user_home,
            repo_root=repo_root,
            hosts=hosts,
            langfuse_skill_source=langfuse_skill_source,
        )

    if path == "/api/telemetry/validate":
        return 200, validate_store_connectivity(user_home=user_home, repo_root=repo_root)

    if path == "/api/telemetry/hooks":
        exporter = repo_root / "hooks" / "otel-turn-exporter.py"
        if not exporter.is_file():
            exporter = user_home / ".gemini" / "config" / "plugins" / "agent-skills" / "hooks" / "otel-turn-exporter.py"
        hosts = _as_str_list(payload.get("hosts"), SUPPORTED_TELEMETRY_HOSTS)
        if payload.get("action") == "diff":
            return 200, preview_host_telemetry_hooks(user_home=user_home, hosts=hosts, exporter_script=exporter)
        return 200, apply_host_telemetry_hooks(user_home=user_home, hosts=hosts, exporter_script=exporter)

    if path == "/api/telemetry/export":
        raw_match = payload.get("only_matching")
        match_opt = bool(raw_match) if isinstance(raw_match, bool) else None
        raw_sample = payload.get("sample_limit")
        sample_opt = int(raw_sample) if isinstance(raw_sample, int) and raw_sample > 0 else None
        return 200, export_historical_transcripts(
            user_home=user_home,
            runtime_root=runtime_root,
            repo_root=repo_root,
            only_matching=match_opt,
            sample_limit=sample_opt,
        )

    return 404, {"passed": False, "error": f"Unknown API route '{path}'."}


def start_web_console_server(
    *,
    user_home: Path,
    repo_root: Path,
    vault_root: Path | None = None,
    runtime_root: Path | None = None,
    catalog_path: Path | None = None,
    initial_tab: str = "skills",
    port: int = 0,
    shutdown_event: threading.Event | None = None,
    directory_picker: Callable[[str | None], str | None] | None = None,
    langfuse_skill_source: str = "github:langfuse/skills",
) -> WebConsoleHandle:
    """Start the loopback-only ThreadingHTTPServer in a daemon thread and return its handle."""
    resolved_home = user_home.resolve()
    resolved_repo = repo_root.resolve()
    csrf_token = secrets.token_urlsafe(24)
    stop_evt = shutdown_event or threading.Event()
    html_bytes = build_web_console_html(csrf_token=csrf_token, initial_tab=initial_tab).encode("utf-8")

    class _ConsoleHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            _ = (format, args)

        def _check_loopback_host(self) -> bool:
            host_hdr = (self.headers.get("Host") or "").split(":", 1)[0].strip().lower()
            return host_hdr in {"127.0.0.1", "localhost", ""}

        def _send_json(self, status: int, body: dict[str, object]) -> None:
            raw = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            if not self._check_loopback_host():
                self._send_json(403, {"passed": False, "error": "Forbidden Host header."})
                return
            route = self.path.split("?", 1)[0]
            if route in {"/", "/index.html"}:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(html_bytes)))
                self.end_headers()
                self.wfile.write(html_bytes)
                return
            if route == "/api/state":
                state = _build_combined_state(
                    user_home=resolved_home,
                    repo_root=resolved_repo,
                    vault_root=vault_root,
                    runtime_root=runtime_root,
                )
                self._send_json(200, state)
                return
            self._send_json(404, {"passed": False, "error": "Not found."})

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length") or "0")
            raw_body = self.rfile.read(min(length, 1_048_576)).decode("utf-8", errors="ignore") if length > 0 else "{}"
            if not self._check_loopback_host():
                self._send_json(403, {"passed": False, "error": "Forbidden Host header."})
                return
            provided = self.headers.get("X-Nyssa-Token") or ""
            if not provided or not secrets.compare_digest(provided, csrf_token):
                self._send_json(403, {"passed": False, "error": "Invalid or missing X-Nyssa-Token CSRF header."})
                return
            try:
                parsed: object = json.loads(raw_body) if raw_body.strip() else {}
            except json.JSONDecodeError:
                self._send_json(400, {"passed": False, "error": "Malformed JSON request body."})
                return
            body_dict = {str(k): v for k, v in parsed.items()} if isinstance(parsed, dict) else {}
            code, resp = _dispatch_post(
                self.path.split("?", 1)[0],
                body_dict,
                user_home=resolved_home,
                repo_root=resolved_repo,
                runtime_root=runtime_root,
                shutdown_cb=stop_evt,
                directory_picker=directory_picker,
                langfuse_skill_source=langfuse_skill_source,
            )
            self._send_json(code, resp)

    httpd = ThreadingHTTPServer(("127.0.0.1", port), _ConsoleHandler)
    actual_port = int(httpd.server_address[1])
    base_url = f"http://127.0.0.1:{actual_port}"
    thread = threading.Thread(target=httpd.serve_forever, name="nyssa-web-console", daemon=True)
    thread.start()
    return WebConsoleHandle(
        host="127.0.0.1",
        port=actual_port,
        base_url=base_url,
        csrf_token=csrf_token,
        server=httpd,
        thread=thread,
    )


def run_web_console(
    *,
    user_home: Path,
    repo_root: Path,
    vault_root: Path | None = None,
    runtime_root: Path | None = None,
    catalog_path: Path | None = None,
    initial_tab: str = "skills",
    port: int = 0,
    open_browser: bool = True,
) -> int:
    """Launch the local loopback Web Console, open the default browser, and wait until stopped."""
    stop_evt = threading.Event()
    handle = start_web_console_server(
        user_home=user_home,
        repo_root=repo_root,
        vault_root=vault_root,
        runtime_root=runtime_root,
        catalog_path=catalog_path,
        initial_tab=initial_tab,
        port=port,
        shutdown_event=stop_evt,
    )
    target_url = f"{handle.base_url}/#{initial_tab}"
    print(f"NyssaAI Agent Skills Web Console running at: {target_url}")
    print("Press Ctrl+C (or click 'Stop Web Server' in the browser) to exit.")
    if open_browser:
        webbrowser.open(target_url)
    try:
        while not stop_evt.wait(timeout=0.4):
            pass
    except KeyboardInterrupt:
        pass
    finally:
        handle.close()
    return 0
