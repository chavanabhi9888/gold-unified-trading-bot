"""The ONE action the dashboard can do: close an open demo-bot trade (close_trade.py). Everything else in the dashboard stays read-only.

Accepted only when ALL of these hold: the request comes from this PC itself (never over Tailscale or the network), it is addressed to 127.0.0.1 / localhost (so another web site cannot reach it
through a made-up name), it carries the dashboard's own header (a browser will not let another site send it), and the trade is open in one of the four demo ledgers."""
import json
import re
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BOOKS = ("demo", "gb4_demo", "ma_demo", "btc_demo")
LOCAL = ("127.0.0.1", "::1")
HEADER, VALUE = "X-Risk-Desk", "close-trade"
_busy = threading.Lock()


def refusal(client_ip: str, headers, port: int) -> str:
    """"" when the request may be handled, else why not."""
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    if client_ip not in LOCAL:
        return "Closing trades works only on the laptop that runs the bots."
    if headers.get("Host") not in hosts:
        return "Open the dashboard as http://127.0.0.1:8050 to close trades."
    if headers.get(HEADER) != VALUE:
        return "Not a dashboard request."
    origin = headers.get("Origin")
    if origin and origin not in {f"http://{h}" for h in hosts}:
        return "Request from another web site refused."
    return ""


def find_open(ticket: int, data_dir: Path = ROOT / "data") -> str | None:
    """Which demo ledger holds this OPEN ticket (read-only look)."""
    for book in BOOKS:
        db = data_dir / f"{book}_ledger.db"
        if not db.exists():
            continue
        c = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=20)
        try:
            if c.execute("SELECT 1 FROM trades WHERE ticket=? AND status!='CLOSED'", (ticket,)).fetchone():
                return book
        finally:
            c.close()
    return None


def run_close(book: str, ticket: int) -> dict:
    r = subprocess.run([sys.executable, "-I", str(HERE / "close_trade.py"), book, str(ticket)], capture_output=True, text=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return dict(ok=False, message="The close step did not answer. Check MT5.")


def handle(client_ip: str, headers, port: int, body: bytes, data_dir: Path = ROOT / "data", runner=None) -> tuple[int, dict]:
    why = refusal(client_ip, headers, port)
    if why:
        return 403, dict(ok=False, message=why)
    try:
        match = re.fullmatch(r"D(\d{1,20})", str(json.loads(body.decode("utf-8")).get("id", "")))
    except (ValueError, AttributeError):
        match = None
    if not match:
        return 400, dict(ok=False, message="Bad request.")
    ticket = int(match.group(1))
    book = find_open(ticket, data_dir)
    if book is None:
        return 409, dict(ok=False, message="This trade is not open (it may have closed already). Refresh the page.")
    if not _busy.acquire(blocking=False):
        return 409, dict(ok=False, message="Another close is still running.")
    try:
        out = (runner or run_close)(book, ticket)
    except subprocess.TimeoutExpired:
        out = dict(ok=False, message="The close took too long. Check MT5 to see whether the trade is still open.")
    finally:
        _busy.release()
    return 200, out
