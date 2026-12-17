"""Check the deployed orientation/merge flow through a frontend's API proxy.

Run inside the backend container, with --base-url pointing to the frontend.
Uses synthetic PDFs only; normal job retention cleans up the test merge.
"""

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

import fitz


def sample_pdf():
    with fitz.open() as document:
        for number, rotation in enumerate((0, 90, 180), 1):
            page = document.new_page(width=300, height=500)
            page.insert_text((40, 80), f"Smoke test page {number}")
            page.set_rotation(rotation)
        return document.tobytes()


def request(base_url, path, *, files=None, fields=None, host_header=None):
    url = urllib.parse.urljoin(base_url.rstrip("/") + "/", path)
    headers = {}
    if host_header:
        headers["Host"] = host_header
    body = None
    if files is not None:
        boundary = uuid.uuid4().hex
        parts = []
        for name, value in (fields or {}).items():
            parts.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
            )
        for name, filename, data in files:
            parts.append(
                f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\nContent-Type: application/pdf\r\n\r\n'.encode()
                + data + b"\r\n"
            )
        body = b"".join(parts) + f"--{boundary}--\r\n".encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, headers), timeout=30) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{url} returned HTTP {error.code}: {error.read(500).decode(errors='replace')}") from error


def check(base_url, host_header=None):
    def fetch(path, **kwargs):
        return request(base_url, path, host_header=host_header, **kwargs)

    fetch("/tools/merge")
    source = sample_pdf()
    # Repeat from the original input, as when retrying Merge after saving edits.
    for attempt in range(1, 4):
        oriented = fetch(
            "/api/pdf/change-orientation",
            files=[("file", "original.pdf", source)],
            fields={"rotations": json.dumps({"1": 90, "2": 270})},
        )
        with fitz.open(stream=oriented, filetype="pdf") as document:
            assert [page.rotation for page in document] == [90, 0, 180]
        print(f"Orientation attempt {attempt}: passed", flush=True)

    response = json.loads(fetch(
        "/api/pdf/merge",
        files=[("files", "oriented.pdf", oriented), ("files", "unchanged.pdf", source)],
    ))
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        job = json.loads(fetch(f"/api/jobs/{response['job_id']}"))
        if job["status"] == "completed":
            break
        if job["status"] in ("failed", "purged"):
            raise RuntimeError(f"Merge failed: {job.get('error_message') or job['status']}")
        time.sleep(0.5)
    else:
        raise TimeoutError("The test merge did not finish within 60 seconds.")

    merged = fetch(job["download_url"])
    with fitz.open(stream=merged, filetype="pdf") as document:
        rotations = [page.rotation for page in document]
        assert rotations == [90, 0, 180, 0, 90, 180], rotations
        assert all("Smoke test page" in page.get_text() for page in document)
    print(f"Merge and download through {base_url}: passed; rotations={rotations}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--host-header", help="Match the browser Host header when checking a Vite frontend over Docker DNS.")
    arguments = parser.parse_args()
    check(arguments.base_url, arguments.host_header)
