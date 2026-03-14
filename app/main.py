import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .models import GenerateRequest, GenerateResponse, SimpleGenerateRequest
from .pdf_generator_pyecharts_drive_use import render_pdf, ensure_output_dir, OUTPUT_DIR_NAME, main as render_from_text
from .pdf_generator_pyecharts_leadership_use import main as render_from_text_leadership
from .pdf_generator_pyecharts_bigfive_use import main as render_from_text_bigfive
from .pdf_review import router as pdf_review_router


from .group_study.generate_word_report_api import generate_complete_doc
from .models import GroupStudyGenerateRequest


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(BASE_DIR)

app = FastAPI(title="PDF Generator Demo API", version="1.0.0")

# Allow CORS for demo
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure output dir and mount static
static_dir = ensure_output_dir(ROOT_DIR)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Include PDF review router
app.include_router(pdf_review_router)


@app.get("/")
def root():
    return {"message": "PDF Generator Demo API", "endpoints": ["POST /generate", "GET /download/{filename}"]}


# @app.post("/generate", response_model=GenerateResponse)
# def generate(req: GenerateRequest, request: Request):
#     try:
#         filename = render_pdf(
#             base_dir=ROOT_DIR,
#             title=req.title,
#             subtitle=req.subtitle,
#             name=req.name,
#             review_text=req.review_text,
#             analysis_text=req.analysis_text,
#             scores=req.scores,
#             image_url=str(req.image_url) if req.image_url else None,
#             radar_option=req.radar_option,
#             chord_option=req.chord_option,
#             evaluation_chord_option=req.evaluation_chord_option,
#         )
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"生成失败: {e}")

#     # Build absolute download URL
#     base_url = str(request.base_url).rstrip("/")
#     # 强制使用 HTTPS 协议
#     if base_url.startswith("http://"):
#         base_url = base_url.replace("http://", "https://", 1)
#     download_url = f"{base_url}/download/{filename}"
#     return GenerateResponse(download_url=download_url, filename=filename)


@app.post("/generate_by_text", response_model=GenerateResponse)
def generate_by_text(req: SimpleGenerateRequest, request: Request):
    try:
        filename = render_from_text(req.grades, req.times)
        if not filename:            
            raise ValueError("生成失败")
    except Exception as e:
        print("error: ", e)
        raise HTTPException(status_code=500, detail=f"生成失败: {e}")

    base_url = str(request.base_url).rstrip("/")
    # 强制使用 HTTPS 协议
    if base_url.startswith("http://"):
        base_url = base_url.replace("http://", "https://", 1)
    download_url = f"{base_url}/download/{filename}"
    return GenerateResponse(download_url=download_url, filename=filename)
    # return GenerateResponse(download_url=download_url)



@app.post("/generate_by_text_leadership", response_model=GenerateResponse)
def generate_by_text_leadership(req: SimpleGenerateRequest, request: Request):
    try:
        filename = render_from_text_leadership(req.grades, req.times)
        if not filename:            
            raise ValueError("生成失败")
    except Exception as e:
        print("error: ", e)
        raise HTTPException(status_code=500, detail=f"生成失败: {e}")

    base_url = str(request.base_url).rstrip("/")
    # 强制使用 HTTPS 协议
    if base_url.startswith("http://"):
        base_url = base_url.replace("http://", "https://", 1)
    download_url = f"{base_url}/download/{filename}"
    return GenerateResponse(download_url=download_url, filename=filename)
    # return GenerateResponse(download_url=download_url)



@app.post("/generate_by_text_bigfive", response_model=GenerateResponse)
def generate_by_text_bigfive(req: SimpleGenerateRequest, request: Request):
    try:
        filename = render_from_text_bigfive(req.grades, req.times)
        if not filename:            
            raise ValueError("生成失败")
    except Exception as e:
        print("error: ", e)
        raise HTTPException(status_code=500, detail=f"生成失败: {e}")

    base_url = str(request.base_url).rstrip("/")
    # 强制使用 HTTPS 协议
    if base_url.startswith("http://"):
        base_url = base_url.replace("http://", "https://", 1)
    download_url = f"{base_url}/download/{filename}"
    return GenerateResponse(download_url=download_url, filename=filename)
    # return GenerateResponse(download_url=download_url)


@app.post("/generate_group_study_report", response_model=GenerateResponse)
def generate_group_study_report(req: GroupStudyGenerateRequest, request: Request):
    try:
        input_path = os.path.join(BASE_DIR, "group_study", "第一部分.docx")
        if not os.path.exists(input_path):
            raise FileNotFoundError(f"未找到模板文件: {input_path}")
            
        filename = generate_complete_doc(input_path=input_path, user_ids=req.user_ids)
        if not filename:            
            raise ValueError("生成失败")
        
        # 提取文件名
        filename = os.path.basename(filename)
    except Exception as e:
        print("error: ", e)
        raise HTTPException(status_code=500, detail=f"生成失败: {e}")

    base_url = str(request.base_url).rstrip("/")
    # 强制使用 HTTPS 协议
    if base_url.startswith("http://"):
        base_url = base_url.replace("http://", "https://", 1)
    
    # 假设 word 文件也存放在 OUTPUT_DIR_NAME 目录中，如果存在静默下载或需通过其他接口
    download_url = f"{base_url}/download_word/{filename}"
    return GenerateResponse(download_url=download_url, filename=filename)



@app.get("/download_word/{filename}")
def download_word(filename: str):
    if ".." in filename or "/" in filename:
        raise HTTPException(status_code=400, detail="非法文件名")
    if not filename.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="仅允许下载 Word 文件")

    file_path = os.path.join(ROOT_DIR, OUTPUT_DIR_NAME, filename)
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")

    return FileResponse(file_path, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", filename=filename)

@app.get("/download/{filename}")
def download(filename: str):
    # Security: restrict to static dir and pdf files
    if ".." in filename or "/" in filename:
        raise HTTPException(status_code=400, detail="非法文件名")
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅允许下载 PDF 文件")

    file_path = os.path.join(ROOT_DIR, OUTPUT_DIR_NAME, filename)
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")

    return FileResponse(file_path, media_type="application/pdf", filename=filename)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

