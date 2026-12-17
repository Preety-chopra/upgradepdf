import json

import fitz


def orientation_download_filename(filename: str | None) -> str:
    name = (filename or "document.pdf").replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(character for character in name if character.isprintable()).strip()
    stem = name[:-4] if name.lower().endswith(".pdf") else name
    return f"{stem or 'document'}-orientation-changed.pdf"


def orient_pdf_bytes(source: bytes, rotations_json: str) -> bytes:
    """Apply clockwise deltas to original, one-based pages without rasterizing."""
    try:
        rotations = json.loads(rotations_json)
    except (ValueError, TypeError) as exc:
        raise ValueError("Page rotations must be a JSON object.") from exc
    if not isinstance(rotations, dict):
        raise ValueError("Page rotations must be a JSON object.")
    if not source.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF file.")

    try:
        document = fitz.open(stream=source, filetype="pdf")
    except Exception as exc:
        raise ValueError("Could not read this PDF.") from exc

    with document:
        if document.needs_pass:
            raise ValueError("Unlock password-protected PDFs before changing orientation.")
        if document.page_count < 1:
            raise ValueError("The PDF does not contain any pages.")
        # Validate the entire request before making changes.
        for page_number, angle in rotations.items():
            if (not page_number.isascii() or not page_number.isdecimal()
                    or str(int(page_number)) != page_number
                    or not 1 <= int(page_number) <= document.page_count):
                raise ValueError("Page numbers must identify existing pages, starting at 1.")
            if type(angle) is not int or angle not in (0, 90, 180, 270):
                raise ValueError("Page rotations must be 0, 90, 180, or 270 degrees.")
        if not any(rotations.values()):
            return source
        for page_number, angle in rotations.items():
            page = document[int(page_number) - 1]
            page.set_rotation((page.rotation + angle) % 360)
        return document.tobytes(garbage=3, deflate=True)
