"""Headless integration of a real Qt host, mobile Chromium and a DAV client."""

import os, sys, threading, tempfile, time, io, http.client
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree as ET

os.chdir(Path(__file__).resolve().parents[1])
sys.path.insert(0, os.getcwd())
from PIL import Image
import zxingcpp
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(
        NEXUS_HOME=tmp,
        NEXUS_PORT="18788",
        NEXUS_IP="127.0.0.2",
        QT_QPA_PLATFORM="offscreen",
    )
    import desktop as d
    import drive, nexus as n

    app = d.QApplication([])
    server = n.start()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    window = d.Desktop()
    window.show()

    def capture(name):
        window.refresh()
        for _ in range(8):
            app.processEvents()
        assert window.grab().save("docs/" + name + ".png")

    capture("connect")

    def storage_snapshot():
        dialog = app.activeModalWidget()
        dialog.grab().save("docs/storage.png")
        dialog.accept()

    d.QTimer.singleShot(90, storage_snapshot)
    window.storage()
    new_inbox = Path(tmp) / "selected"
    new_inbox.mkdir()
    d.change_inbox(new_inbox)
    assert n.ROOT == new_inbox
    qr = zxingcpp.read_barcode(Image.open("docs/connect.png"))
    assert qr
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.getenv("CHROME"), args=["--no-proxy-server"]
        )
        phone = b.new_page(viewport={"width": 390, "height": 844}, is_mobile=True)
        phone.set_default_timeout(10000)
        phone.goto(qr.text)
        phone.locator("#live").wait_for()
        window.refresh()
        assert window.session
        dav = drive.endpoint(n.peer)

        def request(method, path, headers={}):
            c = http.client.HTTPConnection("127.0.0.1", dav.server_port, timeout=30)
            c.request(method, path, headers=headers)
            r = c.getresponse()
            data = r.read()
            c.close()
            return r.status, data

        name = "Phone photo 01.png"
        data = Path("docs/connect.png").read_bytes()

        def send(btn, filename, blob):
            with phone.expect_file_chooser() as fc:
                phone.click("#" + btn)
            fc.value.set_files(
                dict(name=filename, buffer=blob, mimeType="application/octet-stream")
            )
            phone.locator("#list").get_by_text(filename, exact=True).wait_for()

        send("live", name, data)
        assert not list(Path(tmp).rglob("*.png"))
        route = dav.prefix + "/" + quote(name)
        status, xml = request("PROPFIND", dav.prefix, {"Depth": "1"})
        assert status == 207 and name in [e.text for e in ET.fromstring(xml).iter()]
        assert request("HEAD", route)[0] == 200
        assert request("GET", route, {"Range": "bytes=245-595"}) == (206, data[245:596])
        assert request("PUT", route)[0] == 405
        assert request("GET", "/other/" + quote(name))[0] == 404
        window.refresh()
        buf = io.BytesIO()
        d.read_file(window.rows[0], buf, lambda _: None)
        assert buf.getvalue() == data
        send("send", "Meeting notes.txt", b"Test note")
        assert next(new_inbox.rglob("Meeting notes.txt")).read_bytes() == b"Test note"
        window.add([Path("README.md")], window.session)
        phone.locator("#list").get_by_text("README.md", exact=True).wait_for()
        with phone.expect_download() as dl:
            phone.locator("#list .row").filter(has_text="README.md").locator(
                "a"
            ).click()
        assert dl.value.path().read_bytes() == Path("README.md").read_bytes()
        window.memo.setPlainText("Please save the project guide on your phone.")
        window.send_note()
        capture("workspace")
        assert len(window.rows) == 3
        window.origin.setCurrentIndex(1)
        assert len(window.rows) == 1 and window.rows[0]["live"]
        window.origin.setCurrentIndex(0)
        window.disconnect()
        assert request("GET", route)[0] == 404
        dav.shutdown()
        dav.server_close()
        b.close()
    window.close()
    server.shutdown()
    server.server_close()
    print(
        "PASS: Qt QR, mobile, live range, read-only DAV, native save, reverse transfer, disconnect"
    )
