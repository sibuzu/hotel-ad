"""
web/routers/image.py - 圖片生成 API (透過 OpenRouter)
兩種模型各有不同的 API 呼叫方式：
  - google/gemini-3.1-flash-image-preview: chat completions + extra_body modalities，回傳 base64
  - openai/gpt-5-image-mini: chat completions，prompt 直接生成圖片
"""
import os
import sys
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from openai import OpenAI
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
load_dotenv()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
)

router = APIRouter(prefix="/api", tags=["image"])

# 支援的圖片生成模型
IMAGE_MODELS = {
    "gpt-image": "openai/gpt-5-image-mini",
    "gemini-image": "google/gemini-3.1-flash-image-preview",
}

IMAGE_MODEL_LABELS = {
    "gpt-image": "GPT-5 Image Mini (OpenAI)",
    "gemini-image": "Gemini 3.1 Flash Image (Google)",
}


@router.get("/image-models")
def list_image_models():
    return {"models": [{"id": k, "label": IMAGE_MODEL_LABELS[k]} for k in IMAGE_MODELS]}


class ImageRequest(BaseModel):
    prompt: str
    model: str = "gemini-image"


@router.post("/generate-image")
def generate_image(req: ImageRequest):
    """依廣告文案生成圖片"""
    model_id = IMAGE_MODELS.get(req.model)
    if not model_id:
        raise HTTPException(status_code=400, detail=f"不支援的模型: {req.model}，可用: {list(IMAGE_MODELS.keys())}")

    # 把廣告文案轉化成圖片生成的描述
    short_ad = req.prompt.strip()
    image_prompt = (
        f"請生成訊息圖。\n"
        f"output resolution 1024x576, 1k resolution, aspect ratio 16:9\n\n"
        f"{short_ad}"
    )

    try:
        if req.model == "gemini-image":
            # Gemini: 使用 chat completions + modalities 參數
            # 回傳結果在 response.images (base64 data URL)
            response = client.chat.completions.create(
                model=model_id,
                messages=[{"role": "user", "content": image_prompt}],
                extra_headers={
                    "HTTP-Referer": "http://localhost:8000",
                    "X-OpenRouter-Title": "Hotel Ad Generator",
                },
                extra_body={"modalities": ["image", "text"]},
            )
            msg = response.choices[0].message
            # response.images 是自訂欄位，需轉 dict 存取
            images = getattr(msg, "images", None)
            if not images:
                # fallback: 嘗試從 model_extra 取
                images = (msg.model_extra or {}).get("images")
            if not images:
                raise HTTPException(status_code=503, detail="Gemini 未回傳圖片，請稍後再試")
            image_url = images[0]["image_url"]["url"]  # base64 data URL

        else:
            # GPT-5-image-mini: 使用 chat completions 以文字 prompt 生成圖片
            response = client.chat.completions.create(
                model=model_id,
                messages=[{"role": "user", "content": image_prompt}],
                extra_headers={
                    "HTTP-Referer": "http://localhost:8000",
                    "X-OpenRouter-Title": "Hotel Ad Generator",
                },
            )
            msg = response.choices[0].message
            # GPT-5-image-mini 的圖片同樣在 images 欄位
            images = getattr(msg, "images", None)
            if not images:
                images = (msg.model_extra or {}).get("images")
            if not images:
                raise HTTPException(status_code=503, detail="GPT-5-image-mini 未回傳圖片，請稍後再試")
            image_url = images[0]["image_url"]["url"]

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"圖片生成失敗: {e}")

    return {"image_url": image_url}
