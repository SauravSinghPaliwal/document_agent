# main.py
# FastAPI PDF Downloader + Uploader (multipart exactly like curl)
# - Downloads a PDF from a URL
# - Uploads it to UPLOAD_API_URL using multipart/form-data fields:
#     files=@...;type=application/pdf
#     scope=string
#     collection=<pdf-name-based>
#     recreate=false/true
# - Optional: retry upload with "alnum-only" collection name (no dash/underscore/spaces)
#
# Run:
#   pip install fastapi uvicorn requests pydantic
#   uvicorn main:app --host 0.0.0.0 --port 5000 --reload
#
# Docs:
#   http://localhost:5000/docs

import os
import re
import socket
import shutil
import logging
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse, parse_qs, unquote

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# ------------------------
# Logging
# ------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pdf_processor")

# ------------------------
# Config (env overridable)
# ------------------------
UPLOAD_API_URL = os.getenv("UPLOAD_API_URL", "http://192.168.1.245:9002/upload")
BASE_DIR = Path(__file__).resolve().parent
DOWNLOAD_FOLDER = Path(os.getenv("DOWNLOAD_FOLDER", str(BASE_DIR / "downloaded_pdfs")))
DOWNLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

# Collection naming:
# - POLICY: "stem" => pdf filename without extension (default)
#           "filename" => with extension
COLLECTION_POLICY = os.getenv("COLLECTION_POLICY", "stem").strip().lower()

# Sanitize modes:
# - "none": send as-is
# - "safe": allow letters/digits + "._-"
# - "alnum": ONLY letters/digits (removes dash/underscore/spaces)  <-- safest for strict backends
COLLECTION_SANITIZE_MODE = os.getenv("COLLECTION_SANITIZE_MODE", "alnum").strip().lower()

# If first upload fails with 4xx/5xx, retry once with alnum-only collection name
RETRY_WITH_ALNUM_COLLECTION = os.getenv("RETRY_WITH_ALNUM_COLLECTION", "1").strip().lower() in ("1", "true", "yes", "y")

# Optional: try to repair PDFs using qpdf (if installed)
REPAIR_PDF_WITH_QPDF = os.getenv("REPAIR_PDF_WITH_QPDF", "0").strip().lower() in ("1", "true", "yes", "y")

# ------------------------
# FastAPI app
# ------------------------
app = FastAPI(
    title="PDF Processor API",
    version="1.0",
    description="Download PDFs from URLs and upload them to a target /upload endpoint",
)

API_PREFIX = "/api/pdf"


# ------------------------
# Models
# ------------------------
class PDFRequest(BaseModel):
    pdf_url: str = Field(..., description="URL of the PDF file to download")
    scope: str = Field(default="string", description="Scope for upload endpoint")
    recreate: bool = Field(default=False, description="Whether to recreate collection on upload side")
    keep_file: bool = Field(default=True, description="Keep the downloaded file on disk (debug)")
    # Optional: force collection name (if you want to override derived name)
    collection_override: Optional[str] = Field(default=None, description="Override collection name (optional)")


class SuccessResponse(BaseModel):
    success: bool
    message: str
    filename: str
    collection: str
    filepath: str
    upload_response: Dict[str, Any]


class ErrorResponse(BaseModel):
    success: bool
    error: str
    details: Optional[Dict[str, Any]] = None


class FileInfo(BaseModel):
    filename: str
    collection: Optional[str]
    size_bytes: int
    size_mb: float
    is_pdf: bool
    modified: str


class ListFilesResponse(BaseModel):
    success: bool
    download_folder: str
    total_files: int
    files: List[FileInfo]


class HealthResponse(BaseModel):
    status: str
    service: str
    upload_endpoint: str
    download_folder: str


# ------------------------
# Helpers
# ------------------------
def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def is_pdf_content(b: bytes) -> bool:
    return isinstance(b, (bytes, bytearray)) and b.startswith(b"%PDF")


def safe_filename(name: str) -> str:
    name = "".join(c for c in name if c.isalnum() or c in (" ", ".", "_", "-")).strip()
    name = re.sub(r"\s+", " ", name)
    if not name:
        name = f"document_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return name


def resolve_in_download_folder(filename: str) -> Path:
    candidate = (DOWNLOAD_FOLDER / filename).resolve()
    base = DOWNLOAD_FOLDER.resolve()
    if not str(candidate).startswith(str(base) + os.sep) and candidate != base:
        raise HTTPException(status_code=400, detail="Invalid filename path")
    return candidate


def derive_collection_name(filename: str, override: Optional[str] = None) -> str:
    raw = override.strip() if override else (
        filename if COLLECTION_POLICY == "filename" else Path(filename).stem
    )
    return raw


def sanitize_collection(name: str, mode: str) -> str:
    n = (name or "").strip()
    if mode == "none":
        return n or "defaultcollection"
    if mode == "safe":
        # allow letters/digits + "._-"
        n = re.sub(r"[^A-Za-z0-9._-]+", "_", n)
        n = n.strip("_")
        return n or "defaultcollection"
    # mode == "alnum" (default)
    n = re.sub(r"[^A-Za-z0-9]+", "", n)
    return n or "defaultcollection"


def try_qpdf_repair(pdf_path: Path) -> Path:
    """
    Attempts to repair PDF using qpdf if installed.
    Returns repaired path if successful, else original path.
    """
    if not REPAIR_PDF_WITH_QPDF:
        return pdf_path

    qpdf = shutil.which("qpdf")
    if not qpdf:
        logger.warning("REPAIR_PDF_WITH_QPDF enabled but qpdf not found in PATH; skipping repair.")
        return pdf_path

    repaired = pdf_path.with_name(pdf_path.stem + "_fixed" + pdf_path.suffix)
    try:
        # --repair input output
        cmd = [qpdf, "--repair", str(pdf_path), str(repaired)]
        logger.info("Repairing PDF with qpdf: %s", " ".join(cmd))
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            logger.warning("qpdf repair failed (rc=%s). stderr=%s", proc.returncode, proc.stderr[:500])
            return pdf_path

        # Quick signature check
        if repaired.exists():
            with open(repaired, "rb") as f:
                if f.read(4) == b"%PDF":
                    logger.info("qpdf repair succeeded: %s", str(repaired))
                    return repaired

        return pdf_path
    except Exception as e:
        logger.warning("qpdf repair exception: %s", str(e))
        return pdf_path


def download_pdf(pdf_url: str) -> Tuple[Optional[Path], Optional[str]]:
    try:
        logger.info("Downloading PDF from: %s", pdf_url)

        headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/pdf,application/octet-stream,*/*",
            "Accept-Language": "en-US,en;q=0.9",
        }

        resp = requests.get(
            pdf_url,
            stream=True,
            timeout=60,
            headers=headers,
            allow_redirects=True,
        )
        resp.raise_for_status()

        first_chunk = None
        chunks: List[bytes] = []

        for chunk in resp.iter_content(chunk_size=8192):
            if not chunk:
                continue
            if first_chunk is None:
                first_chunk = chunk
                if not is_pdf_content(chunk):
                    # If it looks like HTML, fail fast
                    if chunk.startswith(b"<!DOCTYPE") or chunk.startswith(b"<html"):
                        logger.error("Received HTML instead of PDF from %s", pdf_url)
                        return None, None
                    logger.warning("First bytes do not look like PDF: %r", chunk[:50])
            chunks.append(chunk)

        if not chunks:
            logger.error("No content received from URL")
            return None, None

        content = b"".join(chunks)
        if not is_pdf_content(content):
            logger.error("Downloaded content is not a PDF. Starts with: %r", content[:120])
            debug_file = DOWNLOAD_FOLDER / f"debug_response_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            debug_file.write_bytes(content[:5000])
            logger.info("Saved debug response to: %s", str(debug_file))
            return None, None

        # Determine filename from headers or URL
        filename = None
        cd = resp.headers.get("Content-Disposition")
        if cd and "filename=" in cd:
            filename = cd.split("filename=")[1].strip().strip("\"'")

        if not filename:
            parsed = urlparse(pdf_url)
            # handle proxy url param
            if "proxy-pdf" in pdf_url and "url=" in pdf_url:
                q = parse_qs(parsed.query)
                if "url" in q:
                    actual_url = unquote(q["url"][0])
                    ap = urlparse(actual_url)
                    parts = ap.path.strip("/").split("/")
                    if parts and parts[-1]:
                        filename = parts[-1] + ".pdf"

            if not filename:
                parts = parsed.path.strip("/").split("/")
                if parts and parts[-1]:
                    filename = parts[-1]

        if not filename:
            filename = f"document_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

        if not filename.lower().endswith(".pdf"):
            filename += ".pdf"

        filename = safe_filename(filename)

        path = DOWNLOAD_FOLDER / filename
        if path.exists():
            path = DOWNLOAD_FOLDER / f"{Path(filename).stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

        path.write_bytes(content)
        logger.info("Saved PDF: %s (%d bytes)", str(path), path.stat().st_size)

        # Optional repair
        path = try_qpdf_repair(path)

        return path, path.name

    except requests.exceptions.RequestException as e:
        logger.exception("Download failed: %s", str(e))
        return None, None
    except Exception as e:
        logger.exception("Unexpected download error: %s", str(e))
        return None, None


def upload_pdf_to_api(
    filepath: Path,
    filename: str,
    scope: str,
    recreate: bool,
    collection_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Uploads exactly like:
      curl -X POST UPLOAD_API_URL \
        -H 'accept: application/json' \
        -F 'files=@file.pdf;type=application/pdf' \
        -F 'scope=string' \
        -F 'collection=...' \
        -F 'recreate=false'
    """
    if not filepath.exists():
        return {"success": False, "error": f"File not found: {str(filepath)}"}

    # PDF signature check
    with open(filepath, "rb") as f:
        if f.read(4) != b"%PDF":
            return {"success": False, "error": "File is not a valid PDF (missing %PDF header)"}

    raw_collection = derive_collection_name(filename, collection_override)
    collection = sanitize_collection(raw_collection, COLLECTION_SANITIZE_MODE)
    recreate_value = "true" if recreate else "false"

    headers = {"accept": "application/json"}  # DO NOT set Content-Type manually

    def _do_post(collection_name: str) -> requests.Response:
        data = [
            ("scope", scope),
            ("collection", collection_name),
            ("recreate", recreate_value),
        ]
        with open(filepath, "rb") as fobj:
            files = [("files", (filename, fobj, "application/pdf"))]
            return requests.post(
                UPLOAD_API_URL,
                headers=headers,
                files=files,
                data=data,
                timeout=300,
            )

    # First attempt
    logger.info("Uploading to %s | collection=%s | recreate=%s", UPLOAD_API_URL, collection, recreate_value)
    resp = _do_post(collection)

    # Retry with stricter alnum-only collection if enabled and failed
    used_collection = collection
    if resp.status_code >= 400 and RETRY_WITH_ALNUM_COLLECTION:
        alnum_collection = sanitize_collection(raw_collection, "alnum")
        if alnum_collection != collection:
            logger.warning(
                "Upload failed (status=%s). Retrying with alnum-only collection: %s",
                resp.status_code,
                alnum_collection,
            )
            resp = _do_post(alnum_collection)
            used_collection = alnum_collection

    body_text = ""
    try:
        body_text = resp.text
    except Exception:
        body_text = "<unreadable response body>"

    logger.info("Upload response status=%s body=%s", resp.status_code, body_text[:800])

    if resp.status_code >= 400:
        # Try JSON parse
        err_payload: Any
        try:
            err_payload = resp.json()
        except Exception:
            err_payload = body_text

        return {
            "success": False,
            "error": f"{resp.status_code} {resp.reason}: {body_text[:300]}",
            "details": {
                "status_code": resp.status_code,
                "reason": resp.reason,
                "url": UPLOAD_API_URL,
                "error_response": err_payload,
                "raw_collection": raw_collection,
                "sent_collection": used_collection,
                "sanitize_mode": COLLECTION_SANITIZE_MODE,
                "retried_with_alnum": (used_collection != collection),
            },
            "collection": used_collection,
        }

    # Success
    try:
        out = resp.json()
    except Exception:
        out = {"raw_response": body_text}

    return {
        "success": True,
        "status_code": resp.status_code,
        "response": out,
        "collection": used_collection,
    }


def cleanup_file(filepath: Path) -> bool:
    try:
        if filepath.exists():
            filepath.unlink()
            logger.info("Deleted file: %s", str(filepath))
            return True
        return False
    except Exception as e:
        logger.warning("Cleanup failed: %s", str(e))
        return False


# ------------------------
# Routes
# ------------------------
@app.post(
    f"{API_PREFIX}/process",
    response_model=SuccessResponse,
    responses={400: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
)
def process_pdf(req: PDFRequest):
    path, filename = download_pdf(req.pdf_url)
    if not path or not filename:
        raise HTTPException(status_code=500, detail={"success": False, "error": "Failed to download a valid PDF"})

    upload_result = upload_pdf_to_api(
        filepath=path,
        filename=filename,
        scope=req.scope,
        recreate=req.recreate,
        collection_override=req.collection_override,
    )

    collection = upload_result.get("collection", sanitize_collection(Path(filename).stem, COLLECTION_SANITIZE_MODE))

    if upload_result.get("success") is True:
        if not req.keep_file:
            cleanup_file(path)
            filepath_info = f"{str(path)} (deleted after upload)"
        else:
            filepath_info = str(path)

        return SuccessResponse(
            success=True,
            message="PDF processed and uploaded successfully",
            filename=filename,
            collection=collection,
            filepath=filepath_info,
            upload_response=upload_result.get("response", {}),
        )

    # Upload failed
    raise HTTPException(
        status_code=500,
        detail={
            "success": False,
            "error": f"Upload failed: {upload_result.get('error', 'Unknown error')}",
            "details": upload_result.get("details", {}),
            "filepath": str(path),
            "collection": collection,
        },
    )


@app.get(f"{API_PREFIX}/files", response_model=ListFilesResponse)
def list_files():
    files: List[FileInfo] = []
    for p in DOWNLOAD_FOLDER.iterdir():
        if not p.is_file():
            continue
        is_pdf = p.name.lower().endswith(".pdf")
        st = p.stat()
        files.append(
            FileInfo(
                filename=p.name,
                collection=p.stem if is_pdf else None,
                size_bytes=st.st_size,
                size_mb=round(st.st_size / (1024 * 1024), 2),
                is_pdf=is_pdf,
                modified=datetime.fromtimestamp(st.st_mtime).isoformat(),
            )
        )
    files.sort(key=lambda x: x.modified, reverse=True)
    return ListFilesResponse(
        success=True,
        download_folder=str(DOWNLOAD_FOLDER),
        total_files=len(files),
        files=files,
    )


@app.delete(f"{API_PREFIX}/files/{{filename}}")
def delete_file(filename: str):
    path = resolve_in_download_folder(filename)
    if not path.exists():
        raise HTTPException(status_code=404, detail={"success": False, "error": f"File not found: {filename}"})
    if not cleanup_file(path):
        raise HTTPException(status_code=500, detail={"success": False, "error": f"Failed to delete: {filename}"})
    return {"success": True, "message": f"File deleted: {filename}"}


@app.get(f"{API_PREFIX}/health", response_model=HealthResponse)
def health():
    return HealthResponse(
        status="healthy",
        service="PDF Processor API",
        upload_endpoint=UPLOAD_API_URL,
        download_folder=str(DOWNLOAD_FOLDER),
    )


@app.get(f"{API_PREFIX}/config")
def config():
    return {
        "upload_api_url": UPLOAD_API_URL,
        "download_folder": str(DOWNLOAD_FOLDER),
        "collection_policy": COLLECTION_POLICY,
        "collection_sanitize_mode": COLLECTION_SANITIZE_MODE,
        "retry_with_alnum_collection": RETRY_WITH_ALNUM_COLLECTION,
        "repair_pdf_with_qpdf": REPAIR_PDF_WITH_QPDF,
        "note": "collection defaults to PDF name (stem) then sanitized; override via collection_override",
    }


# Optional helper info when running "python main.py" (still recommend uvicorn)
if __name__ == "__main__":
    ip = get_local_ip()
    port = int(os.getenv("PORT", "5000"))
    print("\n" + "=" * 70)
    print("🚀 PDF Processor API (FastAPI)")
    print("=" * 70)
    print(f"Docs:   http://localhost:{port}/docs  |  http://{ip}:{port}/docs")
    print(f"API:    http://localhost:{port}{API_PREFIX}")
    print(f"Folder: {DOWNLOAD_FOLDER}")
    print(f"Upload: {UPLOAD_API_URL}")
    print("=" * 70 + "\n")
    print("Start with:")
    print(f"  uvicorn main:app --host 0.0.0.0 --port {port} --reload")
