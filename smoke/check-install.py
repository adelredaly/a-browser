"""Install the A Browser build on a clean Windows machine, open it, prove it works, screenshot.

Run on a windows-latest runner after build-windows. Reads the identity from brand.env so it
checks the real names, not guesses. Writes out/report.txt and out/*.png, exits non-zero on failure.
"""
import configparser, glob, os, pathlib, re, subprocess, sys, time

OUT = pathlib.Path("out"); OUT.mkdir(exist_ok=True)
lines = []
def rec(k, v):
    lines.append(f"{k}: {v}"); print(f"{k}: {v}", flush=True)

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

def find_exe():
    """Install folder comes from branding.nsi BrandFullName, exe name from the app name, so they need
    not match. Look only at top-level folders named like the product (a deep walk of Program Files
    takes minutes), and report what is actually there."""
    roots = [pathlib.Path(r"C:\Program Files"), pathlib.Path(r"C:\Program Files (x86)")]
    found_dirs, cands = [], []
    for root in roots:
        if not root.exists():
            continue
        for d in root.iterdir():
            if not d.is_dir() or "browser" not in d.name.lower():
                continue
            found_dirs.append(str(d))
            for e in d.glob("*.exe"):
                cands.append(str(e))
    rec("product_dirs", found_dirs[:10])
    rec("exe_candidates", cands[:10])
    if cands:
        return cands[0]
    for root in roots:
        if root.exists():
            rec("program_files_top", [d.name for d in root.iterdir()][:40])
    return None

EXE = find_exe()

# 1) installer
cands = [f for f in glob.glob("built/**/*", recursive=True) if f.lower().endswith(".exe") and "install" in f.lower()]
if not cands:
    cands = [f for f in glob.glob("built/**/*", recursive=True) if f.lower().endswith(".exe")]
rec("files", [(os.path.basename(f), os.path.getsize(f) // 1048576) for f in cands])
if not cands:
    rec("FATAL", "no installer exe in the artifact"); OUT.joinpath("report.txt").write_text("\n".join(lines)); sys.exit(1)
inst = os.path.abspath(cands[0])

t = time.time(); r = subprocess.run([inst, "/S"]); time.sleep(6)
rec("installer", f"exit {r.returncode}, {time.time()-t:.0f}s")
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
rec("title_matches", [t for t in titles if DISP.lower() in t.lower() or BASE.lower() in t.lower()])

try:
    from PIL import ImageGrab
    p = OUT / "screen.png"; ImageGrab.grab().save(p); rec("screenshot", str(p))
except Exception as e:
    rec("screenshot", f"failed: {e}")

subprocess.run(["taskkill", "/F", "/IM", f"{BASE}.exe"], capture_output=True)
OUT.joinpath("report.txt").write_text("\n".join(lines))
ok = alive and not bad and not hits
print("RESULT", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 3)
