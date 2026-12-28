"""Production-minded stdlib HTTP server serving REST API + static frontend."""

from __future__ import annotations

import json
import logging
import mimetypes
import re
import signal
import sys
import threading
import time
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__
from .advanced import (
    calculus_compute,
    complex_compute,
    matrix_compute,
    number_theory_compute,
    plot_functions,
    solve_equation,
    stats_compute,
)
from .config import FRONTEND_DIR, Settings
from .engine import (
    CalculationError,
    UNIT_FACTORS,
    calculate_finance,
    convert_unit,
    evaluate_expression,
    programmer_calculate,
)
from .storage import CalculatorStore

logger = logging.getLogger("precision_calc")

mimetypes.add_type("application/javascript", ".js")
mimetypes.add_type("text/css", ".css")
mimetypes.add_type("image/svg+xml", ".svg")


class AppMetrics:
    """Thread-safe runtime telemetry for /api/health."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.started_at = time.monotonic()
        self.total_requests = 0
        self.total_evaluations = 0
        self.total_errors = 0
        self.total_latency_ms = 0.0

    def record_request(self, latency_ms: float, *, is_eval: bool = False, is_error: bool = False) -> None:
        with self._lock:
            self.total_requests += 1
            self.total_latency_ms += latency_ms
            if is_eval:
                self.total_evaluations += 1
            if is_error:
                self.total_errors += 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            avg = (self.total_latency_ms / self.total_requests) if self.total_requests else 0.0
            return {
                "uptime_seconds": round(time.monotonic() - self.started_at, 2),
                "total_requests": self.total_requests,
                "total_evaluations": self.total_evaluations,
                "total_errors": self.total_errors,
                "avg_latency_ms": round(avg, 3),
            }


class CalculatorHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        handler_cls: type[BaseHTTPRequestHandler],
        settings: Settings,
        store: CalculatorStore,
        static_dir: Path = FRONTEND_DIR,
    ) -> None:
        self.settings = settings
        self.store = store
        self.static_dir = Path(static_dir).resolve()
        self.metrics = AppMetrics()
        super().__init__(server_address, handler_cls)


class CalculatorHandler(BaseHTTPRequestHandler):
    server: CalculatorHTTPServer
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Suppress default noisy stderr logging; emit structured JSON instead.
        return

    # --- response helpers ---
    def _security_headers(self, request_id: str, elapsed_ms: float) -> None:
        self.send_header("X-Request-Id", request_id)
        self.send_header("X-Response-Time-Ms", f"{elapsed_ms:.2f}")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Access-Control-Allow-Origin", self.server.settings.cors_origin)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Request-Id")

    def _send_json(
        self,
        status: int,
        payload: dict[str, Any],
        request_id: str,
        start_time: float,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._security_headers(request_id, elapsed_ms)
        self.end_headers()
        self.wfile.write(body)
        self._emit_log(status, elapsed_ms, request_id)

    def _send_error_json(
        self,
        status: int,
        message: str,
        code: str,
        request_id: str,
        start_time: float,
    ) -> None:
        self._send_json(
            status,
            {"ok": False, "error": {"code": code, "message": message}, "request_id": request_id},
            request_id,
            start_time,
        )

    def _emit_log(self, status: int, elapsed_ms: float, request_id: str) -> None:
        logger.info(
            json.dumps(
                {
                    "method": self.command,
                    "path": self.path,
                    "status": status,
                    "latency_ms": round(elapsed_ms, 2),
                    "request_id": request_id,
                }
            )
        )

    def _read_json_body(self) -> dict[str, Any]:
        length_raw = self.headers.get("Content-Length", "0")
        try:
            length = int(length_raw)
        except ValueError as exc:
            raise CalculationError("Invalid Content-Length header.", "INVALID_HEADER") from exc
        if length < 0 or length > self.server.settings.max_body_bytes:
            raise CalculationError("Request body exceeds allowed size.", "PAYLOAD_TOO_LARGE")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CalculationError("Malformed JSON request body.", "INVALID_JSON") from exc
        if not isinstance(data, dict):
            raise CalculationError("JSON body must be an object.", "INVALID_JSON")
        return data

    # --- HTTP verbs ---
    def do_OPTIONS(self) -> None:
        request_id = self.headers.get("X-Request-Id") or uuid.uuid4().hex[:12]
        start = time.perf_counter()
        self.send_response(HTTPStatus.NO_CONTENT)
        self._security_headers(request_id, 0.0)
        self.send_header("Content-Length", "0")
        self.end_headers()
        self._emit_log(HTTPStatus.NO_CONTENT, (time.perf_counter() - start) * 1000.0, request_id)

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PUT(self) -> None:
        self._dispatch("PUT")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def _dispatch(self, method: str) -> None:
        request_id = self.headers.get("X-Request-Id") or uuid.uuid4().hex[:12]
        start = time.perf_counter()
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        is_eval = False
        is_error = False

        try:
            if path.startswith("/api/"):
                is_eval, status, payload = self._route_api(method, path, query)
                if status >= 400:
                    is_error = True
                self._send_json(status, payload, request_id, start)
            elif method == "GET":
                self._serve_static(path, request_id, start)
            else:
                is_error = True
                self._send_error_json(405, "Method not allowed.", "METHOD_NOT_ALLOWED", request_id, start)
        except CalculationError as exc:
            is_error = True
            status = 413 if exc.code == "PAYLOAD_TOO_LARGE" else 400
            self._send_error_json(status, exc.message, exc.code, request_id, start)
        except Exception:  # pragma: no cover - defensive 500 guard
            is_error = True
            logger.exception("Unhandled server error for %s %s", method, path)
            self._send_error_json(
                500,
                "An unexpected internal error occurred.",
                "INTERNAL_ERROR",
                request_id,
                start,
            )
        finally:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            self.server.metrics.record_request(elapsed_ms, is_eval=is_eval, is_error=is_error)

    def _route_api(
        self,
        method: str,
        path: str,
        query: dict[str, list[str]],
    ) -> tuple[bool, int, dict[str, Any]]:
        store = self.server.store

        # GET /api/health
        if method == "GET" and path == "/api/health":
            db_ok = False
            try:
                db_ok = store.ping()
            except Exception:
                db_ok = False
            return False, (200 if db_ok else 503), {
                "ok": db_ok,
                "service": "precision-calculator-api",
                "version": __version__,
                "database": "connected" if db_ok else "unreachable",
                "decimal_precision": self.server.settings.decimal_precision,
                "history_count": store.count_history() if db_ok else 0,
                "metrics": self.server.metrics.snapshot(),
            }

        # GET /api/units
        if method == "GET" and path == "/api/units":
            categories = {cat: list(table.keys()) for cat, table in UNIT_FACTORS.items()}
            categories["temperature"] = ["C", "F", "K"]
            return False, 200, {"ok": True, "categories": categories}

        # POST /api/evaluate
        if method == "POST" and path == "/api/evaluate":
            body = self._read_json_body()
            expr = body.get("expression", "")
            angle_mode = body.get("angle_mode", "DEG")
            precision = body.get("precision", 15)
            ans = body.get("ans", "0")
            save = bool(body.get("save_history", True))
            calc_mode = str(body.get("calc_mode", "standard"))

            res = evaluate_expression(
                expr,
                angle_mode=angle_mode,
                precision=precision,
                ans=ans,
            )
            entry = None
            if save:
                entry = store.add_history(
                    expression=res["expression"],
                    result=res["result"],
                    display=res["display"],
                    angle_mode=res["angle_mode"],
                    calc_mode=calc_mode,
                )
            return True, 200, {"ok": True, "data": res, "history_entry": entry}

        # POST /api/programmer
        if method == "POST" and path == "/api/programmer":
            body = self._read_json_body()
            res = programmer_calculate(
                value_a=str(body.get("value_a", "0")),
                base=str(body.get("base", "DEC")),
                op=str(body.get("op", "CONVERT")),
                value_b=None if body.get("value_b") is None else str(body.get("value_b")),
                word_size=int(body.get("word_size", 32)),
            )
            return True, 200, {"ok": True, "data": res}

        # POST /api/convert
        if method == "POST" and path == "/api/convert":
            body = self._read_json_body()
            res = convert_unit(
                category=str(body.get("category", "")),
                value=body.get("value", "0"),
                from_unit=str(body.get("from_unit", "")),
                to_unit=str(body.get("to_unit", "")),
            )
            return True, 200, {"ok": True, "data": res}

        # POST /api/finance
        if method == "POST" and path == "/api/finance":
            body = self._read_json_body()
            mode = str(body.get("mode", ""))
            params = body.get("params", body)
            if not isinstance(params, dict):
                raise CalculationError("Finance params must be an object.", "INVALID_JSON")
            res = calculate_finance(mode, params)
            return True, 200, {"ok": True, "data": res}

        # POST /api/advanced/plot
        if method == "POST" and path == "/api/advanced/plot":
            body = self._read_json_body()
            res = plot_functions(
                expressions=list(body.get("expressions", [])),
                x_min=float(body.get("x_min", -10)),
                x_max=float(body.get("x_max", 10)),
                samples=int(body.get("samples", 240)),
                angle_mode=str(body.get("angle_mode", "RAD")),
            )
            return True, 200, {"ok": True, "data": res}

        # POST /api/advanced/calculus
        if method == "POST" and path == "/api/advanced/calculus":
            body = self._read_json_body()
            res = calculus_compute(
                op=str(body.get("op", "derivative")),
                expression=str(body.get("expression", "")),
                x=float(body.get("x", 0)),
                a=float(body.get("a", 0)),
                b=float(body.get("b", 1)),
                angle_mode=str(body.get("angle_mode", "RAD")),
            )
            return True, 200, {"ok": True, "data": res}

        # POST /api/advanced/solve
        if method == "POST" and path == "/api/advanced/solve":
            body = self._read_json_body()
            mode = str(body.get("mode", "quadratic"))
            params = body.get("params", body)
            if not isinstance(params, dict):
                raise CalculationError("Solver params must be an object.", "INVALID_JSON")
            res = solve_equation(mode, params)
            return True, 200, {"ok": True, "data": res}

        # POST /api/advanced/matrix
        if method == "POST" and path == "/api/advanced/matrix":
            body = self._read_json_body()
            res = matrix_compute(
                op=str(body.get("op", "det")),
                matrix_a=body.get("matrix_a"),
                matrix_b=body.get("matrix_b"),
                scalar=float(body.get("scalar", 1)),
            )
            return True, 200, {"ok": True, "data": res}

        # POST /api/advanced/stats
        if method == "POST" and path == "/api/advanced/stats":
            body = self._read_json_body()
            res = stats_compute(
                str(body.get("data", "")),
                mode=str(body.get("mode", "descriptive")),
            )
            return True, 200, {"ok": True, "data": res}

        # POST /api/advanced/number-theory
        if method == "POST" and path == "/api/advanced/number-theory":
            body = self._read_json_body()
            res = number_theory_compute(body.get("n", 0), body.get("m"))
            return True, 200, {"ok": True, "data": res}

        # POST /api/advanced/complex
        if method == "POST" and path == "/api/advanced/complex":
            body = self._read_json_body()
            res = complex_compute(
                op=str(body.get("op", "add")),
                re1=float(body.get("re1", 0)),
                im1=float(body.get("im1", 0)),
                re2=float(body.get("re2", 0)),
                im2=float(body.get("im2", 0)),
                power=float(body.get("power", 2)),
            )
            return True, 200, {"ok": True, "data": res}

        # /api/history
        if path == "/api/history":
            if method == "GET":
                search = (query.get("q") or [""])[0]
                limit_raw = (query.get("limit") or ["100"])[0]
                try:
                    limit = int(limit_raw)
                except ValueError:
                    limit = 100
                items = store.list_history(search=search, limit=limit)
                return False, 200, {"ok": True, "items": items, "total": store.count_history()}
            if method == "POST":
                body = self._read_json_body()
                expr = str(body.get("expression", "")).strip()
                result = str(body.get("result", "")).strip()
                if not expr or not result:
                    raise CalculationError("expression and result are required.", "INVALID_ARGS")
                entry = store.add_history(
                    expression=expr,
                    result=result,
                    display=str(body.get("display", result)),
                    angle_mode=str(body.get("angle_mode", "DEG")),
                    calc_mode=str(body.get("calc_mode", "standard")),
                    note=str(body.get("note", ""))[:200],
                )
                return False, 201, {"ok": True, "item": entry}
            if method == "DELETE":
                keep_pinned = (query.get("keep_pinned") or ["false"])[0].lower() == "true"
                deleted = store.clear_history(keep_pinned=keep_pinned)
                return False, 200, {"ok": True, "deleted": deleted}

        # /api/history/<id> and /api/history/<id>/pin
        m_pin = re.fullmatch(r"/api/history/(\d+)/pin", path)
        if m_pin and method in ("POST", "PATCH"):
            entry_id = int(m_pin.group(1))
            body = self._read_json_body()
            pinned_arg = body.get("pinned") if "pinned" in body else None
            updated = store.toggle_pin(entry_id, pinned=None if pinned_arg is None else bool(pinned_arg))
            if not updated:
                return False, 404, {"ok": False, "error": {"code": "NOT_FOUND", "message": "History item not found."}}
            return False, 200, {"ok": True, "item": updated}

        m_item = re.fullmatch(r"/api/history/(\d+)", path)
        if m_item and method == "DELETE":
            entry_id = int(m_item.group(1))
            ok = store.delete_history_item(entry_id)
            if not ok:
                return False, 404, {"ok": False, "error": {"code": "NOT_FOUND", "message": "History item not found."}}
            return False, 200, {"ok": True, "deleted_id": entry_id}

        # /api/memory
        if path == "/api/memory":
            if method == "GET":
                return False, 200, {"ok": True, "value": store.get_memory()}
            if method in ("POST", "PUT"):
                body = self._read_json_body()
                action = str(body.get("action", "MS"))
                value = str(body.get("value", "0"))
                try:
                    new_mem = store.update_memory(action, value)
                except ValueError as exc:
                    raise CalculationError(str(exc), "INVALID_MEMORY_OP") from exc
                return False, 200, {"ok": True, "value": new_mem}
            if method == "DELETE":
                new_mem = store.update_memory("MC", "0")
                return False, 200, {"ok": True, "value": new_mem}

        # /api/preferences
        if path == "/api/preferences":
            if method == "GET":
                return False, 200, {"ok": True, "preferences": store.get_preferences()}
            if method in ("PUT", "PATCH", "POST"):
                body = self._read_json_body()
                prefs = store.update_preferences(body)
                return False, 200, {"ok": True, "preferences": prefs}

        return False, 404, {"ok": False, "error": {"code": "NOT_FOUND", "message": f"Unknown API endpoint '{path}'."}}

    def _serve_static(self, raw_path: str, request_id: str, start: float) -> None:
        rel = unquote(raw_path).lstrip("/")
        if not rel:
            rel = "index.html"
        static_root = self.server.static_dir
        target = (static_root / rel).resolve()
        # Prevent path traversal outside frontend/
        if not target.is_relative_to(static_root):
            self._send_error_json(403, "Forbidden.", "FORBIDDEN", request_id, start)
            return
        if not target.exists() or target.is_dir():
            if "." not in Path(rel).name:
                target = static_root / "index.html"
            else:
                self._send_error_json(404, "File not found.", "NOT_FOUND", request_id, start)
                return

        mime, _ = mimetypes.guess_type(str(target))
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript", "application/json"):
            content_type += "; charset=utf-8"

        data = target.read_bytes()
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self._security_headers(request_id, elapsed_ms)
        self.end_headers()
        self.wfile.write(data)


def create_server(settings: Settings | None = None, *, host: str | None = None, port: int | None = None) -> CalculatorHTTPServer:
    cfg = settings or Settings.from_env()
    bind_host = host if host is not None else cfg.host
    bind_port = port if port is not None else cfg.port
    store = CalculatorStore(cfg.db_path, history_limit=cfg.history_limit)
    return CalculatorHTTPServer((bind_host, bind_port), CalculatorHandler, cfg, store)


def main() -> None:
    cfg = Settings.from_env()
    logging.basicConfig(
        level=getattr(logging, cfg.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(message)s",
        stream=sys.stdout,
    )
    server = create_server(cfg)

    def _shutdown(signum: int, _frame: Any) -> None:
        logger.info("Received signal %s; shutting down gracefully...", signum)
        threading.Thread(target=server.shutdown, daemon=True).start()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _shutdown)
        except (ValueError, OSError):
            pass

    display_host = "localhost" if cfg.host in ("0.0.0.0", "::") else cfg.host
    url = f"http://{display_host}:{cfg.port}"
    print(f"Precision Calculator v{__version__} running at {url} (bound to {cfg.host}:{cfg.port})")
    print(f"Health endpoint: {url}/api/health | SQLite DB: {cfg.db_path}")
    try:
        server.serve_forever()
    finally:
        server.server_close()
        server.store.close()
        print("Server stopped cleanly.")


if __name__ == "__main__":
    main()
