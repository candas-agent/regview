"""Local web server: serves the UI and the decoded register state as JSON."""

import argparse
import json
import re
import socket
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import probe, stm32f1

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
SNAPSHOT_DIR = ROOT / "snapshots"
REFERENCE_DIR = ROOT / "references"
DEMO_FILE = SNAPSHOT_DIR / "demo-rct6.json"


class App:
    """Holds the live reader (SWD or demo) and turns snapshots into decoded state."""

    def __init__(self, reader, live_meta):
        self.reader = reader
        self.live_meta = live_meta
        self.lock = threading.Lock()

    def read_live(self):
        with self.lock:
            if not hasattr(self.reader, "reconnect"):  # demo source
                return probe.take_snapshot(self.reader)
            # A lost USB link raises; a new board on the same probe answers nothing until
            # the debug port is set up again. Both cases: reconnect once and read again.
            try:
                blocks = probe.take_snapshot(self.reader)
                if any(words is not None for words in blocks.values()):
                    return blocks
            except Exception:
                pass
            self.reader.reconnect()
            return probe.take_snapshot(self.reader)

    def state(self, source, package=None):
        if source == "live":
            if self.reader is None:
                raise ValueError("no live source")
            blocks, meta = self.read_live(), dict(self.live_meta)
        else:
            blocks, meta = probe.load_snapshot(_safe_path(SNAPSHOT_DIR, source))
        package = package or meta.get("package", "LQFP64")
        meta["package"] = package
        decoded = stm32f1.decode(blocks, package=package, hse_hz=meta.get("hse_hz", 8_000_000))
        names = stm32f1.block_names()
        return {
            "meta": meta,
            "decoded": decoded,
            "raw": [{"addr": a, "name": names.get(a, "SRAM (DMA buffer)"), "words": w}
                    for a, w in sorted(blocks.items())],
        }

    def save(self, label, package):
        blocks = self.read_live()
        name = re.sub(r"[^A-Za-z0-9_.-]+", "-", label).strip("-") or "snapshot"
        path = SNAPSHOT_DIR / f"{name}.json"
        probe.save_snapshot(path, blocks, {**self.live_meta, "label": label, "package": package})
        return path.name


def _safe_path(directory, name):
    path = (directory / name).resolve()
    if path.parent != directory.resolve() or not path.is_file():
        raise ValueError(f"file not found: {name}")
    return path


def make_handler(app):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(WEB_DIR), **kwargs)

        def log_message(self, fmt, *args):
            if not self.path.startswith("/api/state"):
                super().log_message(fmt, *args)

        def end_headers(self):
            # The page files change with the code: never let the browser serve an old copy
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def send_json(self, data, status=200):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                if url.path == "/api/sources":
                    self.send_json({
                        "live": app.reader is not None,
                        "live_meta": app.live_meta,
                        "snapshots": sorted(p.name for p in SNAPSHOT_DIR.glob("*.json")),
                        "references": sorted(p.name for p in REFERENCE_DIR.glob("*.json")),
                    })
                elif url.path == "/api/state":
                    self.send_json(app.state(query.get("source", "live"), query.get("package")))
                elif url.path == "/api/reference":
                    path = _safe_path(REFERENCE_DIR, query.get("name", ""))
                    self.send_json(json.loads(path.read_text(encoding="utf-8")))
                else:
                    super().do_GET()
            except Exception as e:  # report errors to the page instead of dropping the connection
                self.send_json({"error": str(e)}, status=500)

        def do_POST(self):
            url = urlparse(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                if url.path == "/api/save":
                    name = app.save(query.get("label", "snapshot"), query.get("package", "LQFP64"))
                    self.send_json({"saved": name})
                else:
                    self.send_json({"error": "unknown"}, status=404)
            except Exception as e:
                self.send_json({"error": str(e)}, status=500)

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Shows the peripheral configuration of an STM32F1 over SWD.")
    parser.add_argument("--demo", action="store_true", help="no hardware: replay the animated demo snapshot")
    parser.add_argument("--no-probe", action="store_true", help="no live source, saved snapshots only")
    parser.add_argument("--package", default="LQFP64", choices=["LQFP64", "LQFP100"], help="chip package")
    parser.add_argument("--hse", type=float, default=8e6, help="HSE crystal frequency in Hz (default 8 MHz)")
    parser.add_argument("--probe", help="probe serial number, when several are connected")
    parser.add_argument("--swd-khz", type=int, default=1000, help="SWD frequency in kHz")
    parser.add_argument("--once", metavar="LABEL", help="read once, save snapshots/LABEL.json and exit")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1",
                        help="address to listen on; 0.0.0.0 opens the page to the local network (no password)")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    SNAPSHOT_DIR.mkdir(exist_ok=True)
    live_meta = {"package": args.package, "hse_hz": args.hse}
    if args.demo:
        reader = probe.SnapshotReader(DEMO_FILE, animate=True)
        live_meta.update(reader.meta, source="demo")
    elif args.no_probe:
        reader = None
    else:
        reader = probe.SwdReader(args.probe, args.swd_khz * 1000)
        live_meta["source"] = "SWD"

    app = App(reader, live_meta)

    if args.once:
        name = app.save(args.once, args.package)
        chip = app.state(name)["decoded"]["chip"]
        print(f"Saved: snapshots/{name}")
        print(json.dumps(chip, indent=1))
        reader.close()
        return

    server = ThreadingHTTPServer((args.host, args.port), make_handler(app))
    url = f"http://127.0.0.1:{args.port}/"
    print(f"regview: {url}  (Ctrl+C to stop)")
    if args.host != "127.0.0.1":
        # The address other computers use: the one of the interface that reaches the network
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))  # no packet is sent, this only picks the route
            print(f"From the local network: http://{s.getsockname()[0]}:{args.port}/")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if reader is not None:
            reader.close()
