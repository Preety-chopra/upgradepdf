import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import fitz
from fastapi import FastAPI

from app.api.routes import jobs, pdf
from app.core.config import settings
from app.core.database import get_db
from app.models.job import JobOperation, JobStatus
from app.workers.tasks import compress_pdf_task


class CompressionApiTests(unittest.IsolatedAsyncioTestCase):
    async def request(self, target=None):
        # Exercise multipart validation through ASGI without a live database or broker.
        application = FastAPI()
        application.include_router(pdf.router, prefix="/api/pdf")
        application.dependency_overrides[get_db] = lambda: None
        body = (
            b'--boundary\r\nContent-Disposition: form-data; name="file"; filename="test.pdf"\r\n'
            b'Content-Type: application/pdf\r\n\r\n%PDF-test\r\n'
        )
        if target is not None:
            body += (
                '--boundary\r\nContent-Disposition: form-data; name="target_size_bytes"\r\n\r\n'
                f'{target}\r\n'
            ).encode()
        body += b'--boundary--\r\n'
        messages = []

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            messages.append(message)

        await application({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": "POST", "scheme": "http", "path": "/api/pdf/compress",
            "raw_path": b"/api/pdf/compress", "query_string": b"",
            "headers": [(b"content-type", b"multipart/form-data; boundary=boundary")],
            "client": ("127.0.0.1", 1234), "server": ("test", 80),
        }, receive, send)
        return next(message["status"] for message in messages if message["type"] == "http.response.start")

    async def test_target_size_and_legacy_level_requests_enqueue_correctly(self):
        with (
            patch.object(pdf, "save_uploaded_pdf", new_callable=AsyncMock),
            patch.object(pdf, "create_job"),
            patch.object(pdf, "create_job_id", return_value="test-job"),
            patch.object(pdf, "set_task_id"),
            patch.object(pdf.compress_pdf_task, "delay", return_value=SimpleNamespace(id="task")) as enqueue,
        ):
            self.assertEqual(await self.request("500000"), 200)
            enqueue.assert_called_once_with("test-job", "balanced", 500000)
            enqueue.reset_mock()
            self.assertEqual(await self.request(), 200)
            enqueue.assert_called_once_with("test-job", "balanced", None)

    async def test_invalid_target_sizes_are_rejected_before_upload_or_enqueue(self):
        with (
            patch.object(pdf, "save_uploaded_pdf", new_callable=AsyncMock) as save,
            patch.object(pdf.compress_pdf_task, "delay") as enqueue,
        ):
            for value in ("0", "-1", "1.5", "nan", "9007199254740992"):
                with self.subTest(value=value):
                    self.assertEqual(await self.request(value), 422)
            save.assert_not_called()
            enqueue.assert_not_called()


class CompressionJobTests(unittest.TestCase):
    def test_worker_target_survives_job_polling_and_reports_actual_outcome(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            uploads, outputs = root / "uploads", root / "outputs"
            source = uploads / "test-job" / "input.pdf"
            source.parent.mkdir(parents=True)
            with fitz.open() as document:
                page = document.new_page()
                page.insert_text((72, 72), "Keep this text searchable")
                document.save(source, garbage=4, deflate=True, use_objstms=1)

            job = SimpleNamespace(
                id="test-job", task_id="task", operation=JobOperation.COMPRESS,
                status=JobStatus.COMPLETED, input_filename="test.pdf",
                output_filename="compressed.pdf", error_message=None,
                created_at=datetime.now(), started_at=None, completed_at=None, purged_at=None,
            )
            with (
                patch.object(settings, "UPLOAD_DIR", str(uploads)),
                patch.object(settings, "OUTPUT_DIR", str(outputs)),
                patch("app.workers.tasks.mark_job_processing"),
                patch("app.workers.tasks.mark_job_completed") as completed,
                patch.object(jobs, "get_job_by_id", return_value=job),
            ):
                for target in (1, source.stat().st_size):
                    with self.subTest(target=target):
                        task_result = compress_pdf_task.run("test-job", "balanced", target)
                        response = jobs.get_job_status("test-job", db=None)
                        self.assertEqual(response.target_size_bytes, target)
                        self.assertEqual(response.target_met, response.output_size_bytes <= target)
                        self.assertEqual(response.target_met, task_result["target_met"])
                        self.assertIsNotNone(response.download_url)
                        with fitz.open(outputs / "test-job" / "compressed.pdf") as result:
                            self.assertIn("Keep this text searchable", result[0].get_text())
                self.assertEqual(completed.call_count, 2)


if __name__ == "__main__":
    unittest.main()
