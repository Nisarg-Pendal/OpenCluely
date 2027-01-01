#!/usr/bin/env python3
"""Upload any PDF, Markdown, TXT, or DOCX file into a Gemini File Search Store."""
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request

BASE = "https://generativelanguage.googleapis.com"


def req(method, url, key, body=None, headers=None):
    hdrs = {"x-goog-api-key": key}
    if headers:
        hdrs.update(headers)
    data = None
    if body is not None:
        if isinstance(body, (dict, list)):
            data = json.dumps(body).encode()
            hdrs.setdefault("Content-Type", "application/json")
        else:
            data = body
    r = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(r, timeout=120) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def main():
    if len(sys.argv) < 3:
        print("Usage: GEMINI_API_KEY=... python3 scripts/upload_to_rag.py <store_name> <file_path>")
        sys.exit(1)

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        print("Error: set GEMINI_API_KEY environment variable first.")
        sys.exit(1)

    store_name = sys.argv[1].strip()
    file_path = sys.argv[2]
    display_name = os.path.basename(file_path)
    mime_type, _ = mimetypes.guess_type(file_path)
    if not mime_type:
        mime_type = "text/markdown" if file_path.endswith(".md") else "application/octet-stream"

    with open(file_path, "rb") as f:
        file_bytes = f.read()

    boundary = "----NotedRagUploadBoundary98765"
    meta = json.dumps({"displayName": display_name}).encode()
    body = (
        f"--{boundary}\r\n"
        f"Content-Type: application/json; charset=UTF-8\r\n\r\n"
    ).encode() + meta + (
        f"\r\n--{boundary}\r\n"
        f"Content-Type: {mime_type}\r\n\r\n"
    ).encode() + file_bytes + f"\r\n--{boundary}--\r\n".encode()

    print(f"Uploading {display_name} ({len(file_bytes)} bytes, {mime_type}) to {store_name}...")
    code, op = req(
        "POST",
        f"{BASE}/upload/v1beta/{store_name}:uploadToFileSearchStore?uploadType=multipart",
        key,
        body=body,
        headers={"Content-Type": f"multipart/related; boundary={boundary}"},
    )
    if code != 200:
        print(f"Upload failed ({code}): {op}")
        sys.exit(1)

    op_name = op["name"]
    while not op.get("done"):
        time.sleep(3)
        code, op = req("GET", f"{BASE}/v1beta/{op_name}", key)
        if code != 200:
            print(f"Polling failed ({code}): {op}")
            sys.exit(1)

    if op.get("error"):
        print(f"Indexing failed: {op['error']}")
        sys.exit(1)

    print("Done! Indexed cleanly into:", store_name)


if __name__ == "__main__":
    main()
