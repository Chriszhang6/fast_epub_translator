import os
import uuid
import json
import asyncio
import threading
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Form, Request
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

from translator import translator
from epub_processor import process_epub

app = FastAPI(title="EPUB 翻译器")

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

# In-memory task registry
tasks: dict[str, dict] = {}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/api/upload")
async def upload_file(
    file: UploadFile = File(...),
    model: str = Form("marian"),
):
    if not file.filename or not file.filename.lower().endswith(".epub"):
        return {"error": "请上传 EPUB 格式的文件"}

    if model not in ("marian", "nllb"):
        return {"error": "不支持的模型类型"}

    task_id = uuid.uuid4().hex
    input_path = UPLOAD_DIR / f"{task_id}_input.epub"
    output_path = OUTPUT_DIR / f"{task_id}_output.epub"

    content = await file.read()
    with open(input_path, "wb") as f:
        f.write(content)

    tasks[task_id] = {
        "status": "processing",
        "progress": 0,
        "total": 100,
        "message": "正在排队...",
        "input_path": str(input_path),
        "output_path": str(output_path),
        "filename": file.filename,
    }

    thread = threading.Thread(
        target=_run_translation,
        args=(task_id, str(input_path), str(output_path), model),
        daemon=True,
    )
    thread.start()

    return {"task_id": task_id}


def _run_translation(task_id: str, input_path: str, output_path: str, model_type: str):
    try:
        def progress_callback(current, total, message):
            tasks[task_id].update(
                {"progress": current, "total": total, "message": message}
            )

        process_epub(input_path, output_path, translator, model_type, progress_callback)

        tasks[task_id].update(
            {
                "status": "completed",
                "progress": 100,
                "total": 100,
                "message": "翻译完成！",
            }
        )
    except Exception as e:
        tasks[task_id].update(
            {"status": "error", "message": f"翻译出错：{e}"}
        )


@app.get("/api/progress/{task_id}")
async def get_progress(task_id: str):
    """Server-Sent Events endpoint for real-time progress."""

    async def event_stream():
        while True:
            if task_id not in tasks:
                yield f"data: {json.dumps({'status': 'error', 'message': '任务不存在'})}\n\n"
                break

            task = tasks[task_id]
            payload = {
                "status": task["status"],
                "progress": task["progress"],
                "total": task["total"],
                "message": task["message"],
            }
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

            if task["status"] in ("completed", "error"):
                break

            await asyncio.sleep(0.5)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@app.get("/api/download/{task_id}")
async def download_file(task_id: str):
    if task_id not in tasks:
        return {"error": "任务不存在"}

    task = tasks[task_id]
    if task["status"] != "completed":
        return {"error": "翻译尚未完成"}

    output_path = task["output_path"]
    if not os.path.exists(output_path):
        return {"error": "输出文件不存在"}

    original_name = task["filename"]
    name_without_ext = os.path.splitext(original_name)[0]
    download_name = f"{name_without_ext}_中文.epub"

    return FileResponse(
        output_path,
        filename=download_name,
        media_type="application/epub+zip",
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
