#!/usr/bin/env python3
"""Stream Excel timeline cell fills/text into JSONL and SVG without loading a workbook model."""
import argparse, zipfile, xml.etree.ElementTree as ET, json, re, html, os
from pathlib import Path
from collections import defaultdict

NS = {"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r":"http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "pr":"http://schemas.openxmlformats.org/package/2006/relationships",
      "a":"http://schemas.openxmlformats.org/drawingml/2006/main"}
MAIN = "{%s}" % NS["m"]

def colnum(ref):
    s = re.match(r"[A-Z]+", ref).group(0)
    n=0
    for c in s: n=n*26+ord(c)-64
    return n

def colname(n):
    s=""
    while n:
        n, r = divmod(n-1,26); s=chr(65+r)+s
    return s

def read_theme(z):
    try: root=ET.fromstring(z.read("xl/theme/theme1.xml"))
    except KeyError: return []
    scheme=root.find(".//a:clrScheme", NS)
    vals=[]
    if scheme is not None:
        for child in list(scheme):
            c=list(child)[0] if list(child) else None
            if c is None: vals.append(None)
            elif c.tag.endswith("srgbClr"): vals.append(c.attrib.get("val"))
            else: vals.append(c.attrib.get("lastClr") or c.attrib.get("val"))
    return vals

def read_styles(z, theme):
    root=ET.fromstring(z.read("xl/styles.xml"))
    fills=[]
    for f in root.find("m:fills", NS):
        pf=f.find("m:patternFill", NS)
        if pf is None:
            fills.append({"kind":"none","rgb":None,"raw":None}); continue
        pat=pf.attrib.get("patternType","none")
        fg=pf.find("m:fgColor", NS)
        bg=pf.find("m:bgColor", NS)
        chosen=fg if fg is not None else bg
        raw=dict(chosen.attrib) if chosen is not None else None
        rgb=resolve_color(raw,theme) if raw else None
        fills.append({"kind":pat,"rgb":rgb,"raw":raw})
    xfs=root.find("m:cellXfs", NS)
    fonts=root.find("m:fonts", NS)
    fontdata=[]
    for f in fonts:
        name=f.find("m:name",NS); sz=f.find("m:sz",NS); color=f.find("m:color",NS)
        fontdata.append({"name":name.attrib.get("val") if name is not None else None,
                         "size":sz.attrib.get("val") if sz is not None else None,
                         "color":resolve_color(dict(color.attrib),theme) if color is not None else None,
                         "bold":f.find("m:b",NS) is not None,
                         "italic":f.find("m:i",NS) is not None})
    cellxfs=[]
    for xf in xfs:
        fi=int(xf.attrib.get("fillId","0")); fni=int(xf.attrib.get("fontId","0"))
        cellxfs.append({"fillId":fi,"fontId":fni,
                        "fill":fills[fi] if fi<len(fills) else {"kind":"unknown","rgb":None},
                        "font":fontdata[fni] if fni<len(fontdata) else {}})
    return fills,cellxfs

def resolve_color(raw,theme):
    if not raw: return None
    if raw.get("rgb"):
        v=raw["rgb"].upper()
        return "#"+(v[-6:] if len(v)>=6 else v)
    if "theme" in raw:
        i=int(raw["theme"])
        return "#"+theme[i].upper() if i<len(theme) and theme[i] else None
    if "indexed" in raw:
        i=int(raw["indexed"])
        indexed=["000000","FFFFFF","FF0000","00FF00","0000FF","FFFF00","FF00FF","00FFFF",
                 "000000","FFFFFF","FF0000","00FF00","0000FF","FFFF00","FF00FF","00FFFF",
                 "800000","008000","000080","808000","800080","008080","C0C0C0","808080",
                 "9999FF","993366","FFFFCC","CCFFFF","660066","FF8080","0066CC","CCCCFF",
                 "000080","FF00FF","FFFF00","00FFFF","800080","800000","008080","0000FF",
                 "00CCFF","CCFFFF","CCFFCC","FFFF99","99CCFF","FF99CC","CC99FF","FFCC99",
                 "3366FF","33CCCC","99CC00","FFCC00","FF9900","FF6600","666699","969696",
                 "003366","339966","003300","333300","993300","993366","333399","333333"]
        return "#"+indexed[i] if i<len(indexed) else None
    return None

def shared_strings(z):
    try: root=ET.fromstring(z.read("xl/sharedStrings.xml"))
    except KeyError: return []
    out=[]
    for si in root.findall("m:si",NS):
        out.append("".join(t.text or "" for t in si.findall(".//m:t",NS)))
    return out

def workbook_sheet(z, wanted):
    wb=ET.fromstring(z.read("xl/workbook.xml"))
    rel=ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rels={x.attrib["Id"]:x.attrib["Target"] for x in rel}
    for sh in wb.findall("m:sheets/m:sheet",NS):
        if sh.attrib["name"]==wanted:
            target=rels[sh.attrib["{"+NS["r"]+"}id"]]
            return ("xl/"+target.lstrip("/") if not target.startswith("/") else target.lstrip("/"))
    raise ValueError("Worksheet not found: "+wanted)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("--sheet",default="Timeline")
    ap.add_argument("--out",default="timeline_extracted")
    args=ap.parse_args()
    out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(args.xlsx) as z:
        sheetpath=workbook_sheet(z,args.sheet)
        theme=read_theme(z)
        fills,xfs=read_styles(z,theme)
        ss=shared_strings(z)

        # Collect geometry metadata, merged ranges, and stream sheet cells.
        cols=[]; rowdims=[]; merges=[]
        maxrow=maxcol=0; ncell=nvalue=nfilled=0
        textpath=out/"text.jsonl"; cellpath=out/"filled_cells.jsonl"
        with textpath.open("w",encoding="utf-8") as tf, cellpath.open("w",encoding="utf-8") as cf:
            with z.open(sheetpath) as stream:
                for event,el in ET.iterparse(stream,events=("end",)):
                    tag=el.tag
                    if tag==MAIN+"col":
                        cols.append({k:el.attrib.get(k) for k in ("min","max","width","hidden","style","bestFit") if k in el.attrib})
                    elif tag==MAIN+"row":
                        r=int(el.attrib.get("r","0")); maxrow=max(maxrow,r)
                        if any(k in el.attrib for k in ("ht","hidden","customHeight","s")):
                            rowdims.append({k:el.attrib.get(k) for k in ("r","ht","hidden","customHeight","s") if k in el.attrib})
                        for c in el.findall("m:c",NS):
                            ncell+=1
                            ref=c.attrib.get("r")
                            if not ref: continue
                            rnum=int(re.search(r"\d+",ref).group()); cnum=colnum(ref)
                            maxrow=max(maxrow,rnum); maxcol=max(maxcol,cnum)
                            style=int(c.attrib.get("s","0"))
                            xf=xfs[style] if style<len(xfs) else {}
                            fill=xf.get("fill",{})
                            v=c.find("m:v",NS); inline=c.find("m:is",NS)
                            typ=c.attrib.get("t")
                            value=None
                            if typ=="s" and v is not None:
                                try: value=ss[int(v.text)]
                                except: value=None
                            elif typ=="inlineStr" and inline is not None:
                                value="".join(t.text or "" for t in inline.findall(".//m:t",NS))
                            elif v is not None: value=v.text
                            if value is not None and value!="":
                                nvalue+=1
                                rec={"cell":ref,"row":rnum,"col":cnum,"text":value,"style_id":style,
                                     "font":xf.get("font",{})}
                                tf.write(json.dumps(rec,ensure_ascii=False)+"\n")
                            if fill.get("kind") not in (None,"none") and fill.get("rgb"):
                                nfilled+=1
                                rec={"cell":ref,"row":rnum,"col":cnum,"style_id":style,
                                     "fill_id":xf.get("fillId"),"fill":fill}
                                cf.write(json.dumps(rec,ensure_ascii=False)+"\n")
                        el.clear()
                    elif tag==MAIN+"mergeCell":
                        merges.append(el.attrib.get("ref")); el.clear()

        # Convert filled cell records into horizontal runs, then vertically coalesce identical runs.
        byrow={}
        with cellpath.open(encoding="utf-8") as f:
            for line in f:
                x=json.loads(line); byrow.setdefault(x["row"],[]).append(x)
        active={}; rectangles=[]
        for r in sorted(byrow):
            cells=sorted(byrow[r],key=lambda x:x["col"])
            runs=[]
            for x in cells:
                key=(x["col"],x["fill"]["rgb"],x["fill"]["kind"],json.dumps(x["fill"].get("raw"),sort_keys=True))
                if runs and x["col"]==runs[-1]["end"]+1 and key[1:]==runs[-1]["key"][1:]:
                    runs[-1]["end"]=x["col"]
                else:
                    runs.append({"start":x["col"],"end":x["col"],"key":key,"fill":x["fill"]})
            current={}
            for run in runs:
                k=(run["start"],run["end"],run["key"][1],run["key"][2],run["key"][3])
                if k in active and active[k]["y"]+active[k]["height"]==r:
                    active[k]["height"]+=1; current[k]=active[k]
                else:
                    current[k]={"x":run["start"],"y":r,"width":run["end"]-run["start"]+1,
                                "height":1,"color":run["fill"]["rgb"],"pattern":run["fill"]["kind"],
                                "raw_color":run["fill"].get("raw")}
            for k,v in active.items():
                if k not in current: rectangles.append(v)
            active=current
        rectangles.extend(active.values())
        rectpath=out/"rectangles.jsonl"
        with rectpath.open("w",encoding="utf-8") as f:
            for x in sorted(rectangles,key=lambda q:(q["y"],q["x"])):
                f.write(json.dumps(x,ensure_ascii=False)+"\n")

        layout={"sheet":args.sheet,"source":os.path.basename(args.xlsx),"sheet_xml":sheetpath,
                "max_row":maxrow,"max_column":maxcol,"column_width_definitions":cols,
                "custom_row_dimensions":rowdims,"merged_ranges":merges,
                "counts":{"cell_records":ncell,"nonempty_values":nvalue,
                          "filled_cells":nfilled,"rectangles":len(rectangles),
                          "text_records":nvalue},
                "fill_definitions":fills}
        (out/"layout.json").write_text(json.dumps(layout,ensure_ascii=False,indent=2),encoding="utf-8")

        # SVG uses Excel grid coordinates as a scalable viewBox; default cell dimensions
        # are nominal units. Exact column/row sizing remains in layout.json for later renderer refinement.
        svgpath=out/"timeline.svg"
        with svgpath.open("w",encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {maxcol} {maxrow}" width="100%" height="100%">\n')
            f.write('<title>Timeline extracted from Excel cell fills</title>\n')
            for x in rectangles:
                color=x["color"]
                if color:
                    f.write(f'<rect x="{x["x"]-1}" y="{x["y"]-1}" width="{x["width"]}" height="{x["height"]}" fill="{color}"/>\n')
            # Text is a separate layer; positions are cell-grid coordinates.
            with textpath.open(encoding="utf-8") as tf:
                for line in tf:
                    x=json.loads(line)
                    val=html.escape(str(x["text"]))
                    # Preserve text as metadata at exact cell origin; default size is intentionally small.
                    f.write(f'<text x="{x["col"]-0.05:.3f}" y="{x["row"]+0.78:.3f}" font-size="0.8" fill="#111" data-cell="{x["cell"]}">{val}</text>\n')
            f.write("</svg>\n")
    print(json.dumps(layout["counts"],indent=2))
    print("Output:",out.resolve())

if __name__=="__main__": main()
