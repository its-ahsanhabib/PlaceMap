"""Check the built site in headless Chrome. Run tools/build.py first. Needs Python 3 and Chrome or Edge."""
import base64
import http.server
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile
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


# The same two parts in each other format: R1 on top turned 90 degrees, C1 on the bottom and do-not-place.
EAGLE = """<?xml version="1.0"?><!DOCTYPE eagle SYSTEM "eagle.dtd"><eagle version="9.6.2"><drawing><board>
<plain><wire x1="0" y1="0" x2="40" y2="0" width="0" layer="20"/><wire x1="40" y1="0" x2="40" y2="30" width="0" layer="20"/><wire x1="40" y1="30" x2="0" y2="30" width="0" layer="20"/><wire x1="0" y1="30" x2="0" y2="0" width="0" layer="20" curve="180"/><hole x="5" y="5" drill="3"/></plain>
<libraries><library name="l"><packages><package name="0805"><smd name="1" x="-1" y="0.5" dx="1" dy="0.5" layer="1"/><pad name="2" x="1" y="0" drill="1"/><wire x1="-1" y1="1" x2="1" y2="1" width="0.2" layer="21"/></package><package name="LOGO"><rectangle x1="0" y1="0" x2="1" y2="1" layer="21"/></package></packages></library></libraries>
<designrules name="d"><param name="rvPadTop" value="0.25"/><param name="rlMinPadTop" value="10mil"/><param name="rlMaxPadTop" value="20mil"/></designrules>
<elements><element name="R1" library="l" package="0805" value="10k" x="10" y="20" rot="R90"><attribute name="MPN" value="ABC"/></element><element name="C1" library="l" package="0805" value="1uF" x="30" y="20" rot="MR90" populate="no"/><element name="U$1" library="l" package="LOGO" value="" x="20" y="5"/></elements>
<signals><signal name="GND"><contactref element="R1" pad="1"/><wire x1="9.5" y1="19" x2="20" y2="10" width="0.3" layer="1"/><via x="20" y="10" extent="1-16" drill="0.4" diameter="0.8"/><polygon width="0.2" layer="16"><vertex x="1" y="1"/><vertex x="39" y="1"/><vertex x="39" y="9"/></polygon></signal></signals></board></drawing></eagle>"""
EASYEDA = json.dumps({"head": {"docType": "3", "editorVersion": "6.5"}, "canvas": "", "shape": [
    "TRACK~1~10~~0 0 100 0 100 100 0 100 0 0~a~0", "TRACK~1~1~GND~30 30 60 60~b~0", "VIA~60~60~2.4~GND~0.6~c~0", "HOLE~10~10~3~h~0",
    'COPPERAREA~1~2~GND~M0 0~1~solid~z~spoke~none~[["M 5 80 L 95 80 L 95 95 L 5 95 Z"]]~0',
    "LIB~30~30~package`0805`Supplier Part`C1234`~90~~r~1~x~0#@$TEXT~P~1~1~0.8~0~~3~~4~R1~M 1 1 L 2 2~~t#@$TEXT~N~1~1~0.8~0~~3~~4~10k~~none~t#@$PAD~RECT~30~30~4~2~1~GND~1~0~~90~p~0~~Y#@$PAD~POLYGON~40~30~4~4~1~~2~0~38 28 42 28 40 32~0~p~0~~Y",
    "LIB~70~70~package`0805`~0~~r~2~x~0#@$TEXT~P~1~1~0.8~0~~4~~4~C1(DNI)~~~t#@$TEXT~N~1~1~0.8~0~~4~~4~1uF~~~t#@$PAD~OVAL~70~70~6~6~11~~1~1.5~~0~p~0~~Y"]})
IBOM = json.dumps({"spec_version": 1, "components": [
    {"ref": "R1", "val": "10k", "footprint": "0805", "layer": "F", "extra_fields": {"MPN": "ABC"}}, {"ref": "C1", "val": "1uF", "footprint": "0805", "layer": "B", "extra_fields": {"DNP": "yes"}}],
    "pcbdata": {"edges_bbox": {"minx": 0, "miny": 0, "maxx": 1000, "maxy": 1000}, "metadata": {"title": "", "revision": "", "company": "", "date": ""},
                "edges": [{"type": "rect", "start": [0, 0], "end": [1000, 1000], "width": 5}],
                "drawings": {"silkscreen": {"F": [{"type": "arc", "width": 5, "svgpath": "M 100 100 A 50 50 0 0 1 200 100"}], "B": []}, "fabrication": {"F": [], "B": []}},
                "footprints": [{"ref": r, "center": [x, 500], "layer": s, "drawings": [], "bbox": {"pos": [x, 500], "relpos": [-50, -20], "size": [100, 40], "angle": 90},
                                "pads": [{"layers": [s], "pos": [x, 450], "size": [60, 30], "angle": 90, "shape": "rect", "type": "smd", "pin1": 1, "net": "GND"}]} for r, x, s in (("R1", 300, "F"), ("C1", 700, "B"))],
                "tracks": {s: [{"start": [300, 450], "end": [500, 500], "width": 10, "net": "GND"}, {"start": [500, 500], "end": [500, 500], "width": 24, "net": "GND", "drillsize": 12}] for s in "FB"},
                "zones": {"F": [], "B": [{"polygons": [[[10, 900], [900, 900], [900, 990]]], "net": "GND"}]}}})

# The same two parts, a header and a via as plain Gerber files: no names inside, and drills without decimal points.
def gerber(apertures, body):
    return "%FSLAX33Y33*%\n%MOMM*%\n" + "".join(f"%ADD{a}*%\n" for a in apertures) + body + "\nM02*\n"


TOP = "D10*\nX10000Y19000D03*\nY21000D03*\nD13*\nX30000Y10000D03*\nD11*\nX32540D03*\n"
GERBERS = {
    "job/plot.GTL": gerber(["10R,0.5X1", "11C,1.6", "12C,0.3", "13R,1.6X1.6", "14C,0.8"], TOP + "D14*\nX20000Y10000D03*\nD12*\nX10000Y19000D02*\nG01X20000Y10000D01*"),
    "job/plot.GBL": gerber(["10R,1X0.5", "11C,1.6", "14C,0.8"], "D10*\nX29000Y20000D03*\nX31000D03*\nD11*\nX30000Y10000D03*\nX32540D03*\nD14*\nX20000D03*\nG36*\nX1000Y1000D02*\nX39000D01*\nY5000D01*\nX1000Y1000D01*\nG37*"),
    "job/plot.GTS": gerber(["10R,0.6X1.1", "11C,1.7", "13R,1.7X1.7"], TOP), "job/plot.GBS": gerber(["10R,1.1X0.6", "11C,1.7"], "D10*\nX29000Y20000D03*\nX31000D03*\nD11*\nX30000Y10000D03*\nX32540D03*"),
    "job/plot.GTO": gerber(["10C,0.2"], "G75*\nD10*\nX5000Y5000D02*\nG03X7000Y5000I1000J0D01*"),
    "job/plot.GM": gerber(["10C,0.1"], "D10*\nX0Y0D02*\nX40000D01*\nY30000D01*\nX0D01*\nY0D01*"),
    "job/plot.TXT": "M48\nMETRIC,LZ\nT01C0.4\nT02C1.0\nT03C3.0\n%\nT01\nX02Y01\nT02\nX03Y01\nX03254\nT03\nX005Y025\nM30\n"}
PLACES = ("Altium Designer Pick and Place Locations\n\nUnits used: mil\n\nDesignator,Comment,Layer,Footprint,Center-X(mil),Center-Y(mil),Rotation\n"
          "R1,10k,TopLayer,0805,393.7008,787.4016,90\nC1,1uF,BottomLayer,0805,1181.1024,787.4016,0\nJ1,HDR,TopLayer,HDR1X2,1231.1024,393.7008,0\n")


NAMED = {"x2.gtl": gerber(["10R,1X0.5"], "%TF.FileFunction,Copper,L1,Top*%\nD10*\n%TO.P,R1,1*%\n%TO.N,GND*%\nX1000Y1000D03*\n%TO.P,R1,2*%\nX3000D03*\n%TO.P,U1,1*%\nX9000D03*")}


def packed(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)
    return out.getvalue()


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
  const lay=v=>$('layout').querySelector('[data-v='+v+']').click();
  const find=q=>{$('q').value=q;$('q').dispatchEvent(new w.Event('input'))},rows=()=>[...D.querySelectorAll('#list tbody tr')].map(r=>[...r.cells].map(c=>c.textContent));
  const option=(box,name)=>[...$(box).querySelectorAll('label')].find(l=>l.textContent===name).firstChild;
  give('pcbFile','small.kicad_pcb',await(await fetch('__small')).arrayBuffer());await until(()=>/small.*6 parts/.test(text('board')));
  check('do-not-place parts are hidden and not counted',/of 5 placed/.test(text('total'))&&/\(1\)/.test(text('dnpl')),text('total')+text('dnpl'));
  set($('hideDnp'),false);check('do-not-place parts can be shown',/of 6 placed/.test(text('total')),text('total'));set($('hideDnp'),true);

  lay('right');check('the pressed layout button follows',$('layout').querySelector('[aria-pressed=true]').dataset.v==='right'&&$('layout').querySelectorAll('[aria-pressed=true]').length===1);check('the table lists the groups',rows().length===4,JSON.stringify(rows()));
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
  for(const v of['steps','right']){lay(v);p.f.height=700;await frame();const l=$('list').getBoundingClientRect(),n=Math.min(l.bottom,700)-l.top;check('the list stays usable in a 700 px window: '+v,n>=150,n+' px')}p.f.height=800;
  $('timer').click();await sleep(1200);$('timer').click();const timed=text('timer');check('the timer counts and pauses',/^Resume 0:00:0[1-9]/.test(timed),timed);
  set($('unit'),'0');check('each board keeps its own ticks and flags',/^2 of 5/.test(text('total'))&&rows().some(r=>r.includes('C2: wrong polarity'))&&text('timer')==='Start timer',text('total')+JSON.stringify(rows()));
  set($('unit'),'del');check('a board can be removed',$('unit').length===2);$('msg').lastElementChild.click();check('removing a board can be undone',$('unit').length===4);
  const code=v=>{give('bomFile','r.csv','Designator,Value\nR10,'+v+'\n')};
  for(const[v,want]of[['4k7',['yellow, violet, red, gold','yellow, violet, black, brown, brown']],['1M',['brown, black, green, gold','brown, black, black, yellow, brown']],['10.2k',['brown, black, red, red, brown']],['0R22',['red, red, silver, gold']],['0',['black']],['1N4148',[]]]){
    code(v);await until(()=>text('val')===v);const got=[...$('bands').children].map(x=>x.textContent);check('colour bands of '+v,$('bands').hidden?!want.length:JSON.stringify(got)===JSON.stringify(want),JSON.stringify(got))}
  give('pcbFile','small.kicad_pcb',await(await fetch('__small')).arrayBuffer());await until(()=>/6 parts$/.test(text('board')));
  check('the batch is remembered',$('unit').length===4&&/^2 of 5/.test(text('total')),text('total'));
  let printed=0;w.print=()=>printed={imgs:D.querySelectorAll('#sheet img').length,rows:D.querySelectorAll('#sheet tbody tr').length,ok:[...D.querySelectorAll('#sheet img')].every(i=>i.naturalWidth>300)};
  $('printBtn').click();check('Print opens from the More menu',$('print').open);$('print').close();$('printTop').click();check('Print opens from the top bar',$('print').open);$('prEach').checked=true;$('prGo').click();await until(()=>printed);check('the assembly sheet has both sides, every row and its pictures',printed&&printed.rows===rows().length&&printed.imgs>=2+rows().length&&printed.ok,JSON.stringify(printed));
  let blob;w.URL.createObjectURL=b=>{blob=b;return'#'};$('csv').click();const csv=await blob.text();
  check('the BOM exports',/Designator,Value,Footprint/.test(csv)&&csv.includes('"R1, R3",10k'),csv);
  give('bomFile','small_bom.csv',csv);await until(()=>/BOM added/.test(text('board')));check('an exported BOM loads again',rows().length===4&&/All 5 parts/.test(text('msg')),text('msg'));
  give('bomFile','dnp.csv','Designator,Value,DNP\nR1,10k,\nR2,4k7,DNP\n');await until(()=>/\(2\)/.test(text('dnpl')));check('a DNP column in the BOM counts',/of 1 placed/.test(text('total')),text('total'));
  give('pcbFile','small.kicad_pcb',await(await fetch('__small')).arrayBuffer());await until(()=>/6 parts$/.test(text('board')));

  /* Other formats. Positions are worked out by hand from the files above; the Y axis points down. */
  const near=(d,x,y,a)=>!!d&&Math.abs(d[1]-x)<.002&&Math.abs(d[2]-y)<.002&&(a==null||Math.abs(((d[5]-a)%180+180)%180)<.01),read=async f=>w.eval('PlaceMap').readPcb(await(await fetch('__f/'+f)).arrayBuffer(),f.replace(/_/g,'.'));
  for(const[f,r1,c1]of[['a_brd',[9.5,-19,90],[30.5,-19,90]],['b_json',[7.62,7.62,90],[17.78,17.78]],['c_json',[7.62,11.43,90],[17.78,11.43,90]]]){
    let b;try{b=await read(f)}catch(e){check('reads '+f,false,e.stack);continue}const P=Object.fromEntries(b.parts.map(p=>[p.r.slice(0,2),p]));
    check(b.kind+': parts, sides and values',b.parts.length===2&&P.R1?.s==='T'&&P.C1?.s==='B'&&P.R1.v==='10k'&&!!P.R1.n&&!b.guess,JSON.stringify(b.parts.map(p=>[p.r,p.s,p.v,p.n])));
    check(b.kind+': pads are in place',near(P.R1.pads[0],...r1)&&near(P.C1.pads[0],...c1)&&P.R1.pads[0][9]===1,JSON.stringify([P.R1.pads,P.C1.pads]));
    check(b.kind+': nets, tracks, vias and zones',b.nets[P.R1.pads[0][10]]==='GND'&&b.tracks.some(t=>t[2]>=0)&&b.vias.length===1&&b.zones.length===1&&b.zones[0][0]==='B',JSON.stringify([b.nets,b.tracks,b.vias,b.zones]));
    give('pcbFile',f.replace('_','.'),await(await fetch('__f/'+f)).arrayBuffer());await until(()=>new RegExp('^'+f.replace('_','.')+', 2 parts').test(text('board')));
    check(b.kind+': opens, and do-not-place is found',/of 1 placed/.test(text('total')),text('board')+' '+text('total'))}
  const eb=await read('a_brd');check('Eagle: ring from the design rules, curved edge, hole and logo',Math.abs(eb.parts[1].pads[1][3]-1.508)<.002&&eb.box[0]<-14&&eb.free.length===1&&eb.silk.length===1,JSON.stringify([eb.parts[1].pads[1],eb.box,eb.free.length,eb.silk.length]));
  /* Gerber sets. The zip has everything; then the same without the placement file, which is added last. */
  const G=()=>/^plot, 3 parts/.test(text('board'));give('pcbFile','all.zip',await(await fetch('__f/g_all')).arrayBuffer());await until(G);
  check('Gerber zip: parts, values and BOM',G()&&/BOM added/.test(text('board'))&&/of 3 placed/.test(text('total'))&&/matched by position/.test(text('msg')),text('board')+' '+text('msg'));
  const zf=await w.eval('PlaceMap').zipFiles(new w.File([await(await fetch('__f/g_all')).arrayBuffer()],'all.zip')),gs=(await w.eval('PlaceMap').gerberSets(zf)).sets[0],gb=w.eval('PlaceMap').gerberBoard(gs.set,gs.tabs,'x'),gp=Object.fromEntries(gb.parts.map(p=>[p.r,p]));
  const has=(p,x,y)=>p.pads.some(d=>near(d,x,y));
  check('Gerber: pads go to the right parts',gp.R1.pads.length===2&&has(gp.R1,10,-19)&&has(gp.R1,10,-21)&&gp.R1.s==='T'&&gp.C1.pads.length===2&&has(gp.C1,29,-20)&&gp.C1.s==='B'&&gp.J1.pads.length===2&&gp.J1.pads.every(d=>d[6]==='A'&&d[7]===1),JSON.stringify(gb.parts.map(p=>[p.r,p.s,p.pads])));
  check('Gerber: edge, track, via, hole, zone and arc',gb.box.join()==='0,-30,40,0'&&gb.tracks.length===1&&gb.vias.length===1&&gb.vias[0][3]===.4&&gb.free.length===1&&gb.free[0][7]===3&&gb.zones.length===1&&gb.silk[0].length>10&&Math.abs(Math.max(...gb.silk[0].filter((_,i)=>i>2&&i%2))+4)<.01,JSON.stringify([gb.box,gb.tracks,gb.vias,gb.free,gb.zones.length,gb.silk]));
  give('pcbFile','small.kicad_pcb',await(await fetch('__small')).arrayBuffer());await until(()=>/6 parts$/.test(text('board')));
  give('pcbFile','bare.zip',await(await fetch('__f/g_bare')).arrayBuffer());await until(()=>/pick-and-place/.test(text('msg')));check('Gerbers alone ask for the placement file',/open the pick-and-place file/.test(text('msg'))&&/^small/.test(text('board')),text('msg')+' '+text('board'));
  give('bomFile','places.csv',await(await fetch('__f/g_pos')).arrayBuffer());await until(G);check('the placement file completes the board',G(),text('board')+' '+text('msg'));
  give('pcbFile','x2.zip',await(await fetch('__f/g_x2')).arrayBuffer());await until(()=>/^x2, 2 parts/.test(text('board')));check('Gerbers that name their parts open alone',/^x2, 2 parts/.test(text('board')),text('board')+' '+text('msg'));
  /* Altium's fixed-width table: headings one space apart, names with spaces, quoted text. */
  const tb=await w.eval('PlaceMap').readPlaces(new TextEncoder().encode('Altium Designer Pick and Place Locations\nUnits used: mil\n\nDesignator Comment  Layer       Footprint Center-X(mil) Center-Y(mil) Rotation Description\nTP 1       PAD      TopLayer    TP_1MM    -868.702      817.000       90       "TEST, POINT"\nC2         1uF 50V  BottomLayer CAP0805   1000.000      -20.000       0        "CAP"\n').buffer,'Pick Place for x.txt');
  check('an Altium text table with spaces in names is read',tb&&tb.u===.0254&&tb.rows.length===2&&tb.rows[0].r==='TP 1'&&tb.rows[0].x===-868.702&&tb.rows[1].v==='1uF 50V'&&tb.rows[1].s==='B'&&tb.rows[1].y===-20,JSON.stringify(tb));

  /* Variants of an Altium project, tied to the parts by name here. */
  give('pcbFile','small.kicad_pcb',await(await fetch('__small')).arrayBuffer());await until(()=>/6 parts$/.test(text('board')));check('no variant list without variants',$('varSel').hidden);
  give('pcbFile','x.PrjPcb','[Design]\r\nCurrentVariant=Lite\r\n[Document1]\r\nDocumentPath=a\\small.PcbDoc\r\n[ProjectVariant1]\r\nDescription=Lite\r\nVariationCount=2\r\nVariation1=Designator=R1|UniqueId=\\AAA|Kind=1|AlternatePart=\r\nVariation2=Designator=R2|UniqueId=\\BBB|Kind=2|AlternatePart=RC22K\r\nParamVariation1=ParameterName=Comment|VariantValue=22k\r\nParamDesignator1=R2\r\n[ProjectVariant2]\r\nDescription=Full\r\nVariation1=Designator=R3|UniqueId=\\CCC|Kind=1|AlternatePart=\r\n[Generic]\r\nx=1\r\n');
  await until(()=>/Variant Lite/.test(text('msg')));find('R2');check('a variant leaves parts out and changes values',/of 4 placed/.test(text('total'))&&/1 left out, 1 with another value/.test(text('msg'))&&text('val')==='22k',text('total')+' '+text('msg')+' '+text('val'));
  set($('varSel'),'1');find('R2');check('another variant can be chosen',/of 4 placed/.test(text('total'))&&/Full: 1 left out/.test(text('msg'))&&text('val')==='4k7',text('total')+' '+text('msg')+' '+text('val'));
  set($('varSel'),'-1');check('without a variant all parts are back',/of 5 placed/.test(text('total')),text('total'));find('');
  give('pcbFile','old.brd','\x10\x80binary');await until(()=>/Eagle 6/.test(text('msg')));check('an old Eagle file is explained',/Eagle 6/.test(text('msg')),text('msg'));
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
  lay('steps');await frame();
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
  /* Drag each border and check that its panel follows, is remembered, and goes back. */
  const box=q=>D.querySelector(q).getBoundingClientRect(),drag=(id,dx,dy)=>{const e=$(id),r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;for(const[t,a,b]of[['pointerdown',0,0],['pointermove',dx,dy],['pointerup',dx,dy]])e.dispatchEvent(new w.PointerEvent(t,{pointerId:1,clientX:x+a,clientY:y+b,bubbles:true}))};
  for(const[v,id,q,k,dx,dy,by]of[['steps','spMain','aside','width',-90,0,90],['steps','spLens','#lens','height',0,40,40],['right','spMain','aside','width',60,0,-60],['below','spMain','aside','height',0,-50,50],['below','spLeft','.now','width',70,0,70],['only','spLeft','.now','width',-50,0,-50],['only','spLens','#lens','height',0,30,30]]){
    lay(v);await frame();const a=box(q)[k];drag(id,dx,dy);await frame();const b=box(q)[k];lay(v==='steps'?'only':'steps');lay(v);await frame();const c=box(q)[k];$(id).dispatchEvent(new w.MouseEvent('dblclick'));await frame();
    check('dragging '+id+' resizes its panel: '+v,Math.abs(b-a-by)<2&&Math.abs(c-b)<1&&Math.abs(box(q)[k]-a)<1,[a,b,c,box(q)[k]].join(' '))}
  lay('steps');drag('spMain',-5000,0);await frame();check('the board never disappears',box('#map').width>=239,box('#map').width);$('spMain').dispatchEvent(new w.MouseEvent('dblclick'));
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
  check('the first visit shows the start screen',await until(()=>!p.$('start').hidden)&&p.text('board')==='No board yet'&&!p.$('closeBtn').offsetWidth,p.text('board'));
  p.$('layout').querySelector('[data-v=only]').click();const sr=p.$('startDemo').getBoundingClientRect();check('Show demo can be seen in the table layout',sr.height>30&&sr.bottom<800,sr.bottom);p.$('layout').querySelector('[data-v=steps]').click();
  p.$('startDemo').click();check('Show demo opens the demo board',await until(()=>/pic_programmer.*\d+ parts/.test(p.text('board'))),p.text('board'));
  check('a part is selected',/^[A-Z]+\d+$/.test(p.text('ref')),p.text('ref'));
  p.$('ok').click();check('ticking a part counts it',/^1 of \d+ placed/.test(p.text('total')),p.text('total'));
  const side=p.$('sT').getAttribute('aria-pressed');p.$(side==='true'?'sB':'sT').click();check('the board turns over',p.$('sT').getAttribute('aria-pressed')!==side);
  p.$('aboutBtn').click();check('About credits the author',p.$('about').open&&/Erfan Mahmud Tushar/.test(p.text('about')));
  await p.f.contentDocument.fonts.ready;check('the bundled font loads',[...p.f.contentDocument.fonts].some(f=>f.family.includes('Barlow')&&f.status==='loaded'));
  const reg=await Promise.race([navigator.serviceWorker.ready,sleep(15000)]);check('the offline worker starts',reg&&reg.active);
  await fetch('/__down');p.f.remove();p=await open('./');
  check('the demo is not opened by itself next time',await until(()=>!p.$('start').hidden)&&p.text('board')==='No board yet',p.text('board'));p.$('startDemo').click();
  check('the website works offline',await until(()=>/pic_programmer.*\d+ parts/.test(p.text('board'))),p.text('board'));
  let page;p.f.contentWindow.URL.createObjectURL=b=>{page=b;return'#'};p.$('shareBtn').click();p.$('shSave').click();await until(()=>page);const h=page?await page.text():'';
  check('the website shares a page offline, fonts included',/id="shared" type="text\/plain">H4sI/.test(h)&&h.includes('data:font/woff2')&&!h.includes('id="demoBtn"'),h.length);p.f.remove();
  await fetch('/__up').catch(()=>{});for(const r of await navigator.serviceWorker.getRegistrations())await r.unregister();
  p=await open('PlaceMap_portable.html');
  check('the portable page shows the start screen',await until(()=>!p.$('start').hidden),p.text('board'));check('the portable page has no website links',!p.$('demoBtn')&&!p.$('startDemo'));p.f.remove();
  p=await open('./');await until(()=>!p.$('start').hidden);{const t=new p.f.contentWindow.DataTransfer();t.items.add(new p.f.contentWindow.File([await(await fetch('__small')).arrayBuffer()],'small.kicad_pcb'));p.$('pcbFile').files=t.files;p.$('pcbFile').dispatchEvent(new p.f.contentWindow.Event('change'))}
  await until(()=>/small.*6 parts/.test(p.text('board')));check('an own board hides Show demo',p.$('start').hidden);p.$('demoBtn').click();await until(()=>/^pic_/.test(p.text('board')));p.f.remove();
  p=await open('./');check('the next visit opens the last own board, not the demo',await until(()=>/small.*6 parts/.test(p.text('board')))&&p.$('start').hidden,p.text('board'));
  p.$('ok').click();const tk=p.text('total');p.$('closeBtn').click();await until(()=>!p.$('msg').hidden);check('Close board goes back to the start screen',!p.$('start').hidden&&p.text('board')==='No board yet'&&!p.$('closeBtn').offsetWidth&&p.$('shareBtn').disabled&&p.$('printTop').disabled,p.text('board'));
  p.$('msg').lastElementChild.click();check('closing can be undone, with its ticks',/small.*6 parts/.test(p.text('board'))&&p.text('total')===tk&&/^1 of/.test(tk),tk+' / '+p.text('total'));await sleep(200);p.f.remove();
  p=await open('./');check('an undone close still reopens the board',await until(()=>/small.*6 parts/.test(p.text('board'))),p.text('board'));p.$('closeBtn').click();await until(()=>!p.$('msg').hidden);await sleep(200);p.f.remove();
  p=await open('./');check('a closed board does not come back',await until(()=>!p.$('start').hidden)&&p.text('board')==='No board yet',p.text('board'));p.f.remove();
  p=await open('__launcher.html');
  check('the launcher page loads board and BOM',await until(()=>/\d+ parts, BOM added/.test(p.text('board'))),p.text('board'));check('a launcher page has no Close button',p.$('closeBtn').hidden);check('only BOM parts are counted',/of 3 placed/.test(p.text('total')),p.text('total'));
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
        if self.path.startswith("/__f/"):
            data = {"a_brd": EAGLE, "b_json": EASYEDA, "c_json": IBOM, "g_pos": PLACES, "g_bare": packed(GERBERS), "g_x2": packed(NAMED),
                    "g_all": packed({**GERBERS, "job/Pick Place.csv": PLACES, "job/bom.csv": "Designator,Value\nR1,10k\nC1,1uF\nJ1,HDR\n"})}[self.path[5:]]
            return self.send(data if isinstance(data, bytes) else data.encode())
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
