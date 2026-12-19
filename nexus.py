"""NEXUS private LAN workspace. Python 3.10+."""

import zlib, hashlib
import shutil, io, json, os, re, secrets, socket, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import quote, urlsplit
import qrcode
from qrcode.image.svg import SvgPathImage

WEB = Path(__file__).resolve().parent / "web"
ROOT = Path(os.getenv("NEXUS_HOME", Path.home() / "Nexus Inbox"))
CHUNK = 4 * 1024**2
lock = threading.RLock()
token = lambda: secrets.token_urlsafe(24)
admin = token()
items, jobs = {}, {}
note = ""
peer = None
last = 0


def reset():
    global peer, invite, expiry, note
    peer, invite, expiry, note = None, token(), time.time() + 180, ""
    for job in jobs.values():
        job["event"].set()
    jobs.clear()
    for item in items.values():
        if not item["ready"] and not item.get("persistent"):
            try:
                item["path"].unlink(missing_ok=True)
            except OSError:
                pass
    items.clear()


def clean(name):
    name = re.sub(r'[\x00-\x1f<>:"/\\|?*\u202a-\u202e]', "_", name)[:110].strip(" .")
    return (
        "_" + name
        if re.match(r"^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", name, re.I)
        else name or "file"
    )


def span(header, size):
    if not header:
        return 0, size
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
    if not m or not any(m.groups()):
        raise ValueError
    a, b = m.groups()
    start = int(a) if a else max(0, size - int(b))
    end = min(size, int(b) + 1) if a and b else size
    if start >= end:
        raise ValueError
    return start, end


def addresses():
    result = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 80))
            result.append(s.getsockname()[0])
        except OSError:
            pass
    try:
        result.extend(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return list(dict.fromkeys(a for a in result if not a.startswith("127."))) or [
        "127.0.0.1"
    ]


reset()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, obj, status=200, mime="application/json", cookie=None):
        data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        if cookie:
            self.send_header(
                "Set-Cookie", "nx=" + cookie + "; HttpOnly; SameSite=Strict; Path=/"
            )
        self.end_headers()
        self.wfile.write(data)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
        )
        super().end_headers()

    def do_GET(self):
        self.route(False)

    def do_POST(self):
        self.route(True)

    def route(self, post):
        global peer, last, note
        self.connection.settimeout(35)
        path = urlsplit(self.path).path
        host = self.headers.get("Host", "")
        local = self.client_address[0] == "127.0.0.1" and host == f"127.0.0.1:{port}"
        if host not in allowed:
            return self.reply("Unknown host", 403)
        if not post and path in ("/", "/app.js", "/style.css"):
            name, mime = {
                "/": ("index.html", "text/html"),
                "/app.js": ("app.js", "text/javascript"),
                "/style.css": ("style.css", "text/css"),
            }[path]
            return self.reply((WEB / name).read_bytes(), 200, mime + "; charset=utf-8")
        try:
            data = b""
            if post:
                if (
                    self.headers.get("Origin") != "http://" + host
                    or self.headers.get("X-Nexus") != "1"
                ):
                    return self.reply("Origin denied", 403)
                n = int(self.headers.get("Content-Length", "0"))
                if not 0 <= n <= CHUNK:
                    return self.reply("Request too large", 413)
                data = self.rfile.read(n)
                if len(data) != n:
                    return
            params = (
                json.loads(data) if post and path not in ("/block", "/answer") else {}
            )
            if not isinstance(params, dict):
                raise ValueError
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            key = cookies["nx"].value if "nx" in cookies else ""
            with lock:
                if peer and time.time() - last > 1800:
                    reset()
                if post and path == "/join":
                    code = params["code"]
                    if local and code == admin:
                        return self.reply({}, cookie=admin)
                    if (
                        not local
                        and not peer
                        and code == invite
                        and time.time() < expiry
                    ):
                        peer, last = token(), time.time()
                        return self.reply({}, cookie=peer)
                    return self.reply("Invalid or expired code", 403)
                pc = local and key == admin
                if not pc and (not peer or key != peer):
                    return self.reply("Scan a fresh QR code", 401)
                if not pc:
                    last = time.time()
                if post:
                    return self.change(pc, path, params, data)
                if path == "/state":
                    if not peer and time.time() >= expiry:
                        reset()
                    visible = [
                        {
                            k: v
                            for k, v in x.items()
                            if k
                            not in (
                                "path",
                                "busy",
                                "persistent",
                                "modified",
                                "started",
                            )
                        }
                        for x in items.values()
                        if x["ready"] or x["pc"] == pc
                    ]
                    return self.reply(
                        dict(
                            free=shutil.disk_usage(ROOT).free,
                            pc=pc,
                            paired=bool(peer),
                            online=time.time() - last < 8 and bool(peer),
                            files=visible,
                            note=note,
                            ips=ips if pc else [],
                            port=port,
                            ttl=int(expiry - time.time()),
                            qr=invite if pc and not peer else None,
                            jobs=(
                                []
                                if pc
                                else [
                                    j["request"]
                                    for j in jobs.values()
                                    if not j["event"].is_set()
                                ]
                            ),
                        )
                    )
                if path.startswith("/qr/") and pc and not peer:
                    ip = path.split("/")[-1]
                    if ip not in ips:
                        raise ValueError
                    out = io.BytesIO()
                    qrcode.make(
                        f"http://{ip}:{port}/#{invite}", image_factory=SvgPathImage
                    ).save(out)
                    return self.reply(out.getvalue(), 200, "image/svg+xml")
                x = items.get(path.split("/")[-1])
                if len(jobs) >= 12:
                    return self.reply("Busy", 429)
                if (
                    not x
                    or not x["ready"]
                    or not path.startswith(("/get/", "/view/"))
                    or (x["live"] and not pc)
                ):
                    return self.reply("Unavailable", 404)
            if x.get("direct") and (
                not x["path"].is_file() or x["path"].stat().st_mtime_ns != x["modified"]
            ):
                return self.reply("Source changed. Share it again.", 409)
            self.stream(x, path.startswith("/view/"), key)
        except (KeyError, TypeError, ValueError, UnicodeError):
            self.reply("Invalid request", 400)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        except OSError:
            self.reply("Check disk space and folder permissions", 507)

    def change(self, pc, path, p, data):
        global note
        if path == "/end":
            reset()
            return self.reply({})
        if not peer:
            return self.reply("Pair first", 409)
        if path == "/note":
            note = str(p["text"])[:8000]
            return self.reply({})
        if path == "/new":
            size = int(p["size"])
            live = bool(p.get("live")) and not pc
            if size < 0 or len(items) >= 2000:
                raise ValueError
            name = clean(str(p["name"]))
            uid = token()
            # The browser holds a private, random resume ticket. An item ID
            # is valid only in this session and cannot recover another upload.
            ticket = p.get("ticket")
            persistent = not pc and not live and bool(p.get("recover"))
            if persistent and not (
                isinstance(ticket, str) and re.fullmatch(r"[0-9a-f]{48}", ticket)
            ):
                ticket = secrets.token_hex(24)
            dest = ROOT / ("." + uid + ".part")
            cached = 0
            if persistent:
                key = hashlib.sha256(
                    json.dumps([ticket, name, size]).encode()
                ).hexdigest()
                dest = ROOT / (".nexus-" + key + ".part")
                if dest.is_symlink():
                    raise ValueError
                if dest.exists():
                    cached = dest.stat().st_size
                    if cached > size:
                        raise ValueError
            if not live:
                if size - cached > shutil.disk_usage(ROOT).free - 128 * 1024**2:
                    return self.reply("Insufficient PC disk space", 507)
                if persistent:
                    for old, record in list(items.items()):
                        if record["path"] == dest and not record["ready"]:
                            del items[old]
                dest.touch(exist_ok=persistent)
            items[uid] = dict(
                id=uid,
                name=name,
                size=size,
                pc=pc,
                live=live,
                ready=live,
                offset=0,
                path=dest,
                persistent=persistent,
                started=time.monotonic(),
                received=0,
            )
            return self.reply(
                {"id": uid, "cached": cached, "ticket": ticket if persistent else None}
            )
        uid = self.headers.get("X-Id") or p.get("id")
        if path == "/answer" and not pc:
            j = jobs.get(uid)
            if not j or len(data) != j["request"]["length"]:
                raise ValueError
            j["data"] = data
            j["event"].set()
            return self.reply({})
        x = items.get(uid)
        if not x or (pc != x["pc"] and not pc):
            return self.reply("File unavailable", 404)
        if path == "/remove":
            if not x["ready"]:
                x["path"].unlink(missing_ok=True)
            del items[uid]
            return self.reply({})
        if path in ("/block", "/reuse") and pc == x["pc"] and not x["live"]:
            if x["ready"] or int(self.headers["X-Offset"]) != x["offset"]:
                return self.reply({"offset": x["offset"], "ready": x["ready"]})
            remaining = x["size"] - x["offset"]
            length = min(CHUNK, remaining)
            if path == "/reuse":
                if not x["persistent"] or not length:
                    raise ValueError
                with x["path"].open("rb") as f:
                    f.seek(x["offset"])
                    block = f.read(length)
                if len(block) != length or zlib.crc32(block) != p["crc"]:
                    return self.reply({"offset": x["offset"], "ready": False})
            else:
                if len(data) != length:
                    raise ValueError
                if "X-CRC32" in self.headers and zlib.crc32(data) != int(
                    self.headers["X-CRC32"]
                ):
                    return self.reply("Checksum mismatch", 422)
                with x["path"].open("r+b") as f:
                    f.seek(x["offset"])
                    f.write(data)
                x["received"] += length
            next_offset = x["offset"] + length
            if next_offset == x["size"]:
                # A unique directory prevents filename collisions and overwrites.
                folder = x["path"].parent / uid[:12]
                folder.mkdir(exist_ok=True)
                target = folder / x["name"]
                x["path"].replace(target)
                x.update(path=target, ready=True)
            x["offset"] = next_offset
            return self.reply({"offset": x["offset"], "ready": x["ready"]})
        return self.reply("Unknown action", 404)

    def stream(self, x, preview, key):
        size = x["size"]
        hdr = self.headers.get("Range")
        try:
            start, end = span(hdr, size)
        except ValueError:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        types = {
            "mp4": "video/mp4",
            "webm": "video/webm",
            "mp3": "audio/mpeg",
            "wav": "audio/wav",
            "png": "image/png",
            "jpg": "image/jpeg",
            "jpeg": "image/jpeg",
            "webp": "image/webp",
        }
        mime = types.get(x["name"].split(".")[-1].lower()) if preview else None
        self.send_response(206 if hdr else 200)
        self.send_header("Accept-Ranges", "bytes")
        if hdr:
            self.send_header("Content-Range", f"bytes {start}-{end-1}/{size}")
        self.send_header("Content-Length", str(end - start))
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header(
            "Content-Disposition",
            ("inline" if mime else "attachment")
            + "; filename*=UTF-8''"
            + quote(x["name"]),
        )
        self.end_headers()
        f = None if x["live"] else x["path"].open("rb")
        try:
            if f:
                f.seek(start)
            while start < end:
                length = min(CHUNK, end - start)
                with lock:
                    if items.get(x["id"]) is not x or key not in (admin, peer):
                        return
                    if not f:
                        jid = token()
                        job = jobs[jid] = dict(
                            event=threading.Event(),
                            request=dict(
                                id=jid, file=x["id"], start=start, length=length
                            ),
                        )
                if f:
                    block = f.read(length)
                else:
                    job["event"].wait(25)
                    with lock:
                        jobs.pop(jid, None)
                    block = job.get("data")
                if not block:
                    return
                with lock:
                    if items.get(x["id"]) is not x or key not in (admin, peer):
                        return
                self.wfile.write(block)
                start += len(block)
        finally:
            if f:
                f.close()


def start():
    global ips, port, allowed, server
    ROOT.mkdir(parents=True, exist_ok=True)
    ips = [os.environ["NEXUS_IP"]] if os.getenv("NEXUS_IP") else addresses()
    port = int(os.getenv("NEXUS_PORT", "8787"))
    allowed = {f"{ip}:{port}" for ip in ips + ["127.0.0.1"]}
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    return server


if __name__ == "__main__":
    start()
    url = f"http://127.0.0.1:{port}/#{admin}"
    print("Open on this PC only:", url, "\nFolder:", ROOT, flush=True)
    if not os.getenv("NEXUS_HEADLESS"):
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
        with lock:
            reset()
