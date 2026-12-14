"""The owner's own 15-minute support / resistance prices, typed on the dashboard (Levels tab), with an optional screenshot of the chart.

Writes ONLY data/manual_levels.json (what ma_demo/sr.py reads), data/manual_levels/history.jsonl and the screenshots in that folder. Never talks to MT5.
Unlike closing a trade, saving is allowed from the phone: the request must come from this PC or Tailscale (checked by server.allowed), be addressed to such an address (so a made-up host name
cannot reach it) and carry the dashboard's own header (another web site cannot send it). The screenshot is kept for the owner's reference only: the bot reads the typed numbers, never the picture."""
import base64
import binascii
import ipaddress
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "data" / "manual_levels.json"
FOLDER = ROOT / "data" / "manual_levels"
HEADER, VALUE = "X-Risk-Desk", "save-levels"
MAX_LEVELS, MAX_IMAGE, MAX_BODY = 12, 5_000_000, 7_200_000
KINDS = {b"\x89PNG\r\n\x1a\n": ("png", "image/png"), b"\xff\xd8\xff": ("jpg", "image/jpeg")}


def refusal(headers, port: int) -> str:
    """"" when the request may be handled, else why not (the client address itself is checked by the server)."""
    host = headers.get("Host") or ""
    name, _, p = host.rpartition(":")
    ok = p == str(port) and (name == "localhost" or name.endswith(".ts.net"))
    if not ok and p == str(port):
        try:
            a = ipaddress.ip_address(name)
            ok = a.is_loopback or a in ipaddress.ip_network("100.64.0.0/10")
        except ValueError:
            ok = False
    if not ok:
        return "Open the dashboard by its 127.0.0.1 or Tailscale address to save levels."
    if headers.get(HEADER) != VALUE:
        return "Not a dashboard request."
    origin = headers.get("Origin")
    if origin and origin != f"http://{host}":
        return "Request from another web site refused."
    return ""


def parse(text: str) -> list[float]:
    """Numbers separated by commas, spaces or new lines, e.g. "3753, 3766 3786/3795". Raises ValueError with a message for the owner."""
    parts = [x for x in re.split(r"[\s,;/|]+", str(text).strip()) if x]
    if not parts:
        raise ValueError("Type at least one price.")
    if len(parts) > MAX_LEVELS:
        raise ValueError(f"At most {MAX_LEVELS} prices.")
    out = []
    for x in parts:
        if not re.fullmatch(r"\d{3,6}(\.\d{1,2})?", x):
            raise ValueError(f"'{x[:12]}' is not a price.")
        out.append(float(x))
    return sorted(set(out))


def current() -> dict:
    try:
        d = json.loads(FILE.read_text(encoding="utf-8"))
        datetime.fromisoformat(d["saved_utc"])
        return dict(levels=d["levels"], saved_utc=d["saved_utc"], active=bool(d["levels"]), image=bool(d.get("image")), image_name=d.get("image"), auto=[a["level"] for a in d.get("auto") or []])      # used until the next update
    except (OSError, ValueError, KeyError, TypeError):
        return dict(levels=[], saved_utc=None, active=False, image=False, image_name=None)


def picture() -> tuple[bytes, str] | None:
    """The screenshot saved with the current levels. The name comes from our own file and must look like one we made."""
    name = current()["image_name"] or ""
    if not re.fullmatch(r"\d{8}_\d{6}\.(png|jpg)", name) or not (FOLDER / name).is_file():
        return None
    return (FOLDER / name).read_bytes(), "image/png" if name.endswith("png") else "image/jpeg"


def _image(data_url) -> tuple[bytes, str] | None:
    if not data_url:
        return None
    try:
        raw = base64.b64decode(str(data_url).split(",", 1)[-1], validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("The screenshot could not be read.")
    if len(raw) > MAX_IMAGE:
        raise ValueError("The screenshot is too large.")
    for magic, (ext, _) in KINDS.items():
        if raw.startswith(magic):
            return raw, ext
    raise ValueError("The screenshot must be a PNG or JPG picture.")


def save(body: dict, price: float | None, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    FOLDER.mkdir(parents=True, exist_ok=True)
    if body.get("clear"):
        FILE.unlink(missing_ok=True)
        _history(dict(saved_utc=now.isoformat(timespec="seconds"), levels=[], cleared=True))
        return dict(ok=True, message="Your levels are removed. The bot uses its own levels again.")
    levels = parse(body.get("levels", ""))
    if price:
        far = [v for v in levels if abs(v - price) > 0.05 * price]
        if far:
            raise ValueError(f"{far[0]:g} is far from the gold price {price:,.2f}. Check the number.")
    image, name = _image(body.get("image")), current()["image_name"] if body.get("keep_image") else None
    if image:
        name = f"{now:%Y%m%d_%H%M%S}.{image[1]}"
        (FOLDER / name).write_bytes(image[0])
    record = dict(saved_utc=now.isoformat(timespec="seconds"), levels=levels, image=name, price_when_saved=price)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(record), encoding="utf-8")
    tmp.replace(FILE)                                                          # the bot never sees a half-written file
    _history(record)
    return dict(ok=True, message=f"Saved {len(levels)} level{'s' if len(levels) > 1 else ''}. Used until you change them.")


def _history(record: dict) -> None:
    with (FOLDER / "history.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def handle(headers, port: int, raw: bytes, price: float | None) -> tuple[int, dict]:
    why = refusal(headers, port)
    if why:
        return 403, dict(ok=False, message=why)
    try:
        body = json.loads(raw.decode("utf-8"))
        assert isinstance(body, dict)
    except (ValueError, AssertionError):
        return 400, dict(ok=False, message="Bad request.")
    try:
        return 200, save(body, price)
    except ValueError as e:
        return 400, dict(ok=False, message=str(e))
