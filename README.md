# NEXUS Desktop 2.0 beta

A native desktop file hub for a PC and one phone on a trusted Wi-Fi network. Start the Windows program, scan a one-time QR and choose which files to expose. Your PC runs a Qt desktop window with a notification-area icon. Only the phone uses a browser.

![Native NEXUS pairing window](docs/connect.png)

## Windows पर शुरुआत

1. **NEXUS-Setup.exe** से install करें और desktop पर **NEXUS** खोलें। Portable ZIP के लिए **Extract All** करके **NEXUS.exe** खोलें। इन दोनों में Python और Qt शामिल हैं।
2. PC और फोन एक ही private Wi-Fi या personal hotspot से जोड़ें। Internet जरूरी नहीं है। अपने PC की स्क्रीन वाला QR स्कैन करें और फोन में लिंक खोलें।
3. फोन में **Share live** दबाकर फाइल चुनें। फोन का tab खुला रखें। PC में फाइल चुनकर **Save as…** या **Preview image** दबाएँ। Windows पर ड्राइव जुड़ने पर **Open in Explorer** भी काम करेगा।
4. फोन से सीधा PC में कॉपी रखनी हो तो **Send files** चुनें। PC में **Open inbox** से कॉपी मिलेगी।
5. PC से फोन पर भेजने के लिए विंडो में फाइलें छोड़ें या **Send files** चुनें। फोन में **Save** दबाएँ। मूल फाइल ट्रांसफर पूरा होने तक उसी जगह रखें।
6. **Disconnect** से सेशन खत्म करें। **Hide to tray** से बैकग्राउंड में चलता रहेगा। विंडो बंद करने या ट्रे में **Quit** चुनने से सर्वर बंद होगा।

**सावधानी** — इस वर्ज़न का लोकल HTTP ट्रैफिक एन्क्रिप्टेड नहीं है। सिर्फ अपने भरोसेमंद नेटवर्क पर इस्तेमाल करें। पब्लिक Wi-Fi या संवेदनशील फाइलों के लिए इस्तेमाल न करें।

## Storage and transfer recovery

**अपनी ड्राइव चुनें** — PC पर **Storage → Change folder** में D: या दूसरी ड्राइव का फोल्डर चुनें। अगली फाइल वहीं सेव होगी। पुरानी फाइलें अपनी जगह रहेंगी। चालू ट्रांसफर को पहले पूरा या Cancel करें।

![Storage settings with a folder picker and a free-space meter](docs/storage.png)

**बीच में कनेक्शन टूट जाए तो** — खुले टैब में Resume दबाएँ। अगर PC रीस्टार्ट हुआ है, तो उसी PC address और port पर नए QR से जुड़ें। उसी फोन के उसी ब्राउज़र में Send files से वही फाइल फिर चुनें। पहले जैसा inbox रखें। पहले मिले सही हिस्से दोबारा नहीं भेजने पड़ेंगे।

<img src="docs/resumed.png" width="300" alt="The phone reports that 28 MiB of the 65 MiB test file were reused">

- Desktop Storage remembers your inbox for the next launch. An explicit NEXUS_HOME overrides the saved preference. Keep the selected drive connected. If it is unavailable on startup, check the warning and choose a new folder.
- Phone-to-PC **Send files** uploads use 4 MiB blocks. New blocks are checked using CRC32 before writing. Reselecting a file with the same name and size rechecks saved blocks and transmits changed or missing data. This can save network traffic but still reads local data. CRC32 detects accidental changes and is not a security guarantee.
- For recovery across restarts, keep the same phone browser profile, site data, host address, port and inbox. A temporary ticket keyed by filename and size stays in browser storage while incomplete. Changing networks, private browsing or clearing storage can prevent recovery. Live sharing and PC-to-phone downloads do not have this restart feature.
- **Cancel** discards an active partial upload. Disconnecting preserves recoverable partial data on the PC. Use **Storage → Clear inactive partial files** to discard abandoned uploads after disconnecting. This asks for confirmation and skips completed files.
- Search by name or filter by PC, Inbox and Live phone. Desktop shows incoming progress and average speed. Mobile shows free space on the PC, estimated time left and a completion receipt.

## Shared workspace

![Native desktop workspace with phone selections, a saved file and a PC document](docs/workspace.png)

The screenshot shows an offscreen Linux Qt test run. It correctly shows Explorer as unavailable on that host. The QR above is expired.

| Control | Behavior |
| --- | --- |
| Share live on phone | Initially shares a name and size. Reads selected bytes when requested. Keep the phone tab awake. |
| Send files on phone | Saves copies in the PC user’s **Nexus Inbox** folder. Each file gets a separate subfolder so names can repeat. Pause and resume between 4 MiB blocks while the session and tab remain open. |
| Send files on desktop | Shares original PC files directly, without staging another copy. A modified file must be shared again. |
| Save as… | Reads the selected file into a temporary file, then saves it at the chosen destination. Progress and speed appear at the bottom. |
| Preview image | JPEG, PNG and BMP up to 24 MiB. Other formats can be saved or opened via the mapped drive if supported. |
| Shared text | Send a note or link up to 8,000 characters. Copy explicitly. No automatic clipboard capture. |
| Unshare | Stops new reads. Completed copies on either device remain. |

<img src="docs/mobile.png" alt="Mobile browser with file actions" width="320">

## Phantom Drive on Windows

After pairing, NEXUS attempts to map **M:** or the next available letter through Z: using Windows WebClient. A temporary read-only WebDAV endpoint listens only on 127.0.0.1. It lists phone-selected files, including completed phone uploads. The drive omits some shell shortcuts, executable and system filenames. It cannot enumerate the whole phone or write changes back to it. Use **Send files** on the desktop for the reverse direction.

Windows WebClient availability, file-size limits, caching and network policies can affect Explorer reads. If the drive fails, the file list, **Save as…** and **Send files** still work independently. No service or firewall settings are changed by the app. Disconnect revokes the endpoint and attempts to unmap the drive. If a disconnected entry remains after an abnormal exit, right-click that NEXUS mapping in This PC and choose Disconnect.

### Troubleshooting

- If the QR does not open, select the correct PC Wi-Fi IPv4 address in the dropdown. Join the network before launching. Guest network client isolation can prevent pairing. Allow inbound TCP 8787 only on a trusted private network if prompted. Never forward it to the internet.
- Phone asleep, refreshed or browser closed? Wake it or reconnect and reselect live files. Cloud-only files need to be on the phone before going offline. An interruption may leave temporary files in the inbox after a crash.
- Only the first phone redeeming a QR gets access. Code lifetime is 3 minutes. Idle session timeout is 30 minutes without phone traffic. Active tabs poll. Check that the intended device connected before sharing.
- Keep enough free space for transfers plus 128 MiB. Maximum 2,000 entries per session. Set NEXUS_HOME, NEXUS_IP or NEXUS_PORT before launch to override the inbox, advertised IPv4 address or port.

## Downloads and source

The green **Code → Download ZIP** button gives [source code](https://github.com/AKASH991833/NEXUS-/archive/refs/heads/main.zip). Windows builds are packaged separately. When the [Actions workflow](https://github.com/AKASH991833/NEXUS-/actions/workflows/test.yml) completes successfully, signed-in users can download the NEXUS-Windows-x64 artifact from that run. The setup and portable executables are unsigned.

To run from a checkout, install 64-bit Python 3.10–3.13 and run in the project folder:

~~~sh
python -m pip install -r requirements.txt
python desktop.py
~~~

On Windows, Start.cmd also launches the desktop after dependency installation. On Linux use python3 in a virtual environment. Qt needs a desktop session. For the optional legacy browser host run python nexus.py separately. The two hosts use the same port.

### Build Windows packages

Install Python with pip and NSIS 3. Run Build-Windows.ps1 from PowerShell or python packaging/build.py with makensis on PATH. The builder verifies the pinned Python, PySide6 and Shiboken downloads with SHA-256, then produces the two deliverables under packaging/out. Move any previous output directory before repeating. No GitHub credentials are needed.

### Tests

~~~sh
python -m unittest discover -s tests
python -m pip install -r requirements.txt playwright pillow zxing-cpp
python -m playwright install chromium
python tests/native.py
python tests/browser.py
python tests/recovery.py
~~~

The recovery test interrupted a 65 MiB upload after 32 MiB, disconnected, restarted the server, and changed a block in the source file. The server reused 28 MiB and received 37 MiB after restart. A byte-for-byte comparison passed.

Tests regenerate screenshots. The Qt + Chromium test decodes the displayed QR, transfers files both ways, reads a byte range through WebDAV, rejects writes and verifies revocation. The browser suite tests QR reuse, previews, 9 MiB delivery, duplicate and empty files, text and downloads. Set CHROME to use an existing Chromium executable.

**Test boundaries** — Linux Qt and Chromium on loopback exercise the protocols. Real Windows Explorer, tray integration, actual Android/iOS devices and Wi-Fi speed need hardware validation. This beta has one local peer. Remote internet pairing, storage pooling, gestures, automatic network switching and block-difference sync are outside this release.

See packaging/NOTICE.txt, packaging/LGPL-3, packaging/GPL-3 and qrcode/LICENSE for third-party terms. The embedded Python distribution includes runtime/LICENSE.txt.
