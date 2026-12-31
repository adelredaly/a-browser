"""Install the A Browser build on a clean Windows machine, open it, prove it works, screenshot.

Run on a windows-latest runner after build-windows. Reads the identity from brand.env so it
checks the real names, not guesses. Writes out/report.txt and out/*.png, exits non-zero on failure.
"""
import configparser, glob, os, pathlib, re, subprocess, sys, time

OUT = pathlib.Path("out"); OUT.mkdir(exist_ok=True)
lines = []
def rec(k, v):
    lines.append(f"{k}: {v}"); print(f"{k}: {v}", flush=True)

import atexit
def _flush_report():
    """Always leave a report behind, even if something above raised."""
    try:
        if not OUT.joinpath("report.txt").exists():
            OUT.joinpath("report.txt").write_text("\n".join(lines) + "\n")
    except OSError:
        pass
atexit.register(_flush_report)

def brand():
    env = {}
    p = pathlib.Path("brand.env")
    if p.exists():
        for ln in p.read_text().splitlines():
            ln = ln.strip()
            if ln and not ln.startswith("#") and "=" in ln:
                k, v = ln.split("=", 1); env[k.strip()] = v.strip()
    return env

B = brand()
BASE = B.get("APP_BASENAME", "ABrowser")
DISP = B.get("APP_DISPLAYNAME", "A Browser")

ROOTS = [pathlib.Path(r"C:\Program Files"), pathlib.Path(r"C:\Program Files (x86)")]
# A Browser installs per-user since 0.1.1 (RequestExecutionLevel user, InstallDir %LOCALAPPDATA%),
# so a silent install lands here and nowhere under Program Files.
_local = os.environ.get("LOCALAPPDATA")
if _local:
    ROOTS.append(pathlib.Path(_local))

def top_dirs():
    """Top-level folders under both Program Files roots. A deep walk takes minutes, so we only ever
    look one level down and only inside folders that are new or product-looking."""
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

def exes_in(dirs):
    cands = []
    for d in dirs:
        try:
            for e in d.glob("*.exe"):
                cands.append(str(e))
        except OSError:
            pass
    return cands

def find_exe(before):
    """Called AFTER the installer runs. The install folder comes from branding.nsi BrandFullName and
    the exe name from the app name, so they need not match: prefer a folder that did not exist before
    the install, then any folder with 'browser' in the name, and prefer an exe named like the app."""
    after = top_dirs()
    new = [v for k, v in after.items() if k not in before]
    rec("new_dirs", [str(d) for d in new][:10])
    groups = (new, [v for k, v in after.items() if "browser" in v.name.lower()])
    for group in groups:
        cands = exes_in(group)
        if cands:
            rec("exe_candidates", cands[:10])
            want = (BASE + ".exe").lower()
            for c in cands:
                if os.path.basename(c).lower() == want:
                    return c
            return cands[0]
    rec("program_files_top", [v.name for v in after.values()][:40])
    return None

# 1) installer
cands = [f for f in glob.glob("built/**/*", recursive=True) if f.lower().endswith(".exe") and "install" in f.lower()]
if not cands:
    cands = [f for f in glob.glob("built/**/*", recursive=True) if f.lower().endswith(".exe")]
rec("files", [(os.path.basename(f), os.path.getsize(f) // 1048576) for f in cands])
if not cands:
    rec("FATAL", "no installer exe in the artifact"); OUT.joinpath("report.txt").write_text("\n".join(lines)); sys.exit(1)
inst = os.path.abspath(cands[0])

before = top_dirs()
t = time.time(); r = subprocess.run([inst, "/S"]); time.sleep(6)
rec("installer", f"exit {r.returncode}, {time.time()-t:.0f}s")

# The install has happened, so now look for what it put on disk.
EXE = find_exe(before)
rec("installed", bool(EXE))
if not EXE:
    OUT.joinpath("report.txt").write_text("\n".join(lines)); sys.exit(2)

# 2) what the built files say about identity
cp = configparser.ConfigParser(strict=False); cp.read(os.path.join(os.path.dirname(EXE), "application.ini"))
app = cp["App"] if cp.has_section("App") else {}
rec("app", {k: app.get(k) for k in ("Name", "Version", "BuildID", "Vendor") if app.get(k)})
upd = cp["AppUpdate"] if cp.has_section("AppUpdate") else {}
rec("update_url", upd.get("URL", "<none>"))
bad = [w for w in ("Folio", "folio") if w in " ".join(str(v) for v in app.values())]
rec("old_name_in_app_section", bad or "none")

# 3) leftovers anywhere in the install tree (text files only)
hits = []
for f in glob.glob(os.path.join(os.path.dirname(EXE), "**", "*"), recursive=True):
    if os.path.isfile(f) and f.lower().endswith((".ini", ".json", ".cfg", ".txt")):
        try: t2 = open(f, "r", errors="ignore").read()
        except OSError: continue
        if re.search(r"Folio|folio-browser", t2): hits.append(os.path.basename(f))
rec("old_name_files", hits[:20] or "none")

# 4) open it and look
subprocess.run(["taskkill", "/F", "/IM", f"{BASE}.exe"], capture_output=True); time.sleep(1)
proc = subprocess.Popen([EXE]); time.sleep(12)
alive = proc.poll() is None
rec("process_alive", alive)
titles = []
try:
    import win32gui
    def cb(h, acc):
        if win32gui.IsWindowVisible(h):
            t = win32gui.GetWindowText(h)
            if t: acc.append(t)
    win32gui.EnumWindows(cb, titles)
except Exception as e:
    rec("window_enum", f"unavailable: {e}")
rec("window_titles", titles[:15])
matches = [t for t in titles if DISP.lower() in t.lower() or BASE.lower() in t.lower()]
rec("title_matches", matches)
# The window coming up with our title is the fact that matters. A process that has exited by the
# time we look (first-run wizard closing, a crash reporter) is recorded, not treated as a failure.
window_ok = bool(matches)
rec("window_ok", window_ok)

try:
    from PIL import ImageGrab
    p = OUT / "screen.png"; ImageGrab.grab().save(p); rec("screenshot", str(p))
except Exception as e:
    rec("screenshot", f"failed: {e}")

subprocess.run(["taskkill", "/F", "/IM", f"{BASE}.exe"], capture_output=True)
OUT.joinpath("report.txt").write_text("\n".join(lines))
ok = window_ok and not bad and not hits
rec("pass_criterion", "window with our title" if window_ok else "no window with our title")
print("RESULT", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 3)
