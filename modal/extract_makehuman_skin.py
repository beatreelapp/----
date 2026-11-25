"""Extract ONLY the original MakeHuman OBJ 'body' face group.

The stock base.obj includes invisible helper geometry for proxy clothes,
hair, lashes and rig calculations. These helpers cannot be used as clothing.
Extracting 'g body' yields the clean human skin surface.
"""
from pathlib import Path
SRC=Path("assets/makehuman_base.obj")
DST=Path("assets/makehuman_body_only.obj")
if not SRC.is_file():raise RuntimeError("MakeHuman base.obj missing")
kept_faces=0;groups={};active=""
with SRC.open("r",encoding="utf8",errors="replace") as f, DST.open("w",encoding="utf8") as out:
    out.write("# MakeHuman body-only extraction, original CC0 base mesh\n")
    out.write("o MakeHuman_Connected_Body\n")
    for line in f:
        if line.startswith(("v ","vt ","vn ")):
            out.write(line)
        elif line.startswith("g "):
            active=line[2:].strip()
            groups.setdefault(active,0)
            if active=="body":out.write("g body\n")
        elif line.startswith("f "):
            groups[active]=groups.get(active,0)+1
            if active=="body":
                out.write(line)
                kept_faces+=1
if kept_faces<3000:raise RuntimeError("Unexpectedly few skin faces: "+str(kept_faces))
print("MAKEHUMAN_SKIN_ONLY",kept_faces,"faces, groups",len(groups),flush=True)
print("Excluded helper groups:",",".join(k for k,v in groups.items() if k!="body" and v>0)[:400],flush=True)
