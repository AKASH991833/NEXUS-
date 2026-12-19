"""End-to-end smoke test. Requires Chromium, playwright, pillow and zxing-cpp."""

import os, sys, tempfile, subprocess, io, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image
import zxingcpp


def wait_for(page, expr):
    for _ in range(100):
        if page.evaluate(expr):
            return
        page.wait_for_timeout(100)
    raise AssertionError(page.locator("body").inner_text())


os.chdir(Path(__file__).resolve().parents[1])
with tempfile.TemporaryDirectory() as temp, sync_playwright() as p:
    proc = subprocess.Popen(
        [sys.executable, "nexus.py"],
        stdout=subprocess.PIPE,
        text=True,
        env=dict(
            os.environ,
            NEXUS_IP="127.0.0.2",
            NEXUS_HOME=temp,
            NEXUS_HEADLESS="1",
            NEXUS_PORT="18787",
        ),
    )
    try:
        url = proc.stdout.readline().split()[-1]
        browser = p.chromium.launch(
            executable_path=os.getenv("CHROME"), args=["--no-proxy-server"]
        )
        host = browser.new_page(viewport={"width": 1320, "height": 850})
        phone = browser.new_page(
            viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
        )
        for page in (host, phone):
            page.set_default_timeout(9000)
            page.on("pageerror", lambda e: print(e))
        host.goto(url)
        wait_for(host, 'document.querySelector("#qr").naturalWidth>0')
        host.screenshot(path="docs/pair.png")
        qr = zxingcpp.read_barcode(
            Image.open(io.BytesIO(host.locator("#qr").screenshot()))
        )
        assert qr
        phone.goto(qr.text)
        phone.locator("#send").wait_for()
        host.locator("#send").wait_for()
        again = browser.new_page()
        again.goto(qr.text)
        again.get_by_text("Invalid or expired code").wait_for()
        print("QR decoded, joined and replay denied")

        def send(page, name, data, live=False):
            with page.expect_file_chooser() as fc:
                page.click("#live" if live else "#send")
            fc.value.set_files(
                dict(name=name, mimeType="application/octet-stream", buffer=data)
            )
            page.get_by_text(name, exact=True).first.wait_for()
            page.locator("#list").get_by_text(name, exact=True).first.wait_for()

        img = Path("docs/pair.png").read_bytes()
        send(phone, "Workspace.png", img, True)
        host.get_by_text("Workspace.png").wait_for()
        assert not list(Path(temp).rglob("*.png"))
        host.click("text=Preview")
        wait_for(host, 'document.querySelector("#media img").naturalWidth>0')
        host.click("#close")
        data = os.urandom(9 * 1024**2)
        send(phone, "Camera roll.zip", data)
        assert next(Path(temp).rglob("*.zip")).read_bytes() == data
        send(host, "Project notes.txt", b"Offline workspace")
        phone.get_by_text("Project notes.txt").wait_for()
        with phone.expect_download() as saved:
            phone.locator("#list .row").filter(has_text="Project notes").locator(
                "a"
            ).click()
        assert saved.value.path().read_bytes() == b"Offline workspace"
        phone.fill("#msg", "Camera files are ready. Please check the preview.")
        phone.click("#share")
        wait_for(host, 'document.querySelector("#msg").value.includes("Camera")')
        phone.locator("#msg").blur()
        host.screenshot(path="docs/desktop.png", full_page=True)
        phone.screenshot(path="docs/mobile.png", full_page=True)
        href = (
            host.locator(".row")
            .filter(has_text="Workspace.png")
            .locator("a")
            .get_attribute("href")
        )
        resp = host.request.get(
            url.split("#")[0].rstrip("/") + href, headers={"Range": "bytes=3-18"}
        )
        assert resp.status == 206 and resp.body() == img[3:19]
        send(phone, "empty.txt", b"")
        assert next(Path(temp).rglob("empty.txt")).stat().st_size == 0
        send(phone, "empty.txt", b"next")
        wait_for(phone, 'document.querySelectorAll("#list .row").length===5')
        assert sorted(f.stat().st_size for f in Path(temp).rglob("empty.txt")) == [0, 4]
        host.click("#end")
        phone.get_by_text("Scan a fresh QR code").wait_for()
        print(
            "Live preview, range, 9 MiB upload, reverse download, notes and revocation passed"
        )
    finally:
        proc.terminate()
        proc.wait()
