import re, mimetypes
from supabase import create_client
from core.config import SUPABASE_URL, SUPABASE_SERVICE_KEY

BUCKET = "documents"
_client = None


def _sb():
    global _client
    if _client is None:
        _client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
    return _client


def make_path(workspace_id, file_hash, filename):
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", filename)
    return f"ws{workspace_id}/{file_hash[:12]}_{safe}"


def upload_original(path, data, filename):
    try:
        ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        _sb().storage.from_(BUCKET).upload(path, data, {"content-type": ctype, "upsert": "true"})
        return True
    except Exception:
        return False


def delete_original(path):
    try:
        _sb().storage.from_(BUCKET).remove([path])
    except Exception:
        pass


def signed_url(path, seconds=3600):
    try:
        res = _sb().storage.from_(BUCKET).create_signed_url(path, seconds)
        if isinstance(res, dict):
            url = res.get("signedURL") or res.get("signedUrl")
        else:
            url = getattr(res, "signed_url", None) or getattr(res, "signedURL", None)
        if url and url.startswith("/"):
            url = f"{SUPABASE_URL}/storage/v1{url}"
        return url
    except Exception:
        return None