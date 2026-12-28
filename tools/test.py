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

# Three parts on the bottom, three on top, one of them do-not-place, two nets.
def small_board():
    parts = []
    for i, (ref, value, side, x, y, attr, mpn) in enumerate((
            ("R1", "10k", "F", 20, 20, "smd", "RC-10K"), ("R2", "4k7", "F", 40, 30, "smd", "RC-4K7"), ("C1", "100nF", "F", 60, 20, "smd dnp", ""),
            ("R3", "10k", "B", 30, 20, "smd", "RC-10K"), ("R10", "1M", "B", 55, 32, "through_hole", ""), ("C2", "1uF", "B", 40, 15, "smd", ""))):
        pads = "".join(f'(pad "{n}" smd rect (at {dx} 0) (size 1.5 2) (layers "{side}.Cu") (net {net}))' for n, dx, net in ((1, -1.5, 1), (2, 1.5, 2)))
        parts.append(f'(footprint "Lib:0805" (layer "{side}.Cu") (at {x} {y}) (attr {attr}) (property "Reference" "{ref}") (property "Value" "{value}") (property "MPN" "{mpn}") {pads})')
    return ('(kicad_pcb (net 0 "") (net 1 "GND") (net 2 "/a{slash}b") (gr_rect (start 5 5) (end 75 45) (stroke (width 0.1)) (layer "Edge.Cuts"))'
            '(segment (start 18.5 20) (end 18.5 40) (width 0.5) (layer "F.Cu") (net 1)) (via (at 18.5 40) (size 1) (drill 0.5) (layers "F.Cu" "B.Cu") (net 1))'
            '(zone (net 1) (layer "B.Cu") (filled_polygon (layer "B.Cu") (pts (xy 10 36) (xy 70 36) (xy 70 44) (xy 10 44))))' + "".join(parts) + ")").encode()


HARNESS = r"""<!DOCTYPE html><body><script>
const results=[],sleep=ms=>new Promise(r=>setTimeout(r,ms));
const check=(name,ok,got)=>results.push({name,ok:!!ok,got:String(got??'')});
async function until(fn){for(let i=0;i<100;i++){try{const v=fn();if(v)return v}catch{}await sleep(100)}return null}
async function open(url){const f=document.createElement('iframe');f.width=1200;f.height=800;f.src=url;document.body.append(f);
  await new Promise(r=>f.onload=r);const $=i=>f.contentDocument.getElementById(i);return{f,$,text:i=>$(i).textContent}}
async function tools(){
  const p=await open('PlaceMap_portable.html'),{$,text}=p,w=p.f.contentWindow,D=p.f.contentDocument;await until(()=>!$('start').hidden);
  const give=(id,name,data)=>{const t=new w.DataTransfer();t.items.add(new w.File([data],name));$(id).files=t.files;$(id).dispatchEvent(new w.Event('change'))};
  const frame=()=>new Promise(r=>w.requestAnimationFrame(()=>w.requestAnimationFrame(r)));
  const set=(e,v)=>{if(e.type==='checkbox')e.checked=v;else e.value=v;e.dispatchEvent(new w.Event('change'))};
  const find=q=>{$('q').value=q;$('q').dispatchEvent(new w.Event('input'))},rows=()=>[...D.querySelectorAll('#list tbody tr')].map(r=>[...r.cells].map(c=>c.textContent));
  const option=(box,name)=>[...$(box).querySelectorAll('label')].find(l=>l.textContent===name).firstChild;
  give('pcbFile','small.kicad_pcb',await(await fetch('__small')).arrayBuffer());await until(()=>/small.*6 parts/.test(text('board')));
  check('do-not-place parts are hidden and not counted',/of 5 placed/.test(text('total'))&&/\(1\)/.test(text('dnpl')),text('total')+text('dnpl'));
  set($('hideDnp'),false);check('do-not-place parts can be shown',/of 6 placed/.test(text('total')),text('total'));set($('hideDnp'),true);

  set($('layout'),'right');check('the table lists the groups',rows().length===4,JSON.stringify(rows()));
  const val=()=>rows().map(r=>r[3]).join();[...D.querySelectorAll('th button')].find(b=>b.textContent==='Value').click();
  check('values sort by size',val()==='1uF,4k7,10k,1M',val());
  D.querySelector('tbody tr:nth-child(3) td:nth-child(1) input').click();check('sourced is separate from placed',/^0 of 5/.test(text('total'))&&D.querySelector('tbody tr:nth-child(3) td input').checked,text('total'));
  D.querySelector('tbody tr:nth-child(3) td:nth-child(2) input').click();check('placed ticks a whole row',/^2 of 5/.test(text('total')),text('total'));
  set(option('cols','MPN'),true);check('extra fields become columns',D.querySelector('thead').textContent.includes('MPN')&&rows()[2].includes('RC-10K'),JSON.stringify(rows()));
  set(option('grps','Footprint'),true);check('grouping by footprint',rows().length===1&&rows()[0].includes('5'),JSON.stringify(rows()));set(option('grps','Footprint'),false);
  set(option('grps','Every part on its own row'),true);check('one row for each part',rows().length===5,rows().length);set(option('grps','Every part on its own row'),false);

  set($('mount'),'S');check('SMD only',/of 4 placed/.test(text('total')),text('total'));set($('mount'),'H');check('through-hole only',/of 1 placed/.test(text('total'))&&rows()[0][2]==='R10',text('total'));
  find('R2');check('searching for a filtered part shows it',text('ref')==='R2'&&$('mount').value==='',text('ref'));find('');
  /* Batch, flags, notes, timer. R1 and R3 are placed on board 1. */
  set($('unit'),'add');check('a second board starts empty',$('unit').value==='1'&&/^0 of 5/.test(text('total')),text('total'));
  find('C2');$('flag').click();$('note').value='wrong polarity';$('note').dispatchEvent(new w.Event('input'));$('note').dispatchEvent(new w.Event('change'));find('');
  check('a problem and a note are listed',/\(1\)/.test(text('probl'))&&rows().some(r=>r.includes('C2: problem, wrong polarity')),JSON.stringify(rows()));
  set($('onlyProb'),true);check('only problems can be shown',rows().length===1,rows().length);set($('onlyProb'),false);
  for(const v of['steps','right']){set($('layout'),v);p.f.height=700;await frame();const l=$('list').getBoundingClientRect(),n=Math.min(l.bottom,700)-l.top;check('the list stays usable in a 700 px window: '+v,n>=150,n+' px')}p.f.height=800;
  $('timer').click();await sleep(1200);$('timer').click();const timed=text('timer');check('the timer counts and pauses',/^Resume 0:00:0[1-9]/.test(timed),timed);
  set($('unit'),'0');check('each board keeps its own ticks and flags',/^2 of 5/.test(text('total'))&&rows().some(r=>r.includes('C2: wrong polarity'))&&text('timer')==='Start timer',text('total')+JSON.stringify(rows()));
  set($('unit'),'del');check('a board can be removed',$('unit').length===2);$('msg').lastElementChild.click();check('removing a board can be undone',$('unit').length===4);
  const code=v=>{give('bomFile','r.csv','Designator,Value\nR10,'+v+'\n')};
  for(const[v,want]of[['4k7',['yellow, violet, red, gold','yellow, violet, black, brown, brown']],['1M',['brown, black, green, gold','brown, black, black, yellow, brown']],['10.2k',['brown, black, red, red, brown']],['0R22',['red, red, silver, gold']],['0',['black']],['1N4148',[]]]){
    code(v);await until(()=>text('val')===v);const got=[...$('bands').children].map(x=>x.textContent);check('colour bands of '+v,$('bands').hidden?!want.length:JSON.stringify(got)===JSON.stringify(want),JSON.stringify(got))}
  give('pcbFile','small.kicad_pcb',await(await fetch('__small')).arrayBuffer());await until(()=>/6 parts$/.test(text('board')));
  check('the batch is remembered',$('unit').length===4&&/^2 of 5/.test(text('total')),text('total'));
  let printed=0;w.print=()=>printed={imgs:D.querySelectorAll('#sheet img').length,rows:D.querySelectorAll('#sheet tbody tr').length,ok:[...D.querySelectorAll('#sheet img')].every(i=>i.naturalWidth>300)};
  $('printBtn').click();$('prEach').checked=true;$('prGo').click();await until(()=>printed);check('the assembly sheet has both sides, every row and its pictures',printed&&printed.rows===rows().length&&printed.imgs>=2+rows().length&&printed.ok,JSON.stringify(printed));
  let blob;w.URL.createObjectURL=b=>{blob=b;return'#'};$('csv').click();const csv=await blob.text();
  check('the BOM exports',/Designator,Value,Footprint/.test(csv)&&csv.includes('"R1, R3",10k'),csv);
  give('bomFile','small_bom.csv',csv);await until(()=>/BOM added/.test(text('board')));check('an exported BOM loads again',rows().length===4&&/All 5 parts/.test(text('msg')),text('msg'));
  give('bomFile','dnp.csv','Designator,Value,DNP\nR1,10k,\nR2,4k7,DNP\n');await until(()=>/\(2\)/.test(text('dnpl')));check('a DNP column in the BOM counts',/of 1 placed/.test(text('total')),text('total'));
  give('pcbFile','small.kicad_pcb',await(await fetch('__small')).arrayBuffer());await until(()=>/6 parts$/.test(text('board')));

  /* Ticks: R1 and R3 are placed and sourced from the table test above. */
  $('prSave').click();const ticks=await blob.text();check('ticks save to a file',JSON.parse(ticks).placed.sort().join()==='R1,R3'&&JSON.parse(ticks).boards[1].flagged[0]==='C2',ticks);
  $('reset').click();check('ticks are cleared',/^0 of 5/.test(text('total')),text('total'));
  give('prFile','t.json',ticks);await until(()=>/^2 of 5/.test(text('total')));check('ticks load from a file',/^2 of 5/.test(text('total'))&&/2 placed, 2 sourced/.test(text('msg')),text('msg'));
  $('msg').lastElementChild.click();check('loading ticks can be undone',/^0 of 5/.test(text('total')),text('total'));
  give('prFile','t.json',JSON.stringify({app:'PlaceMap',board:'other',placed:['ZZ1'],sourced:[]}));await until(()=>/another board/.test(text('msg')));check('ticks of another board are refused',/another board/.test(text('msg')),text('msg'));
  give('prFile','t.json','{}');await until(()=>/not a PlaceMap/.test(text('msg')));check('a wrong file is refused',/not a PlaceMap/.test(text('msg')),text('msg'));
  give('prFile','t.json',ticks);await until(()=>/^2 of 5/.test(text('total')));

  const share=async(copper,mine)=>{blob=null;$('shareBtn').click();$('shCopper').checked=copper;$('shTicks').checked=mine;$('shSave').click();return await until(()=>blob)};
  const full=await share(true,true),bare=await share(false,false),kept={...localStorage};
  for(const[page,name,total,nets]of[[full,'with ticks and copper',/^2 of 5/,false],[bare,'without them',/^0 of 5/,true]]){localStorage.clear();
    const s=await open(URL.createObjectURL(page));await until(()=>/small.*6 parts/.test(s.text('board')));check('the shared page opens '+name,/small.*6 parts/.test(s.text('board'))&&total.test(s.text('total'))&&s.$('unit').length===(nets?2:4)&&s.$('netQ').disabled===nets,s.text('board')+' '+s.text('total'));
    if(!nets){s.$('reset').click();s.f.remove();const again=await open(URL.createObjectURL(page));await until(()=>/small/.test(again.text('board')));check('a shared page keeps your own ticks',/^0 of 5/.test(again.text('total')),again.text('total'));again.f.remove()}else s.f.remove()}
  check('a shared page without copper has no net names',!(await new Response(new Blob([Uint8Array.from(atob((await bare.text()).match(/id="shared" type="text\/plain">([^<]+)/)[1]),c=>c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip'))).text()).includes('GND'));
  localStorage.clear();for(const k in kept)localStorage.setItem(k,kept[k]);

  /* Find where a part is drawn from its crosshair, select another, then click that spot. */
  const cv=$('cv');cv.setPointerCapture=()=>{};
  const spot=async x0=>{await frame();const r=cv.getBoundingClientRect(),d=cv.width/r.width,W=cv.width-Math.ceil(x0*d),H=cv.height,a=cv.getContext('2d').getImageData(Math.ceil(x0*d),0,W,H).data,X=new Uint32Array(W),Y=new Uint32Array(H);
    for(let y=0;y<H;y++)for(let x=0;x<W;x++){const i=(y*W+x)*4;if(a[i]>140&&a[i+1]>120&&a[i+2]<90&&a[i]>=a[i+1]){X[x]++;Y[y]++}}return[x0+X.indexOf(Math.max(...X))/d,Y.indexOf(Math.max(...Y))/d]};
  const click=([x,y])=>{const r=cv.getBoundingClientRect();for(const t of['pointerdown','pointerup'])cv.dispatchEvent(new w.PointerEvent(t,{pointerId:1,clientX:r.left+x,clientY:r.top+y}))};
  set($('layout'),'steps');await frame();
  for(const turns of[0,1,2,3]){
    for(const[ref,other,both]of[['R2','R1',0],['R10','R3',0],['R2','R1',1],['R10','C2',1]]){
      $(both?'sTB':'sT').click();find(ref);const bottom=ref==='R10',at=await spot(both&&bottom?cv.clientWidth/2+2:0);
      if(both&&!bottom)at[0]=Math.min(at[0],cv.clientWidth/2);find(other);click(at);
      if(text('ref')!==ref||turns===0)check('clicking finds '+ref+(both?' with both sides shown':'')+', turned '+turns*90,text('ref')===ref,text('ref')+' at '+at)}
    $('rot').click()}

  const menu=D.querySelector('.tools .menu');for(const h of[800,520]){p.f.height=h;await frame();menu.open=true;await sleep(60);const a=menu.lastElementChild.getBoundingClientRect(),m=$('map').getBoundingClientRect();check('the Show menu fits a '+h+' px window',a.height>100&&a.bottom<=m.bottom,a.bottom+' in '+m.bottom);menu.open=false}
  p.f.height=800;await frame();await sleep(60);
  $('sT').click();const tr=D.querySelector('[data-show=tracks]');set(tr,true);find('R1');const at=await spot(0);
  find('R2');const b=await spot(0),mm=(b[0]-at[0])/20;click([at[0]-1.5*mm,at[1]+14*mm]);check('clicking a track highlights its net',!$('netOff').hidden&&/GND/.test(text('netOff')),text('netOff'));
  $('netOff').click();check('the net highlight clears',$('netOff').hidden);
  set($('netQ'),'/a/b');check('a net can be found by name',/\/a\/b/.test(text('netOff')),text('netOff'));
  p.f.remove();localStorage.clear();
}
(async()=>{try{
  if(location.search==='?tools')await tools();else await site();
}catch(e){check('no unexpected error',false,e.stack)}
await fetch('/__done',{method:'POST',body:JSON.stringify(results)})})();
async function site(){
  let p=await open('./');
  check('website opens the demo board',await until(()=>/pic_programmer.*\d+ parts/.test(p.text('board'))),p.text('board'));
  check('a part is selected',/^[A-Z]+\d+$/.test(p.text('ref')),p.text('ref'));
  p.$('ok').click();check('ticking a part counts it',/^1 of \d+ placed/.test(p.text('total')),p.text('total'));
  const side=p.$('sT').getAttribute('aria-pressed');p.$(side==='true'?'sB':'sT').click();check('the board turns over',p.$('sT').getAttribute('aria-pressed')!==side);
  p.$('aboutBtn').click();check('About credits the author',p.$('about').open&&/Erfan Mahmud Tushar/.test(p.text('about')));
  await p.f.contentDocument.fonts.ready;check('the bundled font loads',[...p.f.contentDocument.fonts].some(f=>f.family.includes('Barlow')&&f.status==='loaded'));
  const reg=await Promise.race([navigator.serviceWorker.ready,sleep(15000)]);check('the offline worker starts',reg&&reg.active);
  await fetch('/__down');p.f.remove();p=await open('./');
  check('the website works offline',await until(()=>/pic_programmer.*\d+ parts/.test(p.text('board'))),p.text('board'));
  let page;p.f.contentWindow.URL.createObjectURL=b=>{page=b;return'#'};p.$('shareBtn').click();p.$('shSave').click();await until(()=>page);const h=page?await page.text():'';
  check('the website shares a page offline, fonts included',/id="shared" type="text\/plain">H4sI/.test(h)&&h.includes('data:font/woff2')&&!h.includes('id="demoBtn"'),h.length);p.f.remove();
  await fetch('/__up').catch(()=>{});for(const r of await navigator.serviceWorker.getRegistrations())await r.unregister();
  p=await open('PlaceMap_portable.html');
  check('the portable page shows the start screen',await until(()=>!p.$('start').hidden),p.text('board'));check('the portable page has no website links',!p.$('demoBtn'));p.f.remove();
  p=await open('__launcher.html');
  check('the launcher page loads board and BOM',await until(()=>/\d+ parts, BOM added/.test(p.text('board'))),p.text('board'));check('only BOM parts are counted',/of 3 placed/.test(p.text('total')),p.text('total'));
  p.f.remove();
}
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
        if self.path.startswith("/__test.html"):
            return self.send(HARNESS.encode())
        if self.path == "/__launcher.html":
            return self.send(launcher_page())
        if self.path == "/__small":
            return self.send(small_board())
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


def run(part):
    for f in DIST.rglob("*"):
        if f.suffix in (".html", ".bat", ".js") and b"fonts.googleapis.com" in f.read_bytes():
            raise SystemExit(f"{f.name} still loads a font from the internet")
    server = Server(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        proc = subprocess.Popen([browser(), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                                 f"http://127.0.0.1:{server.server_port}/__test.html?{part}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        finished = done.wait(60)
        proc.terminate()
        proc.wait(10)
    if not finished:
        raise SystemExit("The browser did not finish within 60 seconds.")
    for r in results:
        print("ok  " if r["ok"] else "FAIL", r["name"], "" if r["ok"] else f"(got: {r['got']})")
        if not r["ok"] and os.environ.get("GITHUB_ACTIONS"):
            print(f"::error::{r['name']} (got: {r['got']})".replace("\n", " "))
    sys.exit(0 if results and all(r["ok"] for r in results) else 1)


def main():
    """Each half has its own server and browser, so they can run at the same time."""
    halves = [subprocess.Popen([sys.executable, __file__, part], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for part in ("site", "tools")]
    for h in halves:
        print(h.communicate()[0], end="")
    sys.exit(1 if any(h.returncode for h in halves) else 0)


if __name__ == "__main__":
    run(sys.argv[1]) if len(sys.argv) > 1 else main()
