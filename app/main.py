import re
import urllib.parse
import unicodedata
import logging
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.services.tiktok_service import TikTokService
from app.services.transcode_service import TranscodeService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

app = FastAPI(
    title="TikTok Video & Audio Downloader",
    description="High quality TikTok downloader & multi-format transcoder (Resolution & Bitrate Selector)",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static and Templates mounting
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


class AnalyzeRequest(BaseModel):
    url: str


def sanitize_filename_ascii(name: str) -> str:
    """Normalize unicode to pure ASCII for safe HTTP latin-1 header encoding."""
    nfkd_form = unicodedata.normalize('NFKD', name)
    only_ascii = nfkd_form.encode('ASCII', 'ignore').decode('utf-8')
    clean = re.sub(r'[\\/*?:"<>|#\']', '', only_ascii)
    clean = re.sub(r'\s+', '_', clean).strip('_')
    return clean[:40] if clean else "TikTok_Media"


@app.get("/", response_class=HTMLResponse)
async def read_index(request: Request):
    """Render main web application interface."""
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "ffmpeg_available": TranscodeService.is_ffmpeg_available()
        }
    )


@app.post("/api/analyze")
async def analyze_tiktok_url(payload: AnalyzeRequest):
    """
    Analyze TikTok URL and extract metadata & direct links.
    """
    if not payload.url or not payload.url.strip():
        raise HTTPException(status_code=400, detail="Vui lòng nhập đường dẫn TikTok hợp lệ.")

    try:
        metadata = await TikTokService.analyze_video(payload.url)
        return JSONResponse(content={"success": True, "data": metadata})
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        logger.error(f"Error in /api/analyze: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Đã xảy ra lỗi trong quá trình xử lý: {str(e)}"
        )


@app.get("/api/download")
async def download_media(
    url: str = Query(..., description="Source direct media URL"),
    type: str = Query(..., description="Media type: video or audio"),
    quality: str = Query("720p", description="Quality: 1080p, 720p, 480p, 320k, 192k, 128k, original"),
    title: str = Query("TikTok_Video", description="Video title for output filename")
):
    """
    Stream media download directly with optional FFmpeg resolution scaling or audio transcoding.
    """
    if not url:
        raise HTTPException(status_code=400, detail="Thiếu URL truyền vào.")

    media_type = type.lower()
    if media_type not in ["video", "audio"]:
        raise HTTPException(status_code=400, detail="Loại media phải là 'video' hoặc 'audio'.")

    # Extension
    ext = "mp4" if media_type == "video" else "mp3"

    # Generate ASCII safe filename for HTTP header
    ascii_title = sanitize_filename_ascii(title)
    ascii_filename = f"{ascii_title}_{quality}.{ext}"

    # Generate UTF-8 encoded filename for modern browsers
    raw_clean_title = re.sub(r'[\\/*?:"<>|#\']', '', title).replace('\n', ' ').strip()
    utf8_filename = f"{raw_clean_title[:50]}_{quality}.{ext}"
    encoded_filename = urllib.parse.quote(utf8_filename)

    # Content Type
    content_type = "video/mp4" if media_type == "video" else "audio/mpeg"

    headers = {
        "Content-Disposition": f"attachment; filename=\"{ascii_filename}\"; filename*=UTF-8''{encoded_filename}",
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-cache",
    }

    async def safe_stream_wrapper():
        try:
            async for chunk in TranscodeService.transcode_stream(
                input_url=url,
                media_type=media_type,
                quality=quality
            ):
                yield chunk
        except Exception as stream_err:
            logger.error(f"Error during streaming execution: {stream_err}", exc_info=True)

    return StreamingResponse(
        safe_stream_wrapper(),
        media_type=content_type,
        headers=headers
    )


@app.get("/api/health")
async def health_check():
    """Health check status endpoint."""
    return {
        "status": "online",
        "ffmpeg_available": TranscodeService.is_ffmpeg_available()
    }
