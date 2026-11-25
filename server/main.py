"""Safe starter bridge. It does NOT yet control Google Colab."""
import os, hmac
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Robin Studio Bridge", docs_url=None, redoc_url=None)
origin = os.getenv("ROBIN_STUDIO_ORIGIN", "")
token = os.getenv("ROBIN_STUDIO_BRIDGE_TOKEN", "")
app.add_middleware(CORSMiddleware, allow_origins=[origin] if origin else [],
                   allow_methods=["GET"], allow_headers=["Authorization"])

@app.get("/health")
def health(authorization: str | None = Header(default=None)):
    if not token or not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bridge not configured or token missing")
    if not hmac.compare_digest(authorization[7:], token):
        raise HTTPException(status_code=403, detail="Invalid bridge token")
    return {"bridge": "online", "google_colab": "not_connected", "blender": "not_connected"}
