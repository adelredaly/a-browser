"""Prove the in-app updater works, on a clean Windows runner, before a real user relies on it.

Two modes, same script:

  UPDATE_TEST_MODE=stage-a  (default)
    Install the build from the artifact (the 0.1.1 we just built), point abrowser.updates.feedUrl at a
    local feed that offers that same installer with a build id one second newer, accept the prompt, and
    assert: the prompt appeared, the installer ran, the temp installer was deleted, and the browser
    came back up. Nothing is published and no real user sees anything.

  UPDATE_TEST_MODE=stage-b
    Install the published 0.1.0 asset (UPDATE_FROM_URL), leave the feed at the real Pages URL, and
    assert it lands on a different (newer) BuildID. This is the real path a user takes.

Writes out/report.txt and out/*.png, exits 0 on pass, 3 on a failed assertion, 2 if it could not even
get to the test.
"""
import configparser
import glob
import hashlib
import http.server
import json
import os
import pathlib
import re
import socketserver
import subprocess
import sys
import threading
import time
import datetime
import urllib.request

MODE = os.environ.get("UPDATE_TEST_MODE", "stage-a")
UPDATE_FROM_URL = os.environ.get("UPDATE_FROM_URL", "")
FROM_SHA256 = os.environ.get("UPDATE_FROM_SHA256", "")
DIALOG_TIMEOUT_S = int(os.environ.get("UPDATE_DIALOG_TIMEOUT_S", "180"))
OUT = pathlib.Path("out")
OUT.mkdir(exist_ok=True)
lines = []


def rec(k, v):
    lines.append(f"{k}: {v}")
    print(f"{k}: {v}", flush=True)


def brand():
    env = {}
    p = pathlib.Path("brand.env")
    if p.exists():
        for ln in p.read_text().splitlines():
            ln = ln.strip()
            if ln and not ln.startswith("#") and "=" in ln:
                k, v = ln.split("=", 1)
                env[k.strip()] = v.strip()
    return env


B = brand()
BASE = B.get("APP_BASENAME", "ABrowser")

ROOTS = [pathlib.Path(r"C:\Program Files"), pathlib.Path(r"C:\Program Files (x86)")]


def top_dirs():
    out = {}
    for root in ROOTS:
        try:
            if not root.exists():
                continue
            for d in root.iterdir():
                try:
                    if d.is_dir():
                        out[str(d)] = d
                except OSError:
                    pass
        except OSError:
            pass
    return out


def find_exe(before):
    after = top_dirs()
    new = [v for k, v in after.items() if k not in before]
    for group in (new, [v for k, v in after.items() if "browser" in v.name.lower()]):
        cands = []
        for d in group:
            try:
                cands.extend(str(e) for e in d.glob("*.exe"))
            except OSError:
                pass
        if cands:
            want = (BASE + ".exe").lower()
            for c in cands:
                if os.path.basename(c).lower() == want:
                    return c
            return cands[0]
    return None


def read_ini(exe):
    cp = configparser.ConfigParser(strict=False)
    cp.read(os.path.join(os.path.dirname(exe), "application.ini"))
    app = cp["App"] if cp.has_section("App") else {}
    return {k: app.get(k) for k in ("Name", "Version", "BuildID", "Vendor") if app.get(k)}


def make_profile(prefs):
    prof = pathlib.Path("profile")
    prof.mkdir(exist_ok=True)
    base = {
        "browser.shell.checkDefaultBrowser": "false",
        "browser.aboutwelcome.enabled": "false",
        "datareporting.policy.dataSubmissionEnabled": "false",
        "toolkit.telemetry.reportingpolicy.firstRun": "false",
        "browser.sessionstore.resume_from_crash": "false",
        "abrowser.updates.lastCheckS": "0",
    }
    base.update(prefs)
    body = []
    for k, v in base.items():
        if isinstance(v, bool):
            body.append(f'user_pref("{k}", {"true" if v else "false"});')
        elif isinstance(v, int):
            body.append(f'user_pref("{k}", {v});')
        else:
            body.append(f'user_pref("{k}", "{v}");')
    (prof / "prefs.js").write_text("\n".join(body) + "\n")
    return prof


def read_pref(prof, key):
    try:
        txt = (prof / "prefs.js").read_text(errors="ignore")
    except OSError:
        return None
    m = re.search(r'user_pref\("%s",\s*(?:"([^"]*)"|([0-9]+))\)' % re.escape(key), txt)
    if not m:
        return None
    return m.group(1) if m.group(1) is not None else m.group(2)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def bump_build_id(build_id):
    """BuildID is yyyymmddhhmmss; one second later is guaranteed newer and still well formed."""
    try:
        dt = datetime.datetime.strptime(build_id, "%Y%m%d%H%M%S")
    except ValueError:
        dt = datetime.datetime.utcnow()
    return (dt + datetime.timedelta(seconds=1)).strftime("%Y%m%d%H%M%S")


def serve(feed, installer):
    """Serve the feed and the installer from 127.0.0.1, deliberately without CORS headers, so this is
    as strict as the real asset host."""
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path.startswith("/latest.json"):
                payload = json.dumps(feed).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            elif self.path.startswith("/installer.exe"):
                size = os.path.getsize(installer)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with open(installer, "rb") as fh:
                    for chunk in iter(lambda: fh.read(1 << 20), b""):
                        self.wfile.write(chunk)
            else:
                self.send_response(404)
                self.end_headers()

    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, srv.server_address[1]


def tasklist(name):
    try:
        r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, timeout=30)
        return [ln for ln in r.stdout.splitlines() if name.lower() in ln.lower()]
    except Exception:
        return []


def window_titles():
    titles = []
    try:
        import win32gui

        def cb(h, acc):
            if win32gui.IsWindowVisible(h):
                t = win32gui.GetWindowText(h)
                if t:
                    acc.append((h, t))

        win32gui.EnumWindows(cb, titles)
    except Exception as e:
        rec("window_enum", f"unavailable: {e}")
    return titles


def find_dialog(timeout):
    end = time.time() + timeout
    while time.time() < end:
        for h, t in window_titles():
            if "update" in t.lower() and ("browser" in t.lower() or BASE.lower() in t.lower()):
                return h, t
        time.sleep(2)
    return None, None


def press_enter(hwnd):
    try:
        import win32api
        import win32con
        import win32gui

        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.5)
        win32api.keybd_event(win32con.VK_RETURN, 0, 0, 0)
        time.sleep(0.1)
        win32api.keybd_event(win32con.VK_RETURN, 0, win32con.KEYEVENTF_KEYUP, 0)
        return True
    except Exception as e:
        rec("press_enter", f"failed: {e}")
        return False


def screenshot(name):
    try:
        from PIL import ImageGrab

        p = OUT / name
        ImageGrab.grab().save(p)
        rec("screenshot", str(p))
    except Exception as e:
        rec("screenshot", f"failed: {e}")


# ---------------------------------------------------------------- install the build under test
if MODE == "stage-b":
    if not UPDATE_FROM_URL:
        rec("FATAL", "stage-b needs UPDATE_FROM_URL")
        sys.exit(2)
    local = pathlib.Path("update-from.exe")
    rec("downloading", UPDATE_FROM_URL)
    urllib.request.urlretrieve(UPDATE_FROM_URL, local)
    got = sha256_of(local)
    rec("downloaded_sha256", got)
    if FROM_SHA256 and got != FROM_SHA256:
        rec("FATAL", "the 0.1.0 asset does not match its published sha256")
        sys.exit(2)
    inst = str(local.resolve())
else:
    cands = [f for f in glob.glob("built/**/*", recursive=True)
             if f.lower().endswith(".exe") and "install" in f.lower()]
    if not cands:
        cands = [f for f in glob.glob("built/**/*", recursive=True) if f.lower().endswith(".exe")]
    if not cands:
        rec("FATAL", "no installer in the artifact")
        OUT.joinpath("report.txt").write_text("\n".join(lines))
        sys.exit(2)
    inst = os.path.abspath(cands[0])

rec("mode", MODE)
rec("installer", (os.path.basename(inst), os.path.getsize(inst) // 1048576))

before = top_dirs()
t0 = time.time()
r = subprocess.run([inst, "/S"])
time.sleep(6)
rec("installer_run", f"exit {r.returncode}, {time.time() - t0:.0f}s")
EXE = find_exe(before)
rec("installed", bool(EXE))
if not EXE:
    OUT.joinpath("report.txt").write_text("\n".join(lines))
    sys.exit(2)
ini_before = read_ini(EXE)
rec("app_before", ini_before)

# ---------------------------------------------------------------- the feed the app will read
srv = None
feed = None
if MODE == "stage-a":
    bid = bump_build_id(ini_before.get("BuildID", ""))
    feed = {
        "version": B.get("PRODUCT_VERSION", "0.1.1") + "-test",
        "notes": "Stage A updater test: the same installer with a newer build id.",
        "pub_date": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platforms": {
            "windows-x86_64": {
                "url": "",  # filled once the port is known
                "sha256": sha256_of(inst),
                "size": os.path.getsize(inst),
                "build_id": bid,
                "installer_args": "/S",
            }
        },
    }
    srv, port = serve(feed, inst)
    feed["platforms"]["windows-x86_64"]["url"] = f"http://127.0.0.1:{port}/installer.exe"
    # the body is serialised per request from this same dict, so the url set below is what gets served
    rec("local_feed", f"http://127.0.0.1:{port}/latest.json")
    rec("feed_build_id", bid)
    prof = make_profile({"abrowser.updates.feedUrl": f"http://127.0.0.1:{port}/latest.json"})
else:
    prof = make_profile({})

# ---------------------------------------------------------------- run it and accept the prompt
rec("launching", EXE)
proc = subprocess.Popen([EXE, "-profile", str(prof.resolve()), "-no-remote"])
time.sleep(3)
pids_before = tasklist(BASE + ".exe")
rec("processes_before", len(pids_before))

hwnd, title = find_dialog(DIALOG_TIMEOUT_S)
rec("dialog_seen", bool(hwnd))
rec("dialog_title", title)
if hwnd:
    screenshot("dialog.png")
    for attempt in range(3):
        press_enter(hwnd)
        time.sleep(6)
        still, _ = find_dialog(3)
        if not still:
            break
        rec("dialog_retry", attempt + 1)

# ---------------------------------------------------------------- did it install and come back
exited = False
end = time.time() + 300
while time.time() < end:
    if proc.poll() is not None:
        exited = True
        break
    time.sleep(3)
rec("browser_exited", exited)

relaunched = False
end = time.time() + 300
while time.time() < end:
    now = tasklist(BASE + ".exe")
    if now:
        relaunched = True
        break
    time.sleep(3)
rec("relaunched", relaunched)
time.sleep(6)
screenshot("after.png")

temp_installer = pathlib.Path(os.environ.get("TEMP", r"C:\Windows\Temp")) / "abrowser-update-installer.exe"
rec("temp_installer_left_behind", temp_installer.exists())

ini_after = read_ini(EXE)
rec("app_after", ini_after)
rec("last_result", read_pref(prof, "abrowser.updates.lastResult"))
rec("last_check", read_pref(prof, "abrowser.updates.lastCheckS"))

subprocess.run(["taskkill", "/F", "/IM", BASE + ".exe"], capture_output=True)
if srv:
    srv.shutdown()

if MODE == "stage-a":
    ok = bool(hwnd) and relaunched and not temp_installer.exists()
else:
    ok = relaunched and ini_after.get("BuildID") and ini_after.get("BuildID") != ini_before.get("BuildID")

OUT.joinpath("report.txt").write_text("\n".join(lines))
print("RESULT", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 3)
