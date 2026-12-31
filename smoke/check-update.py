"""Prove the in-app updater works, on a clean Windows runner, before a real user relies on it.

UPDATE_TEST_MODE=stage-a (default): install the artifact, point the updater at a local feed that offers
the same installer with a newer build id, accept the prompt, and assert the installer ran and the
browser came back. Nothing is published.
UPDATE_TEST_MODE=stage-b: install the published 0.1.0, leave the updater on the real Pages feed, and
assert the BuildID actually changed.

Two lessons from the first Stage A run are built in:
 - The profile is written as `user.js`, not only `prefs.js`. user.js is applied at startup and Firefox
   never rewrites it, so a test pref cannot be lost.
 - `profile_used` is measured, not assumed: if Firefox ignored `-profile` (it can, and then the check
   runs against the real feed and writes to a different profile), the harness finds the real profile
   under %APPDATA%, writes the same user.js there, and runs again. The report says which one was used.

Writes out/report.txt and out/*.png. Exit 0 pass, 3 failed assertion, 2 could not reach the test.
"""
import configparser
import datetime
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
DISPLAY = B.get("APP_DISPLAYNAME", "A Browser")

# A Browser installs per-user now (%LOCALAPPDATA%), and an older per-machine build can still be there,
# so look in all three places.
ROOTS = [
    pathlib.Path(os.environ.get("LOCALAPPDATA", r"C:\Users\Default\AppData\Local")),
    pathlib.Path(r"C:\Program Files"),
    pathlib.Path(r"C:\Program Files (x86)"),
]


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


PREFS = {
    "browser.shell.checkDefaultBrowser": "false",
    "browser.aboutwelcome.enabled": "false",
    "datareporting.policy.dataSubmissionEnabled": "false",
    "toolkit.telemetry.reportingpolicy.firstRun": "false",
    "browser.sessionstore.resume_from_crash": "false",
    "app.update.disabledForTesting": "false",
    "abrowser.updates.lastCheckS": "0",
}


def pref_lines(prefs):
    out = []
    for k, v in prefs.items():
        if isinstance(v, bool):
            out.append(f'user_pref("{k}", {"true" if v else "false"});')
        elif isinstance(v, int):
            out.append(f'user_pref("{k}", {v});')
        else:
            out.append(f'user_pref("{k}", "{v}");')
    return "\n".join(out) + "\n"


def write_profile(prof, prefs):
    prof.mkdir(parents=True, exist_ok=True)
    body = pref_lines(prefs)
    # user.js: applied at startup, never rewritten by Firefox. prefs.js too, for a profile Firefox
    # has already run once.
    (prof / "user.js").write_text(body)
    pj = prof / "prefs.js"
    existing = pj.read_text(errors="ignore") if pj.exists() else ""
    merged = existing + ("\n" if existing and not existing.endswith("\n") else "") + body
    pj.write_text(merged)


def read_pref_file(path, key):
    try:
        txt = pathlib.Path(path).read_text(errors="ignore")
    except OSError:
        return None
    m = re.search(r'user_pref\("%s",\s*(?:"([^"]*)"|([0-9]+))\)' % re.escape(key), txt)
    if m:
        return m.group(1) if m.group(1) is not None else m.group(2)
    return None


def read_runtime(prof, key):
    """Runtime values come from prefs.js only: user.js is the harness's own input and reading it back
    would just echo what the harness wrote."""
    return read_pref_file(prof / "prefs.js", key)


def profile_used(prof):
    """Firefox writes this into prefs.js when it actually starts with the profile."""
    return bool(read_runtime(prof, "browser.startup.homepage_override.mstone"))


def appdata_profiles():
    """The profile root is %APPDATA%\\<Vendor>\\<AppName>\\Profiles\\<profile>, and the vendor string is
    "A Browser", so a fixed path guess is wrong. Look for any prefs.js two levels under the roaming or
    local app data root, which covers vendor/app in either case."""
    out = []
    for root in (os.environ.get("APPDATA", ""), os.environ.get("LOCALAPPDATA", "")):
        if not root:
            continue
        for pattern in ("*/*/Profiles/*/prefs.js", "*/Profiles/*/prefs.js", "*/prefs.js"):
            for p in pathlib.Path(root).glob(pattern):
                if "Profiles" in str(p) or BASE.lower() in str(p).lower():
                    out.append(p.parent)
    seen, uniq = set(), []
    for p in out:
        k = str(p).lower()
        if k not in seen:
            seen.add(k)
            uniq.append(p)
    return uniq


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def bump_build_id(build_id):
    try:
        dt = datetime.datetime.strptime(build_id, "%Y%m%d%H%M%S")
    except ValueError:
        dt = datetime.datetime.utcnow()
    return (dt + datetime.timedelta(seconds=1)).strftime("%Y%m%d%H%M%S")


def serve(feed, installer):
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


def proc_pids():
    """PIDs, not a count: "a process exists" is true for the browser that never quit, so a count can
    call a failed update a success."""
    try:
        r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {BASE}.exe", "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, timeout=30)
        pids = set()
        for ln in r.stdout.splitlines():
            parts = [x.strip().strip('"') for x in ln.split(",")]
            if len(parts) >= 2 and BASE.lower() in parts[0].lower():
                pids.add(parts[1])
        return pids
    except Exception:
        return set()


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


def find_dialog(deadline):
    seen = []
    while time.time() < deadline:
        titles = window_titles()
        for h, t in titles:
            if t not in seen:
                seen.append(t)
            low = t.lower()
            if "update" in low and ("browser" in low or BASE.lower() in low):
                return h, t, seen
        time.sleep(2)
    return None, None, seen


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


def install_build():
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
        return str(local.resolve())
    cands = [f for f in glob.glob("built/**/*", recursive=True)
             if f.lower().endswith(".exe") and "install" in f.lower()]
    if not cands:
        cands = [f for f in glob.glob("built/**/*", recursive=True) if f.lower().endswith(".exe")]
    if not cands:
        rec("FATAL", "no installer in the artifact")
        OUT.joinpath("report.txt").write_text("\n".join(lines))
        sys.exit(2)
    return os.path.abspath(cands[0])


def main():
    inst = install_build()
    rec("mode", MODE)
    rec("installer", (os.path.basename(inst), os.path.getsize(inst) // 1048576))

    before = top_dirs()
    t0 = time.time()
    r = subprocess.run([inst, "/S"])
    time.sleep(6)
    rec("installer_run", f"exit {r.returncode}, {time.time() - t0:.0f}s")
    exe = find_exe(before)
    rec("installed", bool(exe))
    if not exe:
        OUT.joinpath("report.txt").write_text("\n".join(lines))
        sys.exit(2)
    ini_before = read_ini(exe)
    rec("app_before", ini_before)

    srv = None
    prefs = dict(PREFS)
    if MODE == "stage-a":
        bid = bump_build_id(ini_before.get("BuildID", ""))
        feed = {
            "version": B.get("PRODUCT_VERSION", "0.1.1") + "-test",
            "notes": "Stage A updater test: the same installer with a newer build id.",
            "pub_date": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "platforms": {"windows-x86_64": {
                "url": "",
                "sha256": sha256_of(inst),
                "size": os.path.getsize(inst),
                "build_id": bid,
                "installer_args": "/S",
            }},
        }
        srv, port = serve(feed, inst)
        feed["platforms"]["windows-x86_64"]["url"] = f"http://127.0.0.1:{port}/installer.exe"
        rec("local_feed", f"http://127.0.0.1:{port}/latest.json")
        rec("feed_build_id", bid)
        prefs["abrowser.updates.feedUrl"] = f"http://127.0.0.1:{port}/latest.json"

    prof = pathlib.Path("profile").resolve()
    write_profile(prof, prefs)
    rec("profile", str(prof))

    rec("launching", exe)
    proc = subprocess.Popen([exe, "-profile", str(prof), "-no-remote"])
    time.sleep(5)
    pids_before = proc_pids()
    rec("pids_after_launch", sorted(pids_before))

    # Did the browser actually use our profile? Firefox writes this pref when it starts with one.
    deadline = time.time() + 60
    used = False
    while time.time() < deadline:
        if profile_used(prof):
            used = True
            break
        time.sleep(3)
    rec("profile_used", used)

    if not used:
        # The check then ran against the real feed and wrote to another profile. Find it, put the same
        # user.js there, and run again, so the test measures the updater and not where Firefox stored it.
        found = appdata_profiles()
        rec("appdata_profiles", [str(p) for p in found][:5])
        subprocess.run(["taskkill", "/F", "/IM", f"{BASE}.exe"], capture_output=True)
        time.sleep(4)
        for p in found:
            write_profile(p, prefs)
        if found:
            prof = found[0]
            rec("profile_switched_to", str(prof))
        else:
            # Nothing to switch to: put the browser back up with the harness profile and say so, rather
            # than waiting 180 s for a dialog from a process that is not running.
            rec("fallback_failed", True)
        proc = subprocess.Popen([exe, "-profile", str(prof), "-no-remote"])
        time.sleep(5)
        pids_before = proc_pids()
        rec("pids_after_relaunch", sorted(pids_before))
        deadline = time.time() + 60
        while time.time() < deadline and not profile_used(prof):
            time.sleep(3)
        rec("profile_used_second_try", profile_used(prof))

    hwnd, title, seen_titles = find_dialog(time.time() + DIALOG_TIMEOUT_S)
    rec("windows_seen", seen_titles[:15])
    rec("dialog_seen", bool(hwnd))
    rec("dialog_title", title)
    dialog_stuck = False
    if hwnd:
        screenshot("dialog.png")
        for attempt in range(3):
            press_enter(hwnd)
            time.sleep(6)
            still, _, _ = find_dialog(time.time() + 3)
            if not still:
                break
            rec("dialog_retry", attempt + 1)
        else:
            dialog_stuck = True
        rec("dialog_stuck", dialog_stuck)

    # Exit and relaunch by PID. Popen can hand off to another process and report a false exit, and a
    # bare "a process exists" is true for the browser that never quit.
    exited = False
    deadline = time.time() + 240
    while time.time() < deadline:
        if not proc_pids():
            exited = True
            break
        time.sleep(3)
    rec("browser_exited", exited)

    # Snapshot the updater's own record the moment the browser is gone. The relaunched instance
    # re-applies user.js and runs its own check, which would overwrite lastResult with "checking" and
    # fail a working update on a slow runner.
    last_result_at_exit = read_runtime(prof, "abrowser.updates.lastResult")
    last_check_at_exit = read_runtime(prof, "abrowser.updates.lastCheckS")
    rec("last_result_at_exit", last_result_at_exit)
    rec("last_check_at_exit", last_check_at_exit)

    back = False
    new_pids = set()
    deadline = time.time() + 240
    while time.time() < deadline:
        now_pids = proc_pids()
        fresh = now_pids - pids_before
        if fresh:
            back = True
            new_pids = fresh
            break
        time.sleep(3)
    rec("relaunched", back)
    rec("new_pids", sorted(new_pids))
    time.sleep(6)
    screenshot("after.png")

    temp_installer = pathlib.Path(os.environ.get("TEMP", r"C:\Windows\Temp")) / "abrowser-update-installer.exe"
    rec("temp_installer_left_behind", temp_installer.exists())
    ini_after = read_ini(exe)
    rec("app_after", ini_after)
    last_result = read_runtime(prof, "abrowser.updates.lastResult")
    last_check = read_runtime(prof, "abrowser.updates.lastCheckS")
    rec("last_result", last_result)
    rec("last_check", last_check)
    rec("harness_user_js_feed", read_pref_file(prof / "user.js", "abrowser.updates.feedUrl"))

    subprocess.run(["taskkill", "/F", "/IM", f"{BASE}.exe"], capture_output=True)
    if srv:
        srv.shutdown()

    reasons = []
    if not hwnd:
        reasons.append("no-dialog")
    if dialog_stuck:
        reasons.append("dialog-stuck")
    if not exited:
        reasons.append("browser-never-exited")
    if not back:
        reasons.append("no-relaunch")
    if temp_installer.exists():
        reasons.append("installer-left-behind")
    if last_check_at_exit in (None, "0"):
        reasons.append("check-never-stamped")
    if MODE == "stage-a" and last_result_at_exit != "installing":
        # "installing" is the last thing the product writes before it quits to run the installer;
        # nothing ever writes "installed".
        reasons.append("last-result=" + str(last_result_at_exit))
    if MODE == "stage-b":
        if not ini_after.get("BuildID") or ini_after.get("BuildID") == ini_before.get("BuildID"):
            reasons.append("buildid-unchanged")

    ok = not reasons
    rec("result", "PASS" if ok else "FAIL")
    rec("fail_reasons", reasons or "none")
    rec("result_line",
        f"last_result_at_exit={last_result_at_exit} last_check_at_exit={last_check_at_exit} "
        f"last_result_after_relaunch={last_result} exited={exited} back={back}")
    OUT.joinpath("report.txt").write_text("\n".join(lines))
    print("RESULT", "PASS" if ok else "FAIL",
          "last_result_at_exit=" + str(last_result_at_exit),
          "last_check_at_exit=" + str(last_check_at_exit),
          "reasons=" + (",".join(reasons) or "none"))
    return 0 if ok else 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception:
        import traceback
        rec("EXCEPTION", traceback.format_exc().replace("\n", " | ")[:600])
        OUT.joinpath("report.txt").write_text("\n".join(lines))
        sys.exit(2)
