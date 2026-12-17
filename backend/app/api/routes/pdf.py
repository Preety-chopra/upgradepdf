from typing import List, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.services.orientation_service import orientation_download_filename, orient_pdf_bytes

from app.core.database import get_db
from app.models.job import JobOperation
from app.services.file_service import (
    create_job_id,
    save_uploaded_pdf,
    save_uploaded_pdfs,
)
from app.services.job_service import create_job, set_task_id
from app.workers.tasks import (
    compare_pdf_task,
    compress_pdf_task,
    delete_pages_pdf_task,
    merge_pdf_task,
    optimize_pdf_task,
    reorder_pdf_task,
    rotate_pdf_task,
    split_pdf_task,
)

router = APIRouter()


@router.post("/change-orientation")
async def change_orientation_api(
    file: UploadFile = File(...),
    rotations: str = Form("{}", max_length=1000000),
):
    """Shared orientation step for every PDF workflow; no retained temporary files."""
    limit = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    source = await file.read(limit + 1)
    if len(source) > limit:
        raise HTTPException(413, f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.")
    try:
        output = await run_in_threadpool(orient_pdf_bytes, source, rotations)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return Response(
        content=output,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=utf-8''{quote(orientation_download_filename(file.filename), safe='')}",
            "Cache-Control": "no-store",
            "X-Robots-Tag": "noindex, nofollow",
        },
    )

OPTIMIZATION_OPTIONS = {
    "vectorize_text",
    "invert_colors",
    "deskew",
    "whiten_background",
    "darken_text",
    "enhance_font_weight",
}


@router.post("/compare")
async def compare_pdf_api(
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    if len(files) != 2:
        raise HTTPException(
            status_code=400,
            detail="Exactly two PDF files are required for comparison.",
        )

    job_id = create_job_id()
    await save_uploaded_pdfs(files=files, job_id=job_id)
    create_job(
        db=db,
        job_id=job_id,
        operation=JobOperation.COMPARE,
        input_filename=f"{files[0].filename} vs {files[1].filename}",
    )

    task = compare_pdf_task.delay(job_id)
    set_task_id(db=db, job_id=job_id, task_id=task.id)

    return {
        "message": "PDF comparison job started.",
        "job_id": job_id,
        "task_id": task.id,
        "job_status_url": f"/api/jobs/{job_id}",
        "task_status_url": f"/api/files/status/{task.id}",
    }


@router.post("/compress")
async def compress_pdf_api(
    file: UploadFile = File(...),
    quality: Literal["light", "balanced", "strong"] = Form("balanced"),
    target_size_bytes: int | None = Form(None, gt=0, le=9007199254740991),
    db: Session = Depends(get_db),
):
    job_id = create_job_id()

    await save_uploaded_pdf(file=file, job_id=job_id)

    create_job(
        db=db,
        job_id=job_id,
        operation=JobOperation.COMPRESS,
        input_filename=file.filename,
    )

    task = compress_pdf_task.delay(job_id, quality, target_size_bytes)
    set_task_id(db=db, job_id=job_id, task_id=task.id)

    return {
        "message": "Compression job started.",
        "job_id": job_id,
        "task_id": task.id,
        "quality": quality,
        "target_size_bytes": target_size_bytes,
        "job_status_url": f"/api/jobs/{job_id}",
        "task_status_url": f"/api/files/status/{task.id}",
    }


@router.post("/optimize")
async def optimize_pdf_api(
    file: UploadFile = File(...),
    options: List[str] = Form(...),
    db: Session = Depends(get_db),
):
    selected_options = list(dict.fromkeys(options))
    invalid_options = set(selected_options) - OPTIMIZATION_OPTIONS
    if invalid_options:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported optimization option: {sorted(invalid_options)[0]}.",
        )
    if not selected_options:
        raise HTTPException(status_code=422, detail="Select at least one optimization option.")

    job_id = create_job_id()
    await save_uploaded_pdf(file=file, job_id=job_id)
    create_job(
        db=db,
        job_id=job_id,
        operation=JobOperation.OPTIMIZE,
        input_filename=file.filename,
    )
    task = optimize_pdf_task.delay(job_id, selected_options)
    set_task_id(db=db, job_id=job_id, task_id=task.id)

    return {
        "message": "Optimization job started.",
        "job_id": job_id,
        "task_id": task.id,
        "options": selected_options,
        "job_status_url": f"/api/jobs/{job_id}",
        "task_status_url": f"/api/files/status/{task.id}",
    }


@router.post("/merge")
async def merge_pdf(
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    job_id = create_job_id()

    await save_uploaded_pdfs(files=files, job_id=job_id)

    create_job(
        db=db,
        job_id=job_id,
        operation=JobOperation.MERGE,
        input_filename=f"{len(files)} PDF files",
    )

    task = merge_pdf_task.delay(job_id)

    set_task_id(
        db=db,
        job_id=job_id,
        task_id=task.id,
    )

    return {
        "message": "Merge job started.",
        "job_id": job_id,
        "task_id": task.id,
        "job_status_url": f"/api/jobs/{job_id}",
        "task_status_url": f"/api/files/status/{task.id}",
    }


@router.post("/split")
async def split_pdf(
    file: UploadFile = File(...),
    pages: str = Form(...),
    db: Session = Depends(get_db),
):
    job_id = create_job_id()

    await save_uploaded_pdf(file=file, job_id=job_id)

    create_job(
        db=db,
        job_id=job_id,
        operation=JobOperation.SPLIT,
        input_filename=file.filename,
    )

    task = split_pdf_task.delay(job_id, pages)

    set_task_id(
        db=db,
        job_id=job_id,
        task_id=task.id,
    )

    return {
        "message": "Split job started.",
        "job_id": job_id,
        "task_id": task.id,
        "pages": pages,
        "job_status_url": f"/api/jobs/{job_id}",
        "task_status_url": f"/api/files/status/{task.id}",
    }


@router.post("/rotate")
async def rotate_pdf_api(
    file: UploadFile = File(...),
    pages: str = Form("all"),
    angle: int = Form(...),
    db: Session = Depends(get_db),
):
    job_id = create_job_id()

    await save_uploaded_pdf(file=file, job_id=job_id)

    create_job(
        db=db,
        job_id=job_id,
        operation=JobOperation.ROTATE,
        input_filename=file.filename,
    )

    task = rotate_pdf_task.delay(job_id, pages, angle)

    set_task_id(
        db=db,
        job_id=job_id,
        task_id=task.id,
    )

    return {
        "message": "Rotate job started.",
        "job_id": job_id,
        "task_id": task.id,
        "pages": pages,
        "angle": angle,
        "job_status_url": f"/api/jobs/{job_id}",
        "task_status_url": f"/api/files/status/{task.id}",
    }


@router.post("/delete-pages")
async def delete_pages_pdf_api(
    file: UploadFile = File(...),
    pages: str = Form(...),
    db: Session = Depends(get_db),
):
    job_id = create_job_id()

    await save_uploaded_pdf(file=file, job_id=job_id)

    create_job(
        db=db,
        job_id=job_id,
        operation=JobOperation.DELETE_PAGES,
        input_filename=file.filename,
    )

    task = delete_pages_pdf_task.delay(job_id, pages)

    set_task_id(
        db=db,
        job_id=job_id,
        task_id=task.id,
    )

    return {
        "message": "Delete pages job started.",
        "job_id": job_id,
        "task_id": task.id,
        "pages": pages,
        "job_status_url": f"/api/jobs/{job_id}",
        "task_status_url": f"/api/files/status/{task.id}",
    }


@router.post("/reorder-pages")
async def reorder_pages_pdf_api(
    file: UploadFile = File(...),
    page_order: str = Form(...),
    db: Session = Depends(get_db),
):
    job_id = create_job_id()

    await save_uploaded_pdf(file=file, job_id=job_id)

    create_job(
        db=db,
        job_id=job_id,
        operation=JobOperation.REORDER_PAGES,
        input_filename=file.filename,
    )

    task = reorder_pdf_task.delay(job_id, page_order)
    set_task_id(db=db, job_id=job_id, task_id=task.id)

    return {
        "message": "Page reorder job started.",
        "job_id": job_id,
        "task_id": task.id,
        "page_order": page_order,
        "job_status_url": f"/api/jobs/{job_id}",
        "task_status_url": f"/api/files/status/{task.id}",
    }
