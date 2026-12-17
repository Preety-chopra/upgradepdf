import asyncio
import io
import json
import tempfile
import unittest
from pathlib import Path

import fitz
from fastapi import HTTPException, UploadFile

from app.api.routes.pdf import change_orientation_api
from app.services.orientation_service import orient_pdf_bytes
from app.services.pdf_service import extract_pages, merge_pdfs, reorder_pdf


def sample_pdf():
    with fitz.open() as doc:
        for index, rotation in enumerate((0, 90, 180)):
            page = doc.new_page(width=300, height=500)
            page.insert_text((40, 80), f"Original page {index + 1}")
            page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(40, 60, 180, 90), "uri": "https://example.com"})
            page.set_rotation(rotation)
        doc.set_metadata({"title": "Orientation test"})
        return doc.tobytes()


class OrientationTests(unittest.TestCase):
    def test_independent_rotations_add_to_existing_orientation(self):
        output = orient_pdf_bytes(sample_pdf(), '{"1":90,"2":270}')
        with fitz.open(stream=output, filetype="pdf") as doc:
            self.assertEqual([page.rotation for page in doc], [90, 0, 180])
            self.assertGreater(doc[0].rect.width, doc[0].rect.height)
            self.assertLess(doc[1].rect.width, doc[1].rect.height)
            self.assertEqual(doc.metadata["title"], "Orientation test")
            for index, page in enumerate(doc):
                self.assertIn(f"Original page {index + 1}", page.get_text())
                self.assertEqual(page.get_links()[0]["uri"], "https://example.com")

    def test_reset_or_no_edits_returns_the_original_bytes(self):
        source = sample_pdf()
        for rotations in ('{}', '{"1":0}'):
            self.assertEqual(orient_pdf_bytes(source, rotations), source)

    def test_rejects_invalid_page_numbers_and_angles(self):
        for rotations in ('[]', 'null', 'bad json', '{"0":90}', '{"4":90}',
                          '{"01":90}', '{"-1":90}', '{"one":90}', '{"1":45}',
                          '{"1":true}', '{"1":"90"}', '{"1":90.0}', '{"1":-90}'):
            with self.subTest(rotations=rotations), self.assertRaises(ValueError):
                orient_pdf_bytes(sample_pdf(), rotations)

    def test_rejects_corrupt_or_locked_documents(self):
        for source in (b"not a PDF", b"%PDF-corrupt"):
            with self.assertRaises(ValueError):
                orient_pdf_bytes(source, '{}')
        with fitz.open(stream=sample_pdf(), filetype="pdf") as doc:
            locked = doc.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="owner", user_pw="secret")
        with self.assertRaisesRegex(ValueError, "password-protected"):
            orient_pdf_bytes(locked, '{"1":90}')

    def test_orientation_survives_merge_extract_and_reorder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.pdf"
            source.write_bytes(orient_pdf_bytes(sample_pdf(), '{"1":90,"2":180}'))
            outputs = [
                (merge_pdfs([source, source], root / "merge.pdf"), [90, 270, 180, 90, 270, 180]),
                (extract_pages(source, root / "split.pdf", "1,3"), [90, 180]),
                (reorder_pdf(source, root / "reorder.pdf", "3,1,2"), [180, 90, 270]),
            ]
            for path, expected in outputs:
                with self.subTest(path=path), fitz.open(path) as doc:
                    self.assertEqual([page.rotation for page in doc], expected)

    def test_endpoint_returns_pdf_without_caching_or_indexing(self):
        file = UploadFile(filename="test.pdf", file=io.BytesIO(sample_pdf()))
        result = asyncio.run(change_orientation_api(file=file, rotations='{"2":90}'))
        self.assertEqual(result.media_type, "application/pdf")
        self.assertEqual(result.headers["cache-control"], "no-store")
        self.assertEqual(result.headers["x-robots-tag"], "noindex, nofollow")
        self.assertEqual(result.headers["content-disposition"], "attachment; filename*=utf-8''test-orientation-changed.pdf")
        with fitz.open(stream=result.body, filetype="pdf") as doc:
            self.assertEqual(doc[1].rotation, 180)

    def test_endpoint_rejects_invalid_requests(self):
        file = UploadFile(filename="test.pdf", file=io.BytesIO(sample_pdf()))
        with self.assertRaises(HTTPException) as error:
            asyncio.run(change_orientation_api(file=file, rotations='{"1":13}'))
        self.assertEqual(error.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
