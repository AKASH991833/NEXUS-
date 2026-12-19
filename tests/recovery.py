"""Interrupt an upload, restart the server, modify one block and count retransmission."""

import os, sys, subprocess, tempfile, filecmp
from pathlib import Path
from playwright.sync_api import sync_playwright

os.chdir(Path(__file__).resolve().parents[1])
MiB = 1024**2
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    folder = Path(tmp)
    source = folder / "recording.bin"
    with source.open("wb") as f:
        for _ in range(65):
            f.write(os.urandom(MiB))
    inbox = folder / "inbox"
    browser = p.chromium.launch(
        executable_path=os.getenv("CHROME"), args=["--no-proxy-server"]
    )
    context = browser.new_context(viewport={"width": 390, "height": 844})

    def launch():
        global proc
        proc = subprocess.Popen(
            [sys.executable, "nexus.py"],
            stdout=subprocess.PIPE,
            text=True,
            env=dict(
                os.environ,
                NEXUS_HOME=str(inbox),
                NEXUS_PORT="18791",
                NEXUS_IP="127.0.0.2",
                NEXUS_HEADLESS="1",
            ),
        )
        host = browser.new_page()
        host.goto(proc.stdout.readline().split()[-1])
        host.locator("#qr").wait_for()
        state = host.evaluate("()=>api('state')")
        phone = context.new_page()
        phone.goto("http://127.0.0.2:18791/#" + state["qr"])
        phone.locator("#send").wait_for()
        return host, phone

    def select(phone):
        with phone.expect_file_chooser() as fc:
            phone.click("#send")
        fc.value.set_files(str(source))

    try:
        host, phone = launch()

        def interrupt(route):
            if int(route.request.headers["x-offset"]) >= 32 * MiB:
                route.abort()
            else:
                route.continue_()

        phone.route("**/block", interrupt)
        select(phone)
        phone.get_by_text("Resume", exact=True).wait_for(timeout=60000)
        phone.screenshot(path="docs/recovery.png", full_page=True)
        host.click("#end")
        phone.close()
        host.close()
        proc.terminate()
        proc.wait()
        assert next(inbox.glob(".nexus-*.part")).stat().st_size == 32 * MiB
        with source.open("r+b") as f:
            f.seek(5 * MiB)
            f.write(b"CHANGED")
        host, phone = launch()
        select(phone)
        phone.locator("#list").get_by_text(source.name).wait_for(timeout=60000)
        assert filecmp.cmp(source, next(inbox.rglob(source.name)), shallow=False)
        state = host.evaluate("()=>api('state')")
        assert state["files"][0]["received"] == 37 * MiB
        assert "28 MiB reused" in phone.locator("#receipt").inner_text()
        print(
            "PASS: 65 MiB, restart at 32 MiB, 28 MiB reused, 37 MiB sent, final bytes identical."
        )
        phone.screenshot(path="docs/resumed.png", full_page=True)
    finally:
        proc.terminate()
        proc.wait()
        browser.close()
