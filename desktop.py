"""Native desktop host. The phone is the only browser required."""

import os, sys, time, threading, http.client, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if sys.platform == "win32" and (Path(__file__).parent / "PySide6" / "plugins").is_dir():
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(
        Path(__file__).parent / "PySide6" / "plugins" / "platforms"
    )
from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QFrame,
    QPushButton,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QFileDialog,
    QSystemTrayIcon,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QLineEdit,
    QStackedWidget,
    QDialog,
)
import nexus as n
from drive import Mount

HERE = Path(__file__).resolve().parent


def label(text, kind="body"):
    out = QLabel(text)
    out.setTextFormat(Qt.PlainText)
    out.setObjectName(kind)
    out.setWordWrap(True)
    return out


def button(text, fn, primary=False):
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    if primary:
        b.setObjectName("primary")
    b.clicked.connect(fn)
    return b


def panel(layout, weight=1):
    box = QFrame()
    box.setObjectName("panel")
    layout.addWidget(box, weight)
    col = QVBoxLayout(box)
    col.setContentsMargins(24, 24, 24, 24)
    col.setSpacing(14)
    return col


def row(parent):
    out = QHBoxLayout()
    out.setSpacing(12)
    parent.addLayout(out)
    return out


def qr(url):
    code = n.qrcode.QRCode(border=4)
    code.add_data(url)
    code.make(fit=True)
    matrix = code.get_matrix()
    m = len(matrix)
    step = 285 // m
    pix = QPixmap(step * m, step * m)
    pix.fill(Qt.white)
    painter = QPainter(pix)
    for y, line in enumerate(matrix):
        for x, on in enumerate(line):
            if on:
                painter.fillRect(x * step, y * step, step, step, QColor("#091422"))
    painter.end()
    return pix


def share(paths, session):
    added = 0
    for path in paths:
        p = Path(path)
        if not p.is_file():
            continue
        st = p.stat()
        with n.lock:
            if not session or session != n.peer or len(n.items) >= 2000:
                break
            uid = n.token()
            n.items[uid] = dict(
                id=uid,
                pc=True,
                live=False,
                ready=True,
                name=n.clean(p.name),
                direct=True,
                path=p,
                size=st.st_size,
                modified=st.st_mtime_ns,
                offset=st.st_size,
            )
            added += 1
    return added


def read_file(x, target, report):
    conn = http.client.HTTPConnection("127.0.0.1", n.port, timeout=35)
    try:
        conn.request("GET", "/get/" + x["id"], headers={"Cookie": "nx=" + n.admin})
        r = conn.getresponse()
        if r.status != 200:
            raise OSError("File unavailable")
        total = 0
        while total < x["size"]:
            chunk = r.read(min(1024**2, x["size"] - total))
            if not chunk:
                raise OSError("Phone stopped responding")
            target.write(chunk)
            total += len(chunk)
            report(total)
    finally:
        conn.close()


class Desktop(QMainWindow):
    info = Signal(str)
    photo = Signal(bytes)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("NEXUS  •  Phone workspace")
        self.setWindowIcon(QIcon(str(HERE / "nexus.ico")))
        self.setMinimumSize(940, 655)
        self.resize(1120, 740)
        self.setAcceptDrops(True)
        self.mount = Mount()
        self.workers = ThreadPoolExecutor(max_workers=1)
        self.session = self.previous = self.code = None
        self.signature = None
        self.rows = []
        self.setStyleSheet((HERE / "desktop.qss").read_text())
        base = QWidget()
        self.setCentralWidget(base)
        body = QVBoxLayout(base)
        body.setContentsMargins(34, 22, 34, 18)
        body.setSpacing(18)
        top = row(body)
        icon = QLabel()
        icon.setPixmap(self.windowIcon().pixmap(36, 36))
        top.addWidget(icon)
        top.addWidget(label("N E X U S", "brand"))
        top.addStretch()
        self.status = label("Waiting for phone", "mint")
        top.addWidget(self.status)
        top.addWidget(button("Open inbox", lambda: self.open(n.ROOT)))
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self.make_pair()
        self.make_files()
        self.notice = label(
            "Private Wi-Fi only    /    Local HTTP is unencrypted. Keep this code private.",
            "small",
        )
        body.addWidget(self.notice)
        self.info.connect(self.notice.setText)
        self.photo.connect(self.preview)
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.menu = QMenu()
        self.menu.addAction("Show NEXUS", self.restore)
        self.menu.addAction("Disconnect", self.disconnect)
        self.menu.addAction("Quit", self.close)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(
            lambda why: self.restore() if why == QSystemTrayIcon.Trigger else None
        )
        self.tray.setToolTip("NEXUS")
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
            top.addWidget(button("Hide to tray", self.hide))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(450)
        self.refresh()

    def restore(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def make_pair(self):
        page = QWidget()
        self.stack.addWidget(page)
        layout = QHBoxLayout(page)
        layout.setSpacing(28)
        left = QVBoxLayout()
        layout.addLayout(left, 6)
        left.setSpacing(14)
        left.addStretch()
        left.addWidget(label("01    /    DEVICE PAIRING", "mint"))
        left.addWidget(label("Connect your phone", "hero"))
        left.addWidget(
            label(
                "Join the same Wi-Fi or hotspot. Scan this code with your phone camera, then tap the link.",
                "intro",
            )
        )
        left.addSpacing(10)
        left.addWidget(label("PC NETWORK ADDRESS", "small"))
        self.ip = QComboBox()
        self.ip.addItems(n.ips)
        left.addWidget(self.ip)
        left.addWidget(
            label(
                "If the link won't open, select the PC address on your phone’s network."
            )
        )
        left.addStretch()
        right = panel(layout, 4)
        right.addStretch()
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignCenter)
        right.addWidget(self.image)
        self.ttl = label("", "mint")
        self.ttl.setAlignment(Qt.AlignCenter)
        right.addWidget(self.ttl)
        right.addWidget(button("Generate new code", self.disconnect))
        right.addStretch()

    def make_files(self):
        page = QWidget()
        self.stack.addWidget(page)
        layout = QHBoxLayout(page)
        layout.setSpacing(18)
        left = panel(layout, 7)
        line = row(left)
        line.addWidget(label("Shared files", "heading"))
        line.addStretch()
        line.addWidget(button("Send files", self.pick, True))
        left.addWidget(
            label(
                "Drop files here to share directly. On the phone, tap Save to download."
            )
        )
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by file name")
        left.addWidget(self.search)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["File name", "Location", "Size"])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeToContents
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setShowGrid(False)
        left.addWidget(self.table, 1)
        actions = row(left)
        for title, fn in [
            ("Save as…", self.save),
            ("Preview image", self.show_photo),
            ("Unshare", self.remove),
        ]:
            actions.addWidget(button(title, fn))
        right = panel(layout, 3)
        right.addWidget(label("PHANTOM DRIVE", "mint"))
        self.drive = label("", "heading")
        right.addWidget(self.drive)
        right.addWidget(
            label(
                "On your phone, tap Share live. Keep that tab open while reading files."
            )
        )
        self.browse = button("Open in Explorer", self.explorer)
        right.addWidget(self.browse)
        right.addWidget(label("SHARED TEXT", "mint"))
        self.memo = QPlainTextEdit()
        self.memo.setPlaceholderText("Paste a note or link…")
        right.addWidget(self.memo, 1)
        line = row(right)
        line.addWidget(
            button(
                "Copy",
                lambda: QApplication.clipboard().setText(self.memo.toPlainText()),
            )
        )
        line.addWidget(button("Share text", self.send_note, True))
        right.addWidget(button("Disconnect", self.disconnect))

    def open(self, path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def explorer(self):
        if self.mount.letter:
            self.open(self.mount.letter + "/")

    def disconnect(self):
        with n.lock:
            n.reset()
        self.refresh()

    def send_note(self):
        with n.lock:
            if self.session and self.session == n.peer:
                n.note = self.memo.toPlainText()[:8000]
                self.memo.setPlainText(n.note)
                self.info.emit("Text shared")

    def pick(self):
        session = self.session
        files, _ = QFileDialog.getOpenFileNames(self, "Share files with phone")
        self.add(files, session)

    def add(self, paths, session):
        if self.mount.letter and any(
            Path(p).drive.upper() == self.mount.letter for p in paths
        ):
            self.info.emit("Choose local files rather than the NEXUS drive.")
            return
        try:
            self.info.emit(
                f"{share(paths,session)} file(s) shared. Keep originals in place until downloaded."
            )
        except OSError as e:
            self.info.emit(str(e))

    def dragEnterEvent(self, e):
        if self.session and e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.add(
            [url.toLocalFile() for url in e.mimeData().urls() if url.isLocalFile()],
            self.session,
        )
        e.acceptProposedAction()

    def selected(self):
        i = self.table.currentRow()
        if 0 <= i < len(self.rows) and self.rows[i]["ready"]:
            return self.rows[i]
        self.info.emit("Select a completed file first.")

    def remove(self):
        x = self.selected()
        if x:
            with n.lock:
                n.items.pop(x["id"], None)
            self.refresh()

    def show_photo(self):
        x = self.selected()
        if not x:
            return
        if x["size"] > 24 * 1024**2 or Path(x["name"]).suffix.lower() not in (
            ".jpeg",
            ".jpg",
            ".png",
            ".bmp",
        ):
            self.info.emit(
                "Preview supports JPEG, PNG and BMP up to 24 MiB. Use Save as for other files."
            )
            return

        def load():
            try:
                import io

                out = io.BytesIO()
                read_file(x, out, lambda _: None)
                if x["id"] in n.items:
                    self.photo.emit(out.getvalue())
            except (OSError, http.client.HTTPException) as e:
                self.info.emit(str(e))

        threading.Thread(target=load, daemon=True).start()

    def preview(self, data):
        p = QPixmap()
        if not p.loadFromData(data):
            self.info.emit("Could not read image.")
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("NEXUS • Image preview")
        layout = QVBoxLayout(dialog)
        view = QLabel()
        view.setPixmap(p.scaled(760, 500, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(view)
        dialog.exec()

    def save(self):
        x = self.selected()
        if not x:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save a copy", str(n.ROOT / x["name"])
        )
        if not path:
            return
        if self.mount.letter and Path(path).drive.upper() == self.mount.letter:
            self.info.emit("Choose a local folder. The phone drive is read only.")
            return

        def run():
            tmp = None
            try:
                begin = time.monotonic()

                def update(count):
                    speed = count / max(0.01, time.monotonic() - begin) / 1048576
                    self.info.emit(
                        f"Saving {x['name']}    {100*count/x['size']:.0f}%    {speed:.1f} MiB/s"
                    )

                with tempfile.NamedTemporaryFile(
                    dir=Path(path).parent, delete=False
                ) as out:
                    tmp = Path(out.name)
                    read_file(x, out, update)
                tmp.replace(path)
                self.info.emit("Saved to " + path)
            except (OSError, http.client.HTTPException) as e:
                self.info.emit("Save failed • " + str(e))
            finally:
                if tmp:
                    tmp.unlink(missing_ok=True)

        threading.Thread(target=run, daemon=True).start()

    def refresh(self):
        with n.lock:
            if (n.peer and time.time() - n.last > 1800) or (
                not n.peer and time.time() >= n.expiry
            ):
                n.reset()
            session = n.peer
            code = n.invite
            files = [dict(x) for x in n.items.values()]
            text = n.note
        if self.session != session:
            self.session = session
            self.workers.submit(self.mount.change, session)
            self.stack.setCurrentIndex(int(bool(session)))
            self.memo.clear()
            self.search.clear()
            self.previous = None
            self.signature = None
            self.rows = []
            self.table.setRowCount(0)
            self.notice.setText("Private network only   /   Local HTTP is unencrypted.")
        if not session:
            self.status.setText("Waiting for phone")
            url = f"http://{self.ip.currentText()}:{n.port}/#{code}"
            if self.code != url:
                self.code = url
                self.image.setPixmap(qr(url))
            self.ttl.setText(
                f"Single use    /    {max(0,int(n.expiry-time.time()))} s left"
            )
            return
        self.status.setText(
            "Phone connected" if time.time() - n.last < 8 else "Phone idle"
        )
        self.drive.setText(self.mount.status)
        self.browse.setEnabled(bool(self.mount.letter))
        if self.previous != text and not self.memo.hasFocus():
            self.memo.setPlainText(text)
            self.previous = text
        sig = (files, self.search.text())
        if sig == self.signature:
            return
        self.signature = sig
        old = self.table.currentRow()
        uid = self.rows[old]["id"] if old >= 0 and old < len(self.rows) else None
        self.rows = [
            x for x in files if self.search.text().casefold() in x["name"].casefold()
        ]
        self.table.setRowCount(len(self.rows))
        self.table.setCurrentCell(-1, -1)
        for i, x in enumerate(self.rows):
            source = "PC" if x["pc"] else "Live phone" if x["live"] else "Inbox"
            if not x["ready"]:
                source = f"{100*x['offset']/max(1,x['size']):.0f}%"
            size = x["size"]
            value = (
                f"{size/1048576:.1f} MiB"
                if size >= 1048576
                else f"{size/1024:.1f} KiB" if size >= 1024 else f"{size} B"
            )
            for j, v in enumerate([x["name"], source, value]):
                self.table.setItem(i, j, QTableWidgetItem(v))
            if uid == x["id"]:
                self.table.selectRow(i)

    def closeEvent(self, event):
        self.timer.stop()
        self.tray.hide()
        with n.lock:
            n.reset()
        self.workers.submit(self.mount.change, None)
        self.workers.shutdown(wait=False)
        event.accept()
        QApplication.quit()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("NEXUS")
    try:
        server = n.start()
    except OSError as e:
        QMessageBox.critical(
            None,
            "NEXUS cannot start",
            "Close other NEXUS windows and check the inbox folder and port.\n" + str(e),
        )
        return 1
    threading.Thread(target=server.serve_forever, daemon=True).start()
    window = Desktop()
    window.show()
    result = app.exec()
    server.shutdown()
    server.server_close()
    return result


if __name__ == "__main__":
    sys.exit(main())
