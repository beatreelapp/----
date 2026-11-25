"""Download and verify assembled MakeHuman CC0 base mesh for Modal, GitHub runner only."""
import pathlib,urllib.request,sys
URL="https://raw.githubusercontent.com/makehumancommunity/makehuman/master/makehuman/data/3dobjs/base.obj"
OUT=pathlib.Path("assets/makehuman_base.obj")
OUT.parent.mkdir(parents=True,exist_ok=True)
req=urllib.request.Request(URL,headers={"User-Agent":"RobinStudio-CC0-HumanBase/1.0"})
try:
    with urllib.request.urlopen(req,timeout=45) as response:
        data=response.read(16_000_000)
    if not data.startswith(b"# This is a mesh file for MakeHuman"):
        raise ValueError("Unexpected base mesh source")
    if b"CC0" not in data[:1200]:
        raise ValueError("License marker absent")
    n_vertices=sum(1 for l in data.splitlines() if l.startswith(b"v "))
    n_faces=sum(1 for l in data.splitlines() if l.startswith(b"f "))
    if n_vertices<5000 or n_faces<5000:
        raise ValueError(f"Incomplete base mesh v={n_vertices} f={n_faces}")
    OUT.write_bytes(data)
    print(f"CONNECTED_HUMAN_ASSET_READY vertices={n_vertices} faces={n_faces} bytes={len(data)}")
except Exception as e:
    print("MAKEHUMAN_FETCH_FAILED",type(e).__name__,file=sys.stderr)
    raise
