"""Download official CC0 Blender Human Base Meshes on GitHub runner.

The ZIP is temporary and NEVER committed to public repository.
Try official Blender download hosts and two mirror routes.
"""
import os,sys,zipfile,urllib.request,urllib.error,pathlib,time
BASE="human-base-meshes-bundle-v1.4.1.zip"
PREFIX="/demo/asset-bundles/human-base-meshes/"+BASE
URLS=[
 "https://download.blender.org"+PREFIX,
 "https://mirror.blender.org"+PREFIX,
 "https://www.blender.org/download/demo/asset-bundles/human-base-meshes/"+BASE+"/",
 "https://mirror.nju.edu.cn/blender"+PREFIX,
]
DEST=pathlib.Path("assets")/BASE
DEST.parent.mkdir(parents=True,exist_ok=True)
errors=[]
for url in URLS:
    try:
        print("Attempting authorized CC0 download from",url,flush=True)
        req=urllib.request.Request(url,headers={
            "User-Agent":"Mozilla/5.0 (compatible; RobinStudioAssets/1.0)",
            "Accept":"application/zip,application/octet-stream,*/*"})
        with urllib.request.urlopen(req,timeout=35) as response,DEST.open("wb") as output:
            received=0
            while True:
                b=response.read(1024*1024)
                if not b:break
                output.write(b);received+=len(b)
                if received>90_000_000:raise RuntimeError("Unexpectedly large archive")
        if received<40_000_000:raise RuntimeError("Archive too small")
        with zipfile.ZipFile(DEST) as z:
            found=[i.filename for i in z.infolist() if i.filename.endswith("/human_base_meshes_bundle.blend")]
            if len(found)!=1:raise RuntimeError("Expected exactly one human-base-meshes .blend")
            if z.getinfo(found[0]).file_size<30_000_000:raise RuntimeError("Unexpected .blend size")
        print("OFFICIAL_ASSET_READY",received,"bytes",flush=True)
        break
    except (OSError,ValueError,RuntimeError,zipfile.BadZipFile) as e:
        errors.append(url+": "+type(e).__name__+((" HTTP "+str(e.code)) if isinstance(e,urllib.error.HTTPError) else ""))
        DEST.unlink(missing_ok=True)
else:
    print("All download methods failed:\n" + "\n".join(errors),file=sys.stderr)
    sys.exit(1)

# Attempt one new build after moving download to GitHub runner; no automatic periodic retries.
