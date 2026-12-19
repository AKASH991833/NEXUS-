"""Read-only, per-session Windows WebDAV view of phone selections."""

import os, secrets, threading, subprocess
from email.utils import formatdate
from http.server import ThreadingHTTPServer
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree as ET
from pathlib import Path
import nexus as n

DAV = "{DAV:}"
ET.register_namespace("D", "DAV:")


def listing():
    files = {}
    for x in n.items.values():
        if x["pc"] or not x["ready"]:
            continue
        name = x["name"]
        # Windows resolves these names specially. Keep the mount data-only.
        if name.lower() in ("desktop.ini", "autorun.inf") or Path(
            name
        ).suffix.lower() in (
            ".lnk",
            ".url",
            ".scf",
            ".library-ms",
            ".search-ms",
            ".exe",
            ".cmd",
            ".bat",
            ".com",
            ".pif",
            ".vbs",
            ".js",
            ".ps1",
            ".msi",
            ".hta",
            ".scr",
        ):
            continue
        if name.casefold() in files:
            count = 2
            while name.casefold() in files:
                name = f"{count}-" + x["name"]
                count += 1
        files[name.casefold()] = (name, x)
    return files


class Dav(n.Handler):
    def locate(self):
        if self.headers.get("Host") not in self.server.hosts:
            return None
        path = unquote(urlsplit(self.path).path).rstrip("/")
        with n.lock:
            if not n.peer or n.peer != self.server.session:
                return None
            if path in ("", self.server.prefix):
                return ("", None)
            if not path.startswith(self.server.prefix + "/"):
                return None
            return listing().get(path.split("/", 2)[-1].casefold())

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("DAV", "1")
        self.send_header("MS-Author-Via", "DAV")
        self.send_header("Allow", "GET, HEAD, OPTIONS, PROPFIND")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_PROPFIND(self):
        entry = self.locate()
        if not entry:
            return self.send_error(404)
        top = urlsplit(self.path).path.rstrip("/") == ""
        entries = [entry]
        if not entry[1] and not top and self.headers.get("Depth", "1") != "0":
            with n.lock:
                if self.server.session != n.peer:
                    return self.send_error(403)
                entries.extend(listing().values())
        root = ET.Element(DAV + "multistatus")
        for name, x in entries:
            r = ET.SubElement(root, DAV + "response")
            ET.SubElement(r, DAV + "href").text = (
                "/" if top else self.server.prefix + "/" + quote(name)
            )
            ps = ET.SubElement(r, DAV + "propstat")
            prop = ET.SubElement(ps, DAV + "prop")
            resource = ET.SubElement(prop, DAV + "resourcetype")
            if not x:
                ET.SubElement(resource, DAV + "collection")
            fields = {
                "displayname": name or "NEXUS Phone",
                "getlastmodified": self.server.stamp,
                "iscollection": "0" if x else "1",
                "getcontentlength": str(x["size"] if x else 0),
                "getcontenttype": (
                    "application/octet-stream" if x else "httpd/unix-directory"
                ),
                "getetag": '"' + (x["id"] if x else "phone") + '"',
            }
            for k, v in fields.items():
                ET.SubElement(prop, DAV + k).text = v
            ET.SubElement(ps, DAV + "status").text = "HTTP/1.1 200 OK"
        self.reply(
            ET.tostring(root, encoding="utf-8", xml_declaration=True),
            207,
            "application/xml; charset=utf-8",
        )

    def do_HEAD(self):
        entry = self.locate()
        if not entry:
            return self.send_error(404)
        x = entry[1]
        self.send_response(200)
        self.send_header("Content-Length", str(x["size"] if x else 0))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Last-Modified", self.server.stamp)
        self.end_headers()

    def do_GET(self):
        entry = self.locate()
        if not entry or not entry[1]:
            return self.send_error(404)
        try:
            self.stream(entry[1], False, self.server.session)
        except OSError:
            pass

    def do_POST(self):
        self.send_error(405)

    do_DELETE = do_PUT = do_MKCOL = do_MOVE = do_POST


def endpoint(session):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Dav)
    server.prefix = "/" + secrets.token_hex(16)
    server.session = session
    server.stamp = formatdate(usegmt=True)
    server.hosts = {f"{h}:{server.server_port}" for h in ("127.0.0.1", "localhost")}
    threading.Thread(target=server.serve_forever, args=(0.1,), daemon=True).start()
    return server


class Mount:
    def __init__(self):
        self.status = "Waiting for phone"
        self.letter = None
        self.mutex = threading.Lock()
        self.server = None
        self.session = None

    def change(self, session):
        with self.mutex:
            if self.server:
                self.server.shutdown()
                self.server.server_close()
                self.server = None
            if self.letter:
                try:
                    # Delete only our own mapping, never a substituted user drive.
                    if self.server_id in self.net(self.letter).stdout.lower():
                        self.net(self.letter, "/delete", "/y")
                except (OSError, subprocess.TimeoutExpired):
                    pass
                self.letter = None
            self.session = session
            if not session:
                self.status = "Waiting for phone"
                return
            if os.name != "nt":
                self.status = "Explorer requires Windows"
                return
            self.status = "Connecting to Explorer…"
            try:
                import ctypes

                mask = ctypes.windll.kernel32.GetLogicalDrives()
                letter = next(
                    (
                        c + ":"
                        for c in "MNOPQRSTUVWXYZ"
                        if not mask & (1 << (ord(c) - 65))
                    ),
                    None,
                )
                if not letter:
                    self.status = "No free drive letter"
                    return
                self.server = endpoint(session)
                self.server_id = self.server.prefix[1:]
                self.remote = (
                    rf"\\127.0.0.1@{self.server.server_port}\DavWWWRoot"
                    + self.server.prefix.replace("/", "\\")
                )
                if self.net(letter, self.remote, "/persistent:no").returncode == 0:
                    self.letter = letter
                    self.status = letter + "  •  Read only"
                    return
            except (OSError, subprocess.TimeoutExpired):
                pass
            self.status = "Drive unavailable • use Save"

    @staticmethod
    def net(*args):
        return subprocess.run(
            [
                str(Path(os.environ["SystemRoot"]) / "System32" / "net.exe"),
                "use",
                *args,
            ],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
