"""Check the built site in headless Chrome. Run tools/build.py first. Needs Python 3 and Chrome or Edge."""
import base64
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

DIST = Path(__file__).resolve().parent.parent / "dist"
BOARD = (DIST / "demo" / "pic_programmer.kicad_pcb").read_bytes()
BOM = b"Designator,Value,LCSC\n\"C1,C2\",100nF,C14663\nR1,10k,C25804\n"

HARNESS = r"""<!DOCTYPE html><body><script>
const results=[],sleep=ms=>new Promise(r=>setTimeout(r,ms));
const check=(name,ok,got)=>results.push({name,ok:!!ok,got:String(got??'')});
async function until(fn){for(let i=0;i<100;i++){try{const v=fn();if(v)return v}catch{}await sleep(100)}return null}
async function open(url){const f=document.createElement('iframe');f.width=1200;f.height=800;f.src=url;document.body.append(f);
  await new Promise(r=>f.onload=r);const $=i=>f.contentDocument.getElementById(i);return{f,$,text:i=>$(i).textContent}}
(async()=>{try{
  let p=await open('./');
  check('website opens the demo board',await until(()=>/pic_programmer.*\d+ parts/.test(p.text('board'))),p.text('board'));
  check('a part is selected',/^[A-Z]+\d+$/.test(p.text('ref')),p.text('ref'));
  p.$('ok').click();check('ticking a part counts it',/^1 of \d+ placed/.test(p.text('total')),p.text('total'));
  const side=p.$('sT').getAttribute('aria-pressed');p.$(side==='true'?'sB':'sT').click();check('the board turns over',p.$('sT').getAttribute('aria-pressed')!==side);
  p.$('aboutBtn').click();check('About credits the author',p.$('about').open&&/Erfan Mahmud Tushar/.test(p.text('about')));
  await p.f.contentDocument.fonts.ready;check('the bundled font loads',[...p.f.contentDocument.fonts].some(f=>f.family.includes('Barlow')&&f.status==='loaded'));
  const reg=await Promise.race([navigator.serviceWorker.ready,sleep(15000)]);check('the offline worker starts',reg&&reg.active);
  await fetch('/__down');p.f.remove();p=await open('./');
  check('the website works offline',await until(()=>/pic_programmer.*\d+ parts/.test(p.text('board'))),p.text('board'));p.f.remove();
  await fetch('/__up').catch(()=>{});for(const r of await navigator.serviceWorker.getRegistrations())await r.unregister();
  p=await open('PlaceMap_portable.html');
  check('the portable page shows the start screen',await until(()=>!p.$('start').hidden),p.text('board'));check('the portable page has no website links',!p.$('demoBtn'));p.f.remove();
  p=await open('__launcher.html');
  check('the launcher page loads board and BOM',await until(()=>/\d+ parts, BOM added/.test(p.text('board'))),p.text('board'));check('only BOM parts are counted',/of 3 placed/.test(p.text('total')),p.text('total'));
}catch(e){check('no unexpected error',false,e.stack)}
await fetch('/__done',{method:'POST',body:JSON.stringify(results)})})();
</script>"""


def launcher_page():
    """What PlaceMap.bat writes: its own page with the project files filled in."""
    bat = (DIST / "PlaceMap.bat").read_text(encoding="utf-8")
    b64 = lambda b: base64.b64encode(b).decode()
    rows = [f"{b64(name)}|1700000000000|{b64(data)}" for name, data in ((b"demo.kicad_pcb", BOARD), (b"out\\demo_bom.csv", BOM))]
    return bat[bat.index("<!DOCTYPE html>"):].replace("@@PROJECT@@", "\n".join(rows)).encode()


down = False
done = threading.Event()
results = []


class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".webmanifest": "application/manifest+json"}

    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(DIST), **k)

    def log_message(self, *a):
        pass

    def send(self, body):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global down
        if self.path in ("/__down", "/__up"):
            down = self.path == "/__down"
            return self.send(b"ok")
        if down:  # drop the connection, like a lost network
            self.close_connection = True
            return self.connection.close()
        if self.path == "/__test.html":
            return self.send(HARNESS.encode())
        if self.path == "/__launcher.html":
            return self.send(launcher_page())
        super().do_GET()

    def do_POST(self):
        results.extend(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send(b"ok")
        done.set()


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, *a):
        pass


def browser():
    names = [os.environ.get("CHROME"), "google-chrome", "chromium", "chrome", "msedge",
             r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    for n in names:
        if n and shutil.which(n):
            return shutil.which(n)
    raise SystemExit("Chrome or Edge was not found. Set CHROME to its path.")


def main():
    for f in DIST.rglob("*"):
        if f.suffix in (".html", ".bat", ".js") and b"fonts.googleapis.com" in f.read_bytes():
            raise SystemExit(f"{f.name} still loads a font from the internet")
    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        proc = subprocess.Popen([browser(), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                                 f"http://127.0.0.1:{server.server_port}/__test.html"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        finished = done.wait(60)
        proc.terminate()
        proc.wait(10)
    if not finished:
        raise SystemExit("The browser did not finish within 60 seconds.")
    for r in results:
        print("ok  " if r["ok"] else "FAIL", r["name"], "" if r["ok"] else f"(got: {r['got']})")
    sys.exit(0 if results and all(r["ok"] for r in results) else 1)


if __name__ == "__main__":
    main()
