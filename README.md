# NEXUS · Local workspace

Share selected phone files on demand or send a permanent copy over private Wi-Fi. One computer, one phone, one QR scan. The computer hosts the app and the phone uses its browser. No account, external API, CDN or internet connection is needed for local files.

![Desktop with shared files, a live preview option and a shared note](docs/desktop.png)

[Download source ZIP](https://github.com/AKASH991833/NEXUS-/archive/refs/heads/main.zip) · [Desktop](docs/desktop.png) · [Phone](docs/mobile.png)

**GitHub quick start** — Extract the source ZIP. With Python 3.10+ installed, open Start.cmd on Windows or run `python3 nexus.py` on Linux/macOS. The ZIP from GitHub contains the source only. See [Build a Windows portable ZIP](#build-a-windows-portable-zip) for an optional self-contained package.

## जल्दी शुरू करें

1. Laptop और phone को एक ही private Wi-Fi या hotspot से जोड़ें। मोबाइल डेटा बंद रह सकता है।
2. Windows portable ZIP को **Extract All** करें और **Start.cmd** खोलें। GitHub से source ZIP लिया है तो पहले Python 3.10+ इंस्टॉल करें। काली window खुली रखें। अगर browser अपने आप न खुले तो उसी PC पर terminal वाला पूरा link खोलें।
3. मोबाइल के camera से **अपने PC की स्क्रीन पर दिख रहा QR** scan करें। लिंक खोलें। नीचे की तस्वीर का QR सिर्फ उदाहरण है।
4. मोबाइल में **Share live** से चुनी फाइल फोन में रहेगी। PC पर Preview या Save दबाएँ। **Send files** से पूरी कॉपी PC के Nexus Inbox में आ जाएगी।
5. PC से मोबाइल भेजने के लिए फाइल को Drop area में छोड़ें। मोबाइल में **Save** दबाएँ। अगर browser पूछे तो download की अनुमति दें।
6. काम पूरा होने पर **Disconnect** दबाएँ। सर्वर बंद करने के लिए terminal में Ctrl+C दबाएँ।

**सावधानी** — केवल अपने भरोसेमंद नेटवर्क पर इस्तेमाल करें। फ़ाइलें और मैसेज नेटवर्क पर encrypted नहीं हैं। QR और terminal का लिंक किसी और को न दें।

## What to install

| Device | Requirement |
| --- | --- |
| Windows x64 portable ZIP | Extract the entire folder. Double-click Start.cmd. Python is bundled. |
| Windows source checkout | Install Python 3.10+ from [python.org](https://www.python.org/downloads/windows/) and run Start.cmd or py -3 nexus.py. |
| Linux / macOS source | Python 3.10+ with the standard library. Run python3 nexus.py. |
| Android / iPhone | Camera and a current browser such as Chrome or Safari. No Nexus phone app. |

The portable bundle includes the [official Python 3.13.12 Windows x64 embeddable distribution](https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip) with its license and a parent path entry for the bundled modules. Source includes python-qrcode 8.2 with its license in qrcode/LICENSE. No pip step is required to run Nexus.

## Pair once

![Desktop pairing screen with network selector and one-time code](docs/pair.png)

Use the IP for the network your phone joined. The first browser that redeems the code gets access. A code expires after three minutes or its first use. **New code** rotates the invitation. The pairing expires after 30 minutes without an authenticated phone request. An open phone tab polls automatically.

## Choose the transfer you need

<img src="docs/mobile.png" width="330" alt="Mobile workspace with live sharing, file downloads, and shared text">

| Action | What happens |
| --- | --- |
| Phone → Share live | Only name and size are registered initially. Open Preview or Save on the PC to read bytes on demand. Keep the phone awake and the tab in front. |
| Phone → Send files | Select one or more files to store on the PC. After completion the original phone is no longer needed to open the saved copy. |
| PC → Send files or drag and drop | A copy goes into the PC inbox first. Tap Save on the phone for each file. Allow room for the extra copy. |
| Shared note | Paste up to 8,000 characters and choose Share text. Copy or manually select on the other screen. The most recent message replaces the previous one. |
| Unshare | Remove the listing. Completed copies stay on disk. |
| Disconnect | Revoke the invitation/session, clear listings and the note, and discard unfinished uploads. Completed copies remain. |

Find completed uploads under **%USERPROFILE%\\Nexus Inbox** on Windows or **~/Nexus Inbox** elsewhere. Each file gets its own subfolder so identical names can coexist. Search by filename in that folder. Save on the desktop may create another copy in browser Downloads.

## Under the hood

The Python process serves local HTML, CSS, JavaScript and SVG QR codes. The desktop uses a loopback-only host login. The phone exchanges a single-use URL fragment for an HttpOnly session cookie. The server accepts same-origin changes and serves only files registered in this session. It listens on all IPv4 interfaces on TCP port 8787.

- **Live view** uses the phone's selected browser File objects. The PC requests byte ranges. The phone polls for requests and returns slices of up to 4 MiB. A full download or a player that buffers ahead may read the whole file. Seeking depends on the player, codec and container.
- **Send files** queues uploads in 4 MiB blocks. The server checks offsets and reports acknowledged bytes. Pause takes effect between blocks. Failed blocks retry up to three times before manual resume. Resume requires the same open tab and process. Speed shown is the latest block rate to the host. PC staging speed is local and does not measure the phone download.
- **Preview** handles JPEG, PNG, WebP, MP3, WAV, MP4 and WebM if the browser supports the codec. Other files can be saved. Up to 2,000 entries per session. Keep at least 128 MiB spare on the PC in addition to the file size.

## Troubleshooting

| Symptom | Try this |
| --- | --- |
| QR opens nothing | Check both devices are on the same private network. Choose another address in the dropdown. Guest Wi-Fi may isolate devices. Use a personal hotspot that allows peer access. |
| QR shows 127.0.0.1 or the wrong adapter | Connect Wi-Fi first and restart. In Windows Command Prompt run ipconfig, then set NEXUS_IP=192.168.1.24 using your actual PC Wi-Fi IPv4 address and run Start.cmd from that prompt. |
| Windows asks about the firewall | Allow the host only on your trusted private network. Keep public access disabled. |
| Port in use | Set NEXUS_PORT to a free port before launch. Set NEXUS_HOME to change the inbox directory. |
| Live file unavailable | Unlock the phone and keep its tab active. After a reload, unshare stale listings and select the files again. Cloud-only files must be downloaded to the phone before going offline. |
| Transfer interrupted | Keep both tabs open, reconnect to the same network and click Resume if paused. After a crash, stop the process and inspect leftover .part files before removing them. |
| Phone lost the session | Click Disconnect on the host and scan the new QR. Stop the server with Ctrl+C when done. |

## Boundaries and privacy

This is a local beta. Plain HTTP exposes data to network interception. Use a private hotspot you control, never forward the port, and avoid sensitive files. Anyone redeeming the QR can read shared material and write files into the inbox. Only open files you trust. Disconnect cannot revoke downloaded copies. Closing a browser tab alone does not stop the server.

Live access is inside the browser. Windows drive-letter mounting, full phone storage access, remote internet pairing, automatic network switching, gesture control, storage pooling, delta sync, automatic OS clipboard sync and resume after restart are outside this build. No specific wireless speed or maximum multi-GB transfer has been verified.

## Verification

The three screenshots were captured from this app using desktop and mobile-sized Chromium contexts on Linux with separate loopback addresses. The pictured invitation is expired. Automated testing passed QR decoding, single-use pairing, live image preview without a saved copy, partial byte reads, a 9 MiB multi-block upload checked byte for byte, a reverse text-file download, shared notes, zero-byte files, duplicate names and session revocation. Unit tests cover filename handling and byte ranges. Real phones, Windows execution and Wi-Fi throughput still need hardware testing.

Run from the source directory with Python 3.10+ in a development environment.

~~~sh
python -m unittest discover -s tests
python -m pip install playwright pillow zxing-cpp
python -m playwright install chromium
python tests/browser.py
~~~

The browser test uses port 18787 and refreshes the screenshots. Set CHROME to a local Chromium executable if needed. GitHub Actions runs both test suites on push and pull requests.


## Build a Windows portable ZIP

Optional. In Windows PowerShell, open the extracted project directory and run:

~~~powershell
.\Build-Windows.ps1
~~~

This downloads the pinned official Python runtime once, checks its SHA-256 digest and packages the app as **NEXUS-Windows-x64.zip**. Extract the resulting ZIP and launch **Start.cmd** on a Windows x64 PC. No Python installation is needed on that PC. If your PowerShell policy restricts scripts, use the source setup instead. The PowerShell build has not been run on Windows here.
