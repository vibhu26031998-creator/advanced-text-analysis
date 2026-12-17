"""
Turns an uploaded file (txt/csv/json) or a URL into a single plain-text
string ready for the preprocessing pipeline. Raises ValueError with a
user-safe message on anything invalid — callers must not leak raw
tracebacks to the UI (master spec rule #32).
"""
import csv
import io
import json

ALLOWED_EXTENSIONS = {"txt", "csv", "json"}
MAX_TEXT_LENGTH = 2_000_000  # ~2M characters safety cap


def validate_extension(filename: str) -> str:
    if "." not in filename:
        raise ValueError("File has no extension. Allowed types: TXT, CSV, JSON.")
    ext = filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '.{ext}'. Allowed types: TXT, CSV, JSON.")
    return ext


def extract_text_from_upload(filename: str, raw_bytes: bytes) -> str:
    ext = validate_extension(filename)

    try:
        decoded = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        try:
            decoded = raw_bytes.decode("latin-1")
        except Exception:
            raise ValueError("Could not decode file as text. Please upload a UTF-8 encoded file.")

    if not decoded.strip():
        raise ValueError("The uploaded file is empty.")

    if ext == "txt":
        text = decoded

    elif ext == "csv":
        text_parts = []
        reader = csv.reader(io.StringIO(decoded))
        rows = list(reader)
        if not rows:
            raise ValueError("The uploaded CSV has no rows.")
        for row in rows:
            text_parts.append(" ".join(cell for cell in row if cell))
        text = "\n".join(text_parts)

    elif ext == "json":
        try:
            data = json.loads(decoded)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON file: {e.msg}")
        text = _flatten_json_to_text(data)

    else:
        raise ValueError("Unsupported file type.")

    text = text.strip()
    if not text:
        raise ValueError("No extractable text found in the uploaded file.")
    if len(text) > MAX_TEXT_LENGTH:
        text = text[:MAX_TEXT_LENGTH]
    return text


def _flatten_json_to_text(data) -> str:
    """Recursively pull every string value out of arbitrary JSON."""
    parts: list[str] = []

    def walk(node):
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
        # numbers/bools/None are skipped — not meaningful analysis text

    walk(data)
    return "\n".join(parts)


def extract_text_from_url(url: str, timeout: int = 10) -> str:
    """Fetch a URL and extract readable text. Raises ValueError on any failure."""
    import requests
    from bs4 import BeautifulSoup

    if not (url.startswith("http://") or url.startswith("https://")):
        raise ValueError("URL must start with http:// or https://")

    try:
        resp = requests.get(url, timeout=timeout, headers={"User-Agent": "AdvancedTextAnalysis/1.0"})
    except requests.exceptions.RequestException:
        raise ValueError("Could not reach that URL. It may be blocked, offline, or invalid.")

    if resp.status_code != 200:
        raise ValueError(f"URL returned HTTP {resp.status_code}.")

    content_type = resp.headers.get("Content-Type", "")
    if "text/html" not in content_type and "text/plain" not in content_type:
        raise ValueError("URL does not appear to point to readable text/HTML content.")

    if "text/plain" in content_type:
        text = resp.text
    else:
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
            tag.decompose()
        text = soup.get_text(separator=" ")

    text = " ".join(text.split())
    if not text.strip():
        raise ValueError("No readable text could be extracted from that URL.")
    return text[:MAX_TEXT_LENGTH]
