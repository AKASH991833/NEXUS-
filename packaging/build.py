"""Make a self-contained, unsigned x64 Windows folder, launcher and setup."""

import zipfile, hashlib, shutil, os, subprocess, sys, urllib.request
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
out = Path("out")
cache = Path("cache")
cache.mkdir(exist_ok=True)
dest = out / "NEXUS"
if dest.exists():
    raise SystemExit("Move packaging/out/NEXUS before rebuilding")
dest.mkdir(parents=True)


def verify(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(path)


runtime = cache / "python.zip"
if not runtime.exists():
    urllib.request.urlretrieve(
        "https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip",
        runtime,
    )
verify(runtime, "76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0")
with zipfile.ZipFile(runtime) as z:
    z.extractall(dest / "runtime")
with (dest / "runtime/python313._pth").open("a", encoding="ascii") as f:
    f.write("\n..\n")
if not list(cache.glob("*.whl")):
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "download",
            "--only-binary=:all:",
            "--platform",
            "win_amd64",
            "--python-version",
            "3.13",
            "--dest",
            str(cache),
            "PySide6-Essentials==6.8.3",
        ],
        check=True,
    )
for prefix, digest in [
    ("PySide6", "3c0fae5550aff69f2166f46476c36e0ef56ce73d84829eac4559770b0c034b07"),
    ("shiboken6", "bca3a94513ce9242f7d4bbdca902072a1631888e0aa3a8711a52cc5dbe93588f"),
]:
    wheel = next(cache.glob(prefix + "*.whl"))
    verify(wheel, digest)
    with zipfile.ZipFile(wheel) as z:
        for item in z.namelist():
            name = Path(item).name
            if (
                item.startswith("shiboken6/")
                or ".dist-info/" in item
                or item.startswith("PySide6/plugins/platforms/")
                or (
                    item.count("/") == 1
                    and (
                        name.endswith(".py")
                        or name.startswith(
                            ("msvcp", "vcruntime", "concrt", "vcomp", "vcamp")
                        )
                        or name
                        in [
                            "QtCore.pyd",
                            "QtGui.pyd",
                            "QtWidgets.pyd",
                            "Qt6Core.dll",
                            "Qt6Gui.dll",
                            "Qt6Widgets.dll",
                            "pyside6.abi3.dll",
                        ]
                    )
                )
            ):
                z.extract(item, dest)
for file in [
    "desktop.py",
    "nexus.py",
    "drive.py",
    "desktop.qss",
    "nexus.ico",
    "README.md",
]:
    shutil.copy2(Path("..") / file, dest)
for directory in ["web", "qrcode", "docs"]:
    shutil.copytree(
        Path("..") / directory,
        dest / directory,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
for file in ["LGPL-3", "GPL-3", "NOTICE.txt"]:
    shutil.copy2(file, dest)


def compile_nsis(script):
    subprocess.run([os.getenv("MAKENSIS", "makensis"), script], check=True)


compile_nsis("launcher.nsi")
with (out / "remove.nsh").open("w") as f:
    for file in sorted(dest.rglob("*"), reverse=True):
        cmd = "RMDir" if file.is_dir() else "Delete"
        rel = str(file.relative_to(dest)).replace("/", "\\")
        print(f'{cmd} "$INSTDIR\\{rel}"', file=f)
compile_nsis("installer.nsi")
shutil.make_archive(str(out / "NEXUS-Portable-x64"), "zip", out, "NEXUS")
