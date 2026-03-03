"""
web/main.py - FastAPI 應用程式入口
"""
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# 讓 web 子模組能找到專案根目錄
sys.path.insert(0, str(Path(__file__).parent.parent))

from web.routers import image as image_router
from web.routers import suggest as suggest_router

app = FastAPI(title="台灣飯店廣告生成器", version="1.0.0")

# 掛載靜態檔案目錄
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# 註冊路由
app.include_router(suggest_router.router)
app.include_router(image_router.router)


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")
