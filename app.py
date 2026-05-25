import csv, json, os, re, uuid, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd
import yaml
from flask import Flask, jsonify, render_template_string, request, send_from_directory
from pypdf import PdfReader
from werkzeug.utils import secure_filename

APP_NAME='Agentic Hardware Checker + Part-DB + EDS Export'
BASE=Path(__file__).resolve().parent; UP=BASE/'uploads'; REP=BASE/'reports'; CHK=BASE/'checklist_rules'
for d in (UP,REP,CHK): d.mkdir(exist_ok=True)
ALLOWED={'.pdf','.xls','.xlsx','.csv','.txt','.net','.xml','.qcv'}
POWER_PAT=[r'^\+?\d+V\d*$',r'^\+?\d+\.\d+V$',r'^VBUS',r'^VBAT',r'^VIN',r'^VCC',r'^VDD',r'^VUSB',r'^VSYS',r'^3V3',r'^1V8',r'^2V5',r'^5V',r'^12V',r'^BAT',r'^\+',r'.*PWR.*',r'.*POWER.*']
GND_PAT=[r'^GND$',r'^DGND$',r'^AGND$',r'^PGND$',r'^GNDA$']
PIN_MAPS={'MIC5305YMLTR':{'1':'EN','2':'GND','3':'BYP','4':'VOUT','5':'ADJ','6':'VIN','7':'EPAD'},'MIC5305':{'1':'EN','2':'GND','3':'BYP','4':'VOUT','5':'ADJ','6':'VIN','7':'EPAD'}}
IN_PINS={'VIN','IN','VDD','VCC','VBUS','VBAT','BAT','PVIN','AVIN'}; OUT_PINS={'VOUT','OUT','REGOUT'}; GND_PINS={'GND','PGND','AGND','EPAD'}
POWER_WORDS=['regulator','ldo','buck','boost','charger','pmic','dc-dc','dcdc','converter','power switch','load switch','battery charger','linear regulator']
app=Flask(__name__); app.config['MAX_CONTENT_LENGTH']=200*1024*1024

HTML=r"""
<!doctype html><html><head><title>Agentic Hardware Checker</title><script src="https://cdn.jsdelivr.net/npm/d3@7"></script><style>
body{margin:0;background:#071019;color:#e5e7eb;font-family:Arial,sans-serif}.wrap{max-width:1440px;margin:auto;padding:24px}.sub{color:#9ca3af}.card{background:#111827;border:1px solid #1f2937;border-radius:16px;padding:20px;margin:0 0 18px}input{display:block;margin:8px 0 18px;color:#d1d5db}button{background:#2563eb;color:#fff;border:0;border-radius:10px;padding:12px 18px;font-weight:700}.badge{display:inline-block;padding:4px 8px;border-radius:999px;background:#312e81;color:#c7d2fe;font-size:12px;margin:3px}.grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}table{width:100%;border-collapse:collapse;font-size:13px}th,td{border-bottom:1px solid #1f2937;padding:8px;vertical-align:top}th{color:#93c5fd;text-align:left}pre{white-space:pre-wrap;background:#020617;border-radius:12px;padding:14px;color:#d1d5db;overflow:auto}a{color:#60a5fa}.PASS{color:#34d399}.WARN{color:#fbbf24}.FAIL{color:#f87171}.MANUAL{color:#93c5fd}.INFO{color:#c4b5fd}#graph{width:100%;height:650px;background:#020617;border:1px solid #1f2937;border-radius:16px}.link{fill:none;stroke:#7c3aed;stroke-width:2;stroke-dasharray:6 6}.node text{fill:#f9fafb;font-size:12px}.node rect{stroke-width:1.5px;rx:12}
</style></head><body><div class="wrap"><h1>Agentic Hardware Checker + Part-DB + Electronic Datasheets</h1><div class="sub">PDF/BOM/netlist → ERC + checklist + datasheet extraction + EDS JSON + Part-DB import bundle.</div>
<div class="card"><form method="post" action="/analyze" enctype="multipart/form-data"><label>Schematic PDF <b>required</b></label><input type="file" name="schematic_pdf" accept=".pdf" required><label>BOM Excel / CSV <b>required</b></label><input type="file" name="bom_file" accept=".xls,.xlsx,.csv" required><label>Netlist QCV / XML / NET / CSV / TXT <b>optional but recommended</b></label><input type="file" name="netlist_file" accept=".qcv,.xml,.net,.csv,.txt"><label>Datasheet PDFs <b>optional, multiple allowed</b></label><input type="file" name="datasheet_files" accept=".pdf" multiple><button type="submit">Analyze + Export Part-DB / EDS Bundle</button></form></div>
{% if result %}<div class="card"><span class="badge">Session {{ result.session_id }}</span><span class="badge">{{ result.summary.bom_components }} BOM refs</span><span class="badge">{{ result.summary.netlist_components }} netlist refs</span><span class="badge">{{ result.summary.total_nets }} nets</span><span class="badge">{{ result.summary.datasheets }} datasheets</span><span class="badge">{{ result.status_counts.PASS }} pass</span><span class="badge">{{ result.status_counts.WARN }} warn</span><span class="badge">{{ result.status_counts.FAIL }} fail</span><span class="badge">{{ result.status_counts.MANUAL }} manual</span><p><a href="/reports/{{ result.session_id }}/report.json">JSON report</a> | <a href="/reports/{{ result.session_id }}/bundle.zip">Full export ZIP</a> | <a href="/reports/{{ result.session_id }}/partdb/partdb_parts.csv">Part-DB CSV</a> | <a href="/reports/{{ result.session_id }}/partdb/partdb_parts.json">Part-DB JSON</a></p></div>
<div class="card"><h2>Repo / Library Paths</h2><pre>{{ result.repo_paths_text }}</pre></div>
  <div class="card"><h2>BOM and Symbol Checklist</h2>
    <table><tr><th>Status</th><th>Category</th><th>Check</th><th>Evidence</th><th>Recommendation</th></tr>
    {% for c in result.bom_symbol_checks %}
      <tr><td class="{{c.status}}">{{c.status}}</td><td>{{c.category}}</td><td>{{c.title}}</td><td>{{c.evidence}}</td><td>{{c.recommendation}}</td></tr>
    {% endfor %}
    </table>
  </div>

{% if result.has_netlist %}<div class="card"><h2>Power Tree Graph</h2><div id="graph"></div></div>{% endif %}
<div class="card"><h2>Part-DB / Electronic Datasheet Export</h2><table><tr><th>Status</th><th>Category</th><th>Check</th><th>Evidence</th><th>Recommendation</th></tr>{% for c in result.db_checks %}<tr><td class="{{c.status}}">{{c.status}}</td><td>{{c.category}}</td><td>{{c.title}}</td><td>{{c.evidence}}</td><td>{{c.recommendation}}</td></tr>{% endfor %}</table></div>
<div class="card"><h2>ERC Checks</h2><table><tr><th>Status</th><th>Category</th><th>Check</th><th>Evidence</th><th>Recommendation</th></tr>{% for c in result.erc_checks %}<tr><td class="{{c.status}}">{{c.status}}</td><td>{{c.category}}</td><td>{{c.title}}</td><td>{{c.evidence}}</td><td>{{c.recommendation}}</td></tr>{% endfor %}</table></div>
<div class="grid"><div class="card"><h2>Schematic Checklist</h2><table><tr><th>Status</th><th>Category</th><th>Check</th><th>Evidence</th><th>Recommendation</th></tr>{% for c in result.schematic_checks %}<tr><td class="{{c.status}}">{{c.status}}</td><td>{{c.category}}</td><td>{{c.title}}</td><td>{{c.evidence}}</td><td>{{c.recommendation}}</td></tr>{% endfor %}</table></div><div class="card"><h2>Layout Checklist</h2><table><tr><th>Status</th><th>Category</th><th>Check</th><th>Evidence</th><th>Recommendation</th></tr>{% for c in result.layout_checks %}<tr><td class="{{c.status}}">{{c.status}}</td><td>{{c.category}}</td><td>{{c.title}}</td><td>{{c.evidence}}</td><td>{{c.recommendation}}</td></tr>{% endfor %}</table></div></div>
<div class="card"><h2>Normalized Components / Specifications</h2><table><tr><th>Ref</th><th>MPN</th><th>Description</th><th>Package</th><th>Footprint</th><th>Symbol</th><th>Datasheet</th><th>Parameters</th></tr>{% for p in result.part_table %}<tr><td>{{p.ref}}</td><td>{{p.mpn}}</td><td>{{p.description}}</td><td>{{p.package}}</td><td>{{p.footprint}}</td><td>{{p.symbol}}</td><td>{{p.datasheet}}</td><td>{{p.parameters}}</td></tr>{% endfor %}</table></div>
{% if result.has_netlist %}<script>const graphData={{ result.graph_json|safe }};const c=document.getElementById('graph'),w=c.clientWidth,h=c.clientHeight;const svg=d3.select('#graph').append('svg').attr('width',w).attr('height',h),g=svg.append('g');svg.call(d3.zoom().scaleExtent([.2,3]).on('zoom',e=>g.attr('transform',e.transform)));const sim=d3.forceSimulation(graphData.nodes).force('link',d3.forceLink(graphData.links).id(d=>d.id).distance(185)).force('charge',d3.forceManyBody().strength(-900)).force('center',d3.forceCenter(w/2,h/2)).force('collision',d3.forceCollide().radius(100));const link=g.append('g').selectAll('path').data(graphData.links).join('path').attr('class','link');const node=g.append('g').selectAll('g').data(graphData.nodes).join('g').attr('class','node').call(d3.drag().on('start',(e,d)=>{if(!e.active)sim.alphaTarget(.25).restart();d.fx=d.x;d.fy=d.y}).on('drag',(e,d)=>{d.fx=e.x;d.fy=e.y}).on('end',(e,d)=>{if(!e.active)sim.alphaTarget(0);d.fx=null;d.fy=null}));node.append('rect').attr('x',-88).attr('y',-38).attr('width',176).attr('height',76).attr('fill',d=>d.kind==='source'?'#172554':d.kind==='regulator'?'#064e3b':d.kind==='rail'?'#3b0764':'#111827').attr('stroke',d=>d.kind==='source'?'#3b82f6':d.kind==='regulator'?'#10b981':d.kind==='rail'?'#a855f7':'#f59e0b');node.append('text').attr('text-anchor','middle').attr('y',-10).style('font-weight','700').text(d=>d.label);node.append('text').attr('text-anchor','middle').attr('y',12).style('fill','#9ca3af').text(d=>d.subtitle||d.kind);node.append('title').text(d=>JSON.stringify(d,null,2));sim.on('tick',()=>{link.attr('d',d=>{const dx=d.target.x-d.source.x,dy=d.target.y-d.source.y,dr=Math.sqrt(dx*dx+dy*dy)*1.2;return `M${d.source.x},${d.source.y}A${dr},${dr} 0 0,1 ${d.target.x},${d.target.y}`});node.attr('transform',d=>`translate(${d.x},${d.y})`)});</script>{% endif %}{% endif %}</div></body></html>
"""

def clean(v:Any)->str: return '' if v is None else str(v).strip()
def norm_net(n:Any)->str: return clean(n).strip("'\"").replace('/','').replace(' ','_').upper()
def ref_prefix(r:str)->str:
    m=re.match(r'^[A-Z]+',clean(r).upper()); return m.group(0) if m else ''
def is_ground(n): return any(re.match(p,norm_net(n),re.I) for p in GND_PAT)
def is_power(n):
    nn=norm_net(n); return (not is_ground(nn)) and (not nn.startswith('$')) and any(re.match(p,nn,re.I) for p in POWER_PAT)
def is_cap(r): return ref_prefix(r)=='C'
def is_res(r): return ref_prefix(r)=='R'
def is_conn(r): return ref_prefix(r) in {'J','P','CONN'}
def chk(st,cat,title,evid,rec): return {'status':st,'category':cat,'title':title,'evidence':evid,'recommendation':rec}

def detect_col(df,cands):
    lower={str(c).strip().lower():c for c in df.columns}
    for cand in cands:
        if cand.lower() in lower: return lower[cand.lower()]
    for c in df.columns:
        if any(cand.lower() in str(c).strip().lower() for cand in cands): return c
    return None

def split_refs(s):
    out=[]
    for part in re.split(r'[,;\s]+',clean(s)):
        if not part: continue
        m=re.match(r'^([A-Za-z]+)(\d+)-([A-Za-z]*)(\d+)$',part)
        if m:
            p1,n1,p2,n2=m.groups(); p2=p2 or p1
            if p1.upper()==p2.upper(): out += [f'{p1.upper()}{i}' for i in range(int(n1),int(n2)+1)]
            else: out.append(part.upper())
        else: out.append(part.upper())
    return out

def save_upload(fs,prefix,required=True):
    if fs is None or not fs.filename:
        if required: raise ValueError(f'Missing file: {prefix}')
        return None
    filename=secure_filename(fs.filename)
    if Path(filename).suffix.lower() not in ALLOWED: raise ValueError(f'Unsupported file: {filename}')
    p=UP/f'{prefix}_{uuid.uuid4().hex}_{filename}'; fs.save(p); return p

def pdf_text(path,max_pages=30):
    try:
        r=PdfReader(str(path)); return '\n'.join((p.extract_text() or '') for p in r.pages[:max_pages])
    except Exception as e: return f'PDF text extraction failed: {e}'

def read_bom(path):
    df=pd.read_excel(path) if path.suffix.lower() in {'.xls','.xlsx'} else pd.read_csv(path); df.columns=[str(c).strip() for c in df.columns]
    cols={
        'ref':detect_col(df,['ref designator','refdes','reference','designator','ref']),
        'mpn':detect_col(df,['mfg part number','mpn','manufacturer part','part number','manufacturer_part_number']),
        'value':detect_col(df,['value','comment','rating']),
        'description':detect_col(df,['description','desc','part description']),
        'footprint':detect_col(df,['footprint','package','pcb footprint','pattern']),
        'symbol':detect_col(df,['symbol','schematic symbol','kicad symbol']),
        'package':detect_col(df,['package','case','package/case','housing']),
        'quantity':detect_col(df,['quantity','qty'])}
    if not cols['ref']: raise ValueError(f'Cannot detect Ref Designator column. Found: {list(df.columns)}')
    rows=[]
    for _,row in df.iterrows():
        for ref in split_refs(row.get(cols['ref'],'')):
            rows.append({k:(ref if k=='ref' else clean(row.get(v,'')) if v else '') for k,v in cols.items()})
    out=pd.DataFrame(rows)
    if out.empty: raise ValueError('BOM parsed but no reference designators found.')
    return out.drop_duplicates(subset=['ref'])

def parse_netlist(path):
    if path is None: return []
    if path.suffix.lower()=='.qcv': return parse_qcv(path)
    if path.suffix.lower()=='.xml':
        x=parse_xml(path)
        if x: return x
    if path.suffix.lower()=='.csv':
        c=parse_net_csv(path)
        if c: return c
    return parse_qcv(path) or parse_text_net(path)

def parse_qcv(path):
    con=[]
    for line in path.read_text(errors='ignore').splitlines():
        m=re.match(r"^\s*NET\s*:\s*'([^']+)'\s*(.*)$",line.strip(),re.I)
        if not m: continue
        net=norm_net(m.group(1))
        for tok in re.split(r'[\s,]+',m.group(2)):
            pm=re.match(r'^([A-Za-z]+[0-9]+)[\.\-:/]([A-Za-z0-9_]+)$',tok.strip())
            if pm:
                ref,pin=pm.groups(); con.append({'ref':ref.upper(),'pin':pin,'pin_name':pin,'net':net})
    return con

def parse_xml(path):
    con=[]
    try:
        root=ET.parse(path).getroot()
        for net in root.findall('.//net'):
            nn=norm_net(net.attrib.get('name',''))
            for node in net.findall('.//node'):
                ref=clean(node.attrib.get('ref','')).upper(); pin=clean(node.attrib.get('pin','')); pn=clean(node.attrib.get('pinfunction','')) or pin
                if ref and nn: con.append({'ref':ref,'pin':pin,'pin_name':pn,'net':nn})
    except Exception: pass
    return con

def parse_net_csv(path):
    df=pd.read_csv(path); df.columns=[str(c).strip() for c in df.columns]
    rc=detect_col(df,['ref','refdes','component','designator']); pc=detect_col(df,['pin','pin_number','number']); pnc=detect_col(df,['pin_name','pinfunction','function','name']); nc=detect_col(df,['net','net_name','signal'])
    if not rc or not nc: return []
    out=[]
    for _,row in df.iterrows():
        ref=clean(row.get(rc,'')).upper(); net=norm_net(row.get(nc,'')); pin=clean(row.get(pc,'')) if pc else ''; pn=clean(row.get(pnc,'')) if pnc else pin
        if ref and net: out.append({'ref':ref,'pin':pin,'pin_name':pn,'net':net})
    return out

def parse_text_net(path):
    con=[]
    for line in path.read_text(errors='ignore').splitlines():
        tokens=re.split(r'[\s,]+',line.strip()); net=None
        for t in tokens[:3]:
            if is_power(t) or t.startswith('$'): net=norm_net(t.strip(':')); break
        if not net: continue
        for tok in tokens:
            m=re.match(r'^([A-Za-z]+[0-9]+)[\.\-:/]([A-Za-z0-9_]+)$',tok)
            if m:
                ref,pin=m.groups(); con.append({'ref':ref.upper(),'pin':pin,'pin_name':pin,'net':net})
    return con

def apply_pin_maps(con,bom):
    by={r['ref'].upper():r for _,r in bom.iterrows()}
    for c in con:
        mpn=clean(by.get(c['ref'],{}).get('mpn','')).upper()
        for key,map_ in PIN_MAPS.items():
            if key.upper() in mpn: c['pin_name']=map_.get(str(c['pin']),c['pin_name']); break
    return con

PARAM_PAT={
 'input_voltage':r'(?:input voltage|supply voltage|vin|vdd)\s*[:=]?\s*([0-9.+\-]+)\s*(?:to|-|–)?\s*([0-9.+\-]*)\s*(V)',
 'output_current':r'(?:output current|load current|iout)\s*[:=]?\s*([0-9.+\-]+)\s*(mA|A)',
 'dropout_voltage':r'(?:dropout voltage|vdrop|dropout)\s*[:=]?\s*([0-9.+\-]+)\s*(mV|V)',
 'temperature':r'(?:operating temperature|temperature range|ambient temperature)\s*[:=]?\s*([\-0-9]+)\s*(?:to|-|–)\s*([+0-9]+)\s*°?\s*C'}

def extract_ds(path):
    text=pdf_text(path,12); compact=re.sub(r'\s+',' ',text); info={'filename':path.name,'text_preview':compact[:1200],'parameters':{},'pins':[],'packages':[]}
    for name,pat in PARAM_PAT.items():
        m=re.search(pat,compact,re.I)
        if m: info['parameters'][name]=' '.join([g for g in m.groups() if g]).strip()
    seen=set()
    for line in text.splitlines():
        lc=re.sub(r'\s+',' ',line).strip(); m=re.match(r'^(\d{1,3})\s+([A-Za-z0-9_/\-+]+)\s+(.{2,80})$',lc)
        if m:
            num,name,desc=m.groups(); key=(num,name.upper())
            if key not in seen and name.upper() not in {'TABLE','FIGURE','PAGE'}:
                info['pins'].append({'terminalIdentifier':num,'name':name,'description':desc}); seen.add(key)
            if len(info['pins'])>=80: break
    for pkg in re.findall(r'\b(QFN|DFN|SOIC|SOT-?23|MSOP|TSSOP|LGA|BGA|QFP|SOP|0402|0603|0805)[A-Z0-9\-\s]*\b',compact,re.I):
        if pkg.upper() not in info['packages']: info['packages'].append(pkg.upper())
    return info

def match_ds(bom,dss):
    matches={}
    for _,row in bom.iterrows():
        terms=[clean(row.get('mpn','')),clean(row.get('value','')),clean(row.get('description',''))]; terms=[t for t in terms if len(t)>=4]
        for ds in dss:
            hay=(ds['filename']+' '+ds.get('text_preview','')).upper()
            if any(t.upper() in hay for t in terms): matches[row['ref']]=ds; break
    return matches

def connected_refs(df,net): return [] if df.empty else sorted(df[df['net']==net]['ref'].unique().tolist())
def detect_power(bom,df):
    by={r['ref'].upper():r for _,r in bom.iterrows()}; refs=sorted(set(bom['ref'].astype(str).str.upper()) | (set(df['ref']) if not df.empty else set())); out={}
    for ref in refs:
        b=by.get(ref,{}); txt=' '.join([ref,clean(b.get('mpn','')),clean(b.get('description','')),clean(b.get('value',''))]).lower(); reasons=[]
        if any(w in txt for w in POWER_WORDS): reasons.append('BOM keyword')
        if any(k.upper() in clean(b.get('mpn','')).upper() for k in PIN_MAPS): reasons.append('known pin map')
        if not df.empty:
            pins=set(df[df['ref']==ref]['pin_name'].astype(str).str.upper())
            if pins & IN_PINS and pins & OUT_PINS: reasons.append('input/output pins')
        if reasons: out[ref]={'reason':'; '.join(reasons)}
    return out

def infer_nets(df,power):
    kinds={}
    if df.empty: return kinds
    for net in sorted(df['net'].unique()):
        if is_ground(net): kinds[net]='ground'
        elif is_power(net): kinds[net]='named_power'
    for ref in power:
        for _,row in df[df['ref']==ref].iterrows():
            pn=clean(row['pin_name']).upper(); net=row['net']
            if pn in IN_PINS: kinds[net]='regulator_input'
            elif pn in OUT_PINS: kinds[net]='regulator_output'
            elif pn in {'ADJ','FB'}: kinds[net]='feedback'
            elif pn=='BYP': kinds[net]='bypass'
            elif pn=='EN': kinds[net]='enable'
    return kinds

def build_graph(df,bom,power,kinds):
    by={r['ref'].upper():r for _,r in bom.iterrows()}; nodes={}; links=[]; seen=set()
    def node(i,label,kind,sub=''): nodes.setdefault(i,{'id':i,'label':label,'kind':kind,'subtitle':sub})
    def link(s,t,l):
        key=(s,t,l)
        if s!=t and key not in seen: links.append({'source':s,'target':t,'label':l}); seen.add(key)
    for net,kind in kinds.items(): node('net:'+net,net,'source' if kind in {'named_power','regulator_input'} and is_power(net) else 'rail',kind)
    for ref in sorted(power):
        b=by.get(ref,{}); node('comp:'+ref,ref,'regulator',clean(b.get('mpn',''))[:30])
        for _,row in df[df['ref']==ref].iterrows():
            net,pn=row['net'],clean(row['pin_name']).upper()
            if net not in kinds: continue
            if pn in OUT_PINS: link('comp:'+ref,'net:'+net,'output')
            elif pn in IN_PINS: link('net:'+net,'comp:'+ref,'input')
            elif pn in GND_PINS: link('comp:'+ref,'net:'+net,'ground')
            else: link('net:'+net,'comp:'+ref,pn or 'pin')
    for net in kinds:
        if kinds[net]=='ground': continue
        for ref in connected_refs(df,net):
            if ref in power: continue
            b=by.get(ref,{}); node('load:'+ref,ref,'load',clean(b.get('value','')) or clean(b.get('mpn',''))[:24]); link('net:'+net,'load:'+ref,'connected')
    return {'nodes':list(nodes.values()),'links':links}

def run_erc(bom,df,pdf,power,kinds):
    out=[]; bom_refs=set(bom['ref'].astype(str).str.upper())
    if df.empty: out.append(chk('WARN','ERC input','Netlist not uploaded','Only schematic PDF and BOM are available.','Upload QCV/XML/CSV netlist for real ERC.'))
    else:
        net_refs=set(df['ref'].astype(str).str.upper()); miss=sorted(net_refs-bom_refs); extra=sorted(bom_refs-net_refs)
        out.append(chk('PASS' if not miss else 'WARN','BOM/ERC','All netlist refs are present in BOM','Missing in BOM: '+(', '.join(miss[:60]) if miss else 'none'),'Fix BOM export or add missing components.' if miss else 'No action.'))
        out.append(chk('PASS' if not extra else 'INFO','BOM/ERC','All BOM refs are used in netlist','BOM-only refs: '+(', '.join(extra[:60]) if extra else 'none'),'Check if mechanical/DNP/test-only parts.' if extra else 'No action.'))
        single=[n for n,g in df.groupby('net') if len(g)==1 and not is_ground(n)]
        out.append(chk('PASS' if not single else 'WARN','Connectivity','No unintended single-pin nets','Single-pin nets: '+(', '.join(single[:80]) if single else 'none'),'Review naming fragments, missing labels, and unconnected pins.'))
        for net,kind in sorted(kinds.items()):
            if kind=='ground': continue
            refs=connected_refs(df,net); caps=[r for r in refs if is_cap(r)]
            out.append(chk('PASS' if len(refs)>=2 else 'WARN','Power rails',f'{net} has multiple connections',f'Refs={", ".join(refs)}','A power rail generally needs source and load.' if len(refs)<2 else 'No action.'))
            out.append(chk('PASS' if caps else 'WARN','Power rails',f'{net} has capacitance/decoupling','Caps='+(', '.join(caps) if caps else 'none'),'Check whether this rail needs capacitor.'))
        for ref in sorted(power):
            pins={str(r['pin_name']).upper():r['net'] for _,r in df[df['ref']==ref].iterrows()}; vin=pins.get('VIN') or pins.get('IN'); vout=pins.get('VOUT') or pins.get('OUT'); has_gnd=any(p in pins for p in ['GND','PGND','AGND','EPAD'])
            out.append(chk('PASS' if vin and vout else 'WARN','Power IC ERC',f'{ref} VIN/VOUT path',f'Pins={pins}','Verify pin map / datasheet.' if not (vin and vout) else f'Detected {vin} -> {ref} -> {vout}'))
            out.append(chk('PASS' if has_gnd else 'FAIL','Power IC ERC',f'{ref} GND/EPAD connection',f'Pins={pins}','GND/thermal pad must be connected correctly.'))
    for token in ['GND','+5V','VOUT','VIN','EN']:
        if token in pdf.upper(): out.append(chk('INFO','PDF scan',f'PDF text contains {token}',token,'PDF text is supportive only; netlist remains source of truth.'))
    return out

def md_items(name):
    p=CHK/name
    if not p.exists(): return []
    items=[]; cat='General'
    for line in p.read_text(errors='ignore').splitlines():
        h=re.match(r'^##+\s+(.+)$',line.strip())
        if h: cat=h.group(1); continue
        b=re.match(r'^\s*[-*]\s+(.+)$',line)
        if b: items.append({'category':cat,'title':b.group(1),'source':name})
    return items

def schema_checks(bom,power,ds_matches):
    items=md_items('schematic-checklist.md'); miss=[r['ref'] for _,r in bom.iterrows() if not clean(r.get('mpn','')) and ref_prefix(r['ref']) not in {'R','C','L','FB'}]
    no_ds=[r['ref'] for _,r in bom.iterrows() if ref_prefix(r['ref']) not in {'R','C','L','FB'} and r['ref'] not in ds_matches]
    return [chk('PASS' if not miss else 'WARN','BOM','Critical MPNs present','Missing MPN refs: '+(', '.join(miss[:60]) if miss else 'none'),'Add MPNs for ICs/connectors/critical parts.'),chk('PASS' if not no_ds else 'MANUAL','Datasheets','Critical parts have datasheet match','No match refs: '+(', '.join(no_ds[:60]) if no_ds else 'none'),'Upload datasheet PDFs or add datasheet URLs before Part-DB import.'),chk('PASS' if power else 'INFO','Power','Power ICs detected',', '.join(sorted(power)) if power else 'none','Review against datasheet.'),chk('INFO','Checklist source','Schematic markdown checklist loaded',f'Items loaded={len(items)}','Replace with official pcb-checklist if desired.')]

def layout_checks(bom):
    items=md_items('layout-checklist.md'); caps=sorted([r for r in bom['ref'].astype(str).str.upper() if is_cap(r)]); rf=any('COAX' in str(x).upper() for x in bom.astype(str).to_numpy().flatten())
    return [chk('MANUAL','Layout DRC','Layout DRC clean','No PCB layout database uploaded.','Run DRC in CAD tool.'),chk('MANUAL' if caps else 'WARN','Decoupling','Capacitors placed close to IC power pins','Capacitors detected: '+(', '.join(caps) if caps else 'none'),'Verify placement and loop area.'),chk('MANUAL' if rf else 'INFO','RF / controlled impedance','RF/coax layout review','RF/coax hint detected.' if rf else 'No obvious RF/coax hint from BOM.','Verify impedance and return path.'),chk('INFO','Checklist source','Layout markdown checklist loaded',f'Items loaded={len(items)}','Replace with official checklist if desired.')]

def infer_symbol(row):
    if clean(row.get('symbol','')): return clean(row.get('symbol',''))
    p=ref_prefix(row['ref']); return {'R':'Device:R','C':'Device:C','L':'Device:L','FB':'Device:Ferrite_Bead','J':'Connector_Generic','P':'Connector_Generic','U':'IC/Regulator','IC':'IC/Regulator'}.get(p,'')

def infer_package(row,ds):
    if clean(row.get('package','')): return clean(row.get('package',''))
    if clean(row.get('footprint','')): return clean(row.get('footprint',''))
    if ds and ds.get('packages'): return ds['packages'][0]
    txt=f"{row.get('description','')} {row.get('value','')}".upper()
    for pkg in ['QFN','DFN','SOIC','SOT-23','MSOP','TSSOP','LGA','BGA','0402','0603','0805']:
        if pkg in txt: return pkg
    return ''

def part_records(bom,df,ds_matches):
    recs=[]
    for _,row in bom.iterrows():
        ref=row['ref']; ds=ds_matches.get(ref); pins=[]
        if not df.empty:
            pins=[{'terminalIdentifier':str(p['pin']),'name':str(p['pin_name']),'net':str(p['net'])} for _,p in df[df['ref']==ref].iterrows()]
        if not pins and ds and ds.get('pins'): pins=ds['pins']
        recs.append({'ref':ref,'mpn':clean(row.get('mpn','')),'value':clean(row.get('value','')),'description':clean(row.get('description','')),'package':infer_package(row,ds),'footprint':clean(row.get('footprint','')),'symbol':infer_symbol(row),'quantity':clean(row.get('quantity','')),'datasheet':ds['filename'] if ds else '','parameters':(ds.get('parameters',{}) if ds else {}),'pins':pins})
    return recs

def eds(part):
    return {'schema':'agentic-hardware-checker/electronic-datasheet-v1','manufacturerPartNumber':part['mpn'],'name':part['mpn'] or part['value'] or part['ref'],'description':part['description'],'references':[part['ref']],'package':part['package'],'footprint':part['footprint'],'symbol':part['symbol'],'datasheet':part['datasheet'],'specifications':part['parameters'],'pinSpec':[{'terminalIdentifier':str(p.get('terminalIdentifier') or p.get('pin') or ''),'name':str(p.get('name') or p.get('pin_name') or ''),'description':str(p.get('description','')),'net':str(p.get('net',''))} for p in part.get('pins',[])]}

def export_bundle(session_dir,recs,kinds,checks):
    partdb=session_dir/'partdb'; edsdir=session_dir/'eds'; hw=session_dir/'hardware-db'
    for d in (partdb,edsdir,hw): d.mkdir(exist_ok=True)
    fields=['name','mpn','description','value','package','footprint','symbol','datasheet','parameters_json','pins_json','references']; csvp=partdb/'partdb_parts.csv'
    grouped={}
    for p in recs: grouped.setdefault(p['mpn'] or p['value'] or p['description'] or p['ref'],[]).append(p)
    with csvp.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader()
        for group in grouped.values():
            p=group[0]; w.writerow({'name':p['mpn'] or p['value'] or p['ref'],'mpn':p['mpn'],'description':p['description'],'value':p['value'],'package':p['package'],'footprint':p['footprint'],'symbol':p['symbol'],'datasheet':p['datasheet'],'parameters_json':json.dumps(p['parameters'],ensure_ascii=False),'pins_json':json.dumps(p['pins'],ensure_ascii=False),'references':','.join(x['ref'] for x in group)})
    jsonp=partdb/'partdb_parts.json'; jsonp.write_text(json.dumps(recs,indent=2,ensure_ascii=False),encoding='utf-8')
    eds_files=[]
    for p in recs:
        safe=re.sub(r'[^A-Za-z0-9_.-]+','_',p['ref']+'_'+(p['mpn'] or p['value'] or 'part')); ep=edsdir/f'{safe}.json'; ep.write_text(json.dumps(eds(p),indent=2,ensure_ascii=False),encoding='utf-8'); eds_files.append(ep.name)
    (hw/'bom.json').write_text(json.dumps(recs,indent=2,ensure_ascii=False),encoding='utf-8')
    (hw/'power.json').write_text(json.dumps({'rails':[{'net':n,'kind':k} for n,k in kinds.items()],'power_components':[p for p in recs if ref_prefix(p['ref']) in {'U','IC'}]},indent=2,ensure_ascii=False),encoding='utf-8')
    (hw/'erc.json').write_text(json.dumps(checks,indent=2,ensure_ascii=False),encoding='utf-8')
    (hw/'sources.yaml').write_text(yaml.safe_dump({'generated_by':APP_NAME,'source_types':['schematic_pdf','bom','netlist','datasheet_pdfs'],'note':'Manual verification required before production or Part-DB import.'},sort_keys=False),encoding='utf-8')
    return {'partdb_csv':str(csvp),'partdb_json':str(jsonp),'eds_files':eds_files,'hardware_db_dir':str(hw)}


def bom_symbol_checks(bom, df, recs, ds_matches):
    items = md_items('bom-symbol-checklist.md')
    out = []
    bom_refs = set(bom['ref'].astype(str).str.upper()) if not bom.empty else set()
    net_refs = set(df['ref'].astype(str).str.upper()) if df is not None and not df.empty else set()

    if df is not None and not df.empty:
        missing_bom = sorted(net_refs - bom_refs)
        bom_only = sorted(bom_refs - net_refs)
        out.append(chk('PASS' if not missing_bom else 'WARN','BOM Completeness','Every schematic reference designator exists in the BOM','Missing in BOM: '+(', '.join(missing_bom[:80]) if missing_bom else 'none'),'Fix BOM export or add missing references.'))
        out.append(chk('PASS' if not bom_only else 'INFO','BOM Completeness','Every BOM reference designator exists in the schematic/netlist','BOM-only refs: '+(', '.join(bom_only[:80]) if bom_only else 'none'),'Review DNP / mechanical / test-only parts.'))
    else:
        out.append(chk('MANUAL','BOM Completeness','BOM versus schematic/netlist cross-check','No netlist uploaded.','Upload QCV/XML/CSV netlist to verify reference designator coverage.'))

    dup = sorted(bom[bom.duplicated(subset=['ref'], keep=False)]['ref'].astype(str).unique().tolist()) if 'ref' in bom.columns else []
    out.append(chk('PASS' if not dup else 'WARN','BOM Completeness','Quantity matches grouped reference designators','Duplicate exploded refs: '+(', '.join(dup[:80]) if dup else 'none'),'Review grouped BOM quantity and reference expansion.'))

    critical = {'U','IC','J','P','Y','X','D','Q','F','FB'}
    passive = {'R','C','L','FB'}
    miss_mpn=[]; miss_val=[]; miss_pkg=[]; miss_fp=[]; miss_sym=[]; miss_ds=[]
    for p in recs:
        ref=str(p.get('ref','')).upper(); pref=ref_prefix(ref)
        if pref in critical and not p.get('mpn'): miss_mpn.append(ref)
        if pref in passive and not p.get('value') and not p.get('description'): miss_val.append(ref)
        if pref not in {'R','C','L'} and not p.get('package'): miss_pkg.append(ref)
        if pref not in {'R','C','L'} and not p.get('footprint'): miss_fp.append(ref)
        if not p.get('symbol'): miss_sym.append(ref)
        if pref in critical and ref not in ds_matches: miss_ds.append(ref)

    out.append(chk('PASS' if not miss_mpn else 'WARN','BOM Completeness','MPN is present for all ICs, connectors, RF parts, regulators, and critical passives','Missing MPN: '+(', '.join(miss_mpn[:80]) if miss_mpn else 'none'),'Populate manufacturer part numbers before Part-DB import.'))
    out.append(chk('PASS' if not miss_val else 'WARN','BOM Completeness','Value field is populated for R, C, L, ferrite bead, crystal, fuse, and diode parts','Missing value/description: '+(', '.join(miss_val[:80]) if miss_val else 'none'),'Add value, tolerance, voltage/current/power ratings.'))
    out.append(chk('PASS' if not miss_pkg else 'MANUAL','BOM Completeness','Package/case is specified','Missing package/case: '+(', '.join(miss_pkg[:80]) if miss_pkg else 'none'),'Extract package/case from datasheet or CAD footprint.'))
    out.append(chk('PASS' if not miss_fp else 'MANUAL','BOM Completeness','Footprint field is specified','Missing footprint: '+(', '.join(miss_fp[:80]) if miss_fp else 'none'),'Map each part to approved KiCad/Cadence footprint.'))
    out.append(chk('PASS' if not miss_sym else 'MANUAL','BOM Completeness','Symbol field is specified','Missing symbol: '+(', '.join(miss_sym[:80]) if miss_sym else 'none'),'Map each part to approved schematic symbol.'))
    out.append(chk('PASS' if not miss_ds else 'MANUAL','BOM Completeness','Datasheet PDF or datasheet URL is attached for all critical parts','Missing datasheet match: '+(', '.join(miss_ds[:80]) if miss_ds else 'none'),'Upload datasheet PDFs or add datasheet URL in Part-DB.'))

    thermal=[]; connectors=[]; rf=[]
    if df is not None and not df.empty:
        for ref, grp in df.groupby('ref'):
            if any(str(x).upper() in {'EPAD','PAD','THERMAL','GND'} for x in grp['pin_name'].tolist()): thermal.append(ref)
            if is_conn(ref): connectors.append(ref)
    for p in recs:
        text=f"{p.get('ref','')} {p.get('description','')} {p.get('mpn','')} {p.get('footprint','')}".upper()
        if 'COAX' in text or 'RF' in text or 'SMA' in text: rf.append(p.get('ref',''))

    out.append(chk('MANUAL','Symbol Checklist','Symbol pin numbers match datasheet','Netlist pins available for '+(str(df['ref'].nunique())+' refs' if df is not None and not df.empty else '0 refs'),'Open symbol library and compare pin numbers against datasheet.'))
    out.append(chk('MANUAL','Symbol Checklist','Symbol pin names match datasheet','Pin names from netlist/datasheet are available where parsed.','Compare symbol pin names to datasheet pin table.'))
    out.append(chk('MANUAL','Symbol Checklist','Thermal pad / exposed pad pin exists when required','Refs with pad/GND-like pins: '+(', '.join(sorted(set(thermal))[:80]) if thermal else 'none detected'),'Verify exposed pad exists and connects to datasheet-recommended net.'))
    out.append(chk('MANUAL' if connectors else 'INFO','Symbol Checklist','Connector symbols show correct pin order and orientation','Connectors: '+(', '.join(sorted(set(connectors))[:80]) if connectors else 'none'),'Verify mating connector, orientation, and pin numbering.'))
    out.append(chk('MANUAL' if rf else 'INFO','Symbol Checklist','RF connector symbols identify signal and shield/ground pins clearly','RF/coax refs: '+(', '.join(sorted(set(rf))[:80]) if rf else 'none'),'Review signal/shield pins and controlled-impedance intent.'))
    out.append(chk('MANUAL','Symbol-to-Footprint Consistency','Symbol pin count matches footprint pad count','Requires CAD symbol and footprint library for full automatic verification.','Use KiCad/Cadence library checks and verify pad numbers.'))
    out.append(chk('MANUAL','Symbol-to-Footprint Consistency','Connector pin numbering matches footprint orientation','Connector refs: '+(', '.join(sorted(set(connectors))[:80]) if connectors else 'none'),'Open PCB footprint and verify pin-1 marker and mating orientation.'))

    no_params=[p['ref'] for p in recs if ref_prefix(p['ref']) in {'U','IC','Q','D'} and not p.get('parameters')]
    no_pins=[p['ref'] for p in recs if ref_prefix(p['ref']) in {'U','IC','J','P'} and not p.get('pins')]
    out.append(chk('PASS' if not no_params else 'MANUAL','Database / Part-DB Fields','Electrical parameters are stored as searchable fields','Missing parameters: '+(', '.join(no_params[:80]) if no_params else 'none'),'Extract voltage/current/temperature/package data from datasheets.'))
    out.append(chk('PASS' if not no_pins else 'MANUAL','Database / Part-DB Fields','Pin list is stored for ICs/connectors where available','Missing pin list: '+(', '.join(no_pins[:80]) if no_pins else 'none'),'Upload datasheet PDFs or use symbol/netlist pin data.'))
    out.append(chk('INFO','Checklist source','BOM and symbol markdown checklist loaded',f'Items loaded={len(items)} from checklist_rules/bom-symbol-checklist.md','Edit this markdown file to customize your review policy.'))
    return out

def db_checks(recs,dss,ds_matches,exports):
    miss_mpn=[p['ref'] for p in recs if not p['mpn'] and ref_prefix(p['ref']) not in {'R','C','L','FB'}]; miss_pkg=[p['ref'] for p in recs if not p['package'] and ref_prefix(p['ref']) not in {'R','C','L','FB'}]; miss_fp=[p['ref'] for p in recs if not p['footprint'] and ref_prefix(p['ref']) not in {'R','C','L','FB'}]; miss_sym=[p['ref'] for p in recs if not p['symbol']]
    return [chk('PASS' if not miss_mpn else 'WARN','Part-DB','MPN field completeness','Missing: '+(', '.join(miss_mpn[:60]) if miss_mpn else 'none'),'Populate MPN before import.'),chk('PASS' if not miss_pkg else 'MANUAL','Part-DB','Package field completeness','Missing: '+(', '.join(miss_pkg[:60]) if miss_pkg else 'none'),'Add package/case from datasheet.'),chk('PASS' if not miss_fp else 'MANUAL','Part-DB','Footprint field completeness','Missing: '+(', '.join(miss_fp[:60]) if miss_fp else 'none'),'Map to KiCad/Cadence footprint.'),chk('PASS' if not miss_sym else 'MANUAL','Part-DB','Symbol field completeness','Missing: '+(', '.join(miss_sym[:60]) if miss_sym else 'none'),'Map to schematic symbol.'),chk('INFO','Electronic Datasheet','Datasheet PDFs processed',f'{len(dss)} datasheet PDFs; {len(ds_matches)} BOM references matched','Upload more datasheets for better extraction.'),chk('PASS','Export','Part-DB CSV/JSON generated',f"{exports['partdb_csv']} | {exports['partdb_json']}",'Review/import into Part-DB after verification.'),chk('PASS','Export','Electronic Datasheet JSON generated',f"{len(exports['eds_files'])} EDS JSON files",'Validate against your internal EDS schema.')]

def repo_paths_text():
    envs=['PCB_CHECKLIST_DIR','KICAD_SYMBOLS_DIR','KICAD_FOOTPRINTS_DIR','ORCAD_LIBS_DIR','WURTH_CADENCE_LIB_DIR','CADENCE_OSHW_DIR','RADXA_SOM_PROJECTS_DIR','EDATASHEETS_SPEC_DIR','PARTDB_SERVER_DIR']
    return '\n'.join(f"{e}={os.getenv(e,'<not set>')} [{'FOUND' if os.getenv(e) and Path(os.getenv(e)).expanduser().exists() else ('MISSING PATH' if os.getenv(e) else 'not set')}]" for e in envs)

def count_status(checks):
    out={'PASS':0,'WARN':0,'FAIL':0,'MANUAL':0,'INFO':0}
    for c in checks: out[c['status']]=out.get(c['status'],0)+1
    return out

def zip_session(session_dir):
    zp=session_dir/'bundle.zip'
    with zipfile.ZipFile(zp,'w',zipfile.ZIP_DEFLATED) as z:
        for p in session_dir.rglob('*'):
            if p!=zp: z.write(p,p.relative_to(session_dir))
    return zp

def analyze(session_id,session_dir,pdf_path,bom_path,net_path,ds_paths):
    txt=pdf_text(pdf_path); bom=read_bom(bom_path); dss=[extract_ds(p) for p in ds_paths]; dsm=match_ds(bom,dss); con=apply_pin_maps(parse_netlist(net_path),bom)
    df=pd.DataFrame(con)
    if df.empty: df=pd.DataFrame(columns=['ref','pin','pin_name','net'])
    else: df['ref']=df['ref'].astype(str).str.upper(); df['net']=df['net'].map(norm_net); df['pin_name']=df['pin_name'].astype(str)
    power=detect_power(bom,df); kinds=infer_nets(df,power); graph=build_graph(df,bom,power,kinds) if not df.empty else {'nodes':[],'links':[]}
    recs=part_records(bom,df,dsm); erc=run_erc(bom,df,txt,power,kinds); sch=schema_checks(bom,power,dsm); lay=layout_checks(bom); bomsym=bom_symbol_checks(bom,df,recs,dsm); exports=export_bundle(session_dir,recs,kinds,erc+sch+lay+bomsym); dbc=db_checks(recs,dss,dsm,exports); allc=erc+sch+lay+bomsym+dbc
    part_table=[{'ref':p['ref'],'mpn':p['mpn'],'description':p['description'],'package':p['package'],'footprint':p['footprint'],'symbol':p['symbol'],'datasheet':p['datasheet'],'parameters':json.dumps(p['parameters'],ensure_ascii=False)[:160]} for p in recs]
    report={'status':'success','session_id':session_id,'has_netlist':not df.empty,'summary':{'bom_components':int(bom['ref'].nunique()),'netlist_components':int(df['ref'].nunique()) if not df.empty else 0,'total_nets':int(df['net'].nunique()) if not df.empty else 0,'power_components':sorted(power),'important_nets':list(kinds),'datasheets':len(dss)},'erc_checks':erc,'schematic_checks':sch,'layout_checks':lay,'bom_symbol_checks':bomsym,'db_checks':dbc,'status_counts':count_status(allc),'part_records':recs,'part_table':part_table,'net_table':[{'net':n,'kind':k,'refs':', '.join(connected_refs(df,n))} for n,k in sorted(kinds.items())],'graph':graph,'repo_paths_text':repo_paths_text(),'exports':exports}
    (session_dir/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8'); zip_session(session_dir); return report

@app.route('/')
def index(): return render_template_string(HTML,result=None)

def run_upload():
    sid=uuid.uuid4().hex[:10]; sdir=REP/sid; sdir.mkdir(parents=True,exist_ok=True)
    pdfp=save_upload(request.files.get('schematic_pdf'),sid+'_schematic',True); bomp=save_upload(request.files.get('bom_file'),sid+'_bom',True); netp=save_upload(request.files.get('netlist_file'),sid+'_netlist',False)
    ds=[]
    for fs in request.files.getlist('datasheet_files'):
        if fs and fs.filename: ds.append(save_upload(fs,sid+'_datasheet',False))
    return analyze(sid,sdir,pdfp,bomp,netp,ds)

@app.route('/analyze',methods=['POST'])
def analyze_route():
    try:
        r=run_upload(); ui={k:r[k] for k in ['session_id','has_netlist','summary','erc_checks','schematic_checks','layout_checks','bom_symbol_checks','db_checks','status_counts','part_table','net_table','repo_paths_text']}; ui['graph_json']=json.dumps(r['graph']); return render_template_string(HTML,result=ui)
    except Exception as e: return f"<h2>Analysis failed</h2><pre>{e}</pre><p><a href='/'>Back</a></p>",500

@app.route('/api/analyze',methods=['POST'])
def api_analyze():
    try: return jsonify(run_upload())
    except Exception as e: return jsonify({'status':'error','message':str(e)}),500

@app.route('/reports/<path:filename>')
def reports(filename): return send_from_directory(REP,filename,as_attachment=False)

if __name__=='__main__':
    print('='*96); print(APP_NAME); print('Open: http://127.0.0.1:5050'); print('Exports: Part-DB CSV/JSON + EDS JSON + hardware-db ZIP'); print('='*96)
    app.run(host='127.0.0.1',port=5050,debug=True)
