import os
import sys
import threading
import time
from contextlib import asynccontextmanager
import requests
import uvicorn
from fastapi import FastAPI, BackgroundTasks
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import config
import canan_scheduler
import canan_listener
import canan_autopilot
import canan_community

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

BASE_DIR = os.path.dirname(__file__)
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
IMAGES_DIR = os.path.join(BASE_DIR, "assets", "images")
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(IMAGES_DIR, exist_ok=True)


def start_scheduler_thread():
    print("⏰ [Canan Cloud] 7/24 Zamanlayıcı başlatılıyor...")
    canan_scheduler.run_scheduler()


def start_listener_thread():
    print("🎧 [Canan Cloud] Telegram Dinleyici & /paylas Komut Takipçisi başlatılıyor...")
    canan_listener.run_canan_listener()


@asynccontextmanager
async def lifespan(app: FastAPI):
    t_sched = threading.Thread(target=start_scheduler_thread, daemon=True)
    t_sched.start()

    t_list = threading.Thread(target=start_listener_thread, daemon=True)
    t_list.start()

    print("🚀 [Canan Cloud] Canan Tuna 7/24 Bulut Servisi Tamamen Aktif Edildi!")
    yield


app = FastAPI(title="Canan Tuna AI Influencer Cloud Engine", lifespan=lifespan)

app.mount("/media", StaticFiles(directory=OUTPUT_DIR), name="media")
app.mount("/images", StaticFiles(directory=IMAGES_DIR), name="images")


@app.get("/")
@app.get("/health")
def health():
    return JSONResponse({
        "status": "online",
        "bot": "Canan Tuna AI Influencer",
        "platforms": ["Instagram", "Facebook", "Telegram"],
        "schedule": "13:00 (3-Sahneli 13.5sn Reels) & 16:30 (Fotoğraf) & 20:30 (3-Sahneli 13.5sn Reels) + 10:30/23:00 Story + 7/24 Yorum Yanıtlayıcı",
        "command": "Telegram'dan /paylas ile anında tetiklenebilir"
    })


@app.get("/api/token-status")
def token_status():
    """Facebook & Instagram Meta Token canlı sağlık durumunu raporlar."""
    token = getattr(config, "FACEBOOK_ACCESS_TOKEN", "")
    page_id = getattr(config, "FACEBOOK_PAGE_ID", "")
    ig_id = getattr(config, "INSTAGRAM_ACCOUNT_ID", "")

    status = {"facebook": False, "instagram": False, "page_name": None, "ig_username": None, "error": None}
    if not token:
        status["error"] = "Token tanımlı değil"
        return JSONResponse(status)

    try:
        r_page = requests.get(f"https://graph.facebook.com/v21.0/{page_id}?fields=id,name&access_token={token}", timeout=8).json()
        if "error" not in r_page:
            status["facebook"] = True
            status["page_name"] = r_page.get("name")
        else:
            status["error"] = r_page["error"].get("message")

        r_ig = requests.get(f"https://graph.facebook.com/v21.0/{ig_id}?fields=id,username&access_token={token}", timeout=8).json()
        if "error" not in r_ig:
            status["instagram"] = True
            status["ig_username"] = r_ig.get("username")
    except Exception as e:
        status["error"] = str(e)

    return JSONResponse(status)


@app.get("/api/trigger-post")
def trigger_post(background_tasks: BackgroundTasks):
    """Bulut üzerinden tek tıkla paylaşımı arka planda tetikleme API'si"""
    if canan_autopilot.is_busy():
        return JSONResponse({"ok": False, "busy": True, "message": "Başka bir paylaşım zaten işleniyor."})
    background_tasks.add_task(canan_autopilot.run_single_autopilot_post)
    return JSONResponse({"ok": True, "started": True, "type": "auto"})


@app.get("/api/trigger-reels")
def trigger_reels(background_tasks: BackgroundTasks):
    """Bulut üzerinden tek tıkla Reels paylaşımını arka planda tetikleme API'si (502 zaman aşımını önler)"""
    if canan_autopilot.is_busy():
        return JSONResponse({"ok": False, "busy": True, "type": "reels", "message": "Başka bir paylaşım zaten işleniyor."})
    background_tasks.add_task(canan_autopilot.run_single_autopilot_post, "video")
    return JSONResponse({"ok": True, "started": True, "type": "reels"})


@app.get("/api/trigger-photo")
def trigger_photo(background_tasks: BackgroundTasks):
    """Bulut üzerinden tek tıkla Fotoğraf paylaşımını arka planda tetikleme API'si"""
    if canan_autopilot.is_busy():
        return JSONResponse({"ok": False, "busy": True, "type": "photo", "message": "Başka bir paylaşım zaten işleniyor."})
    background_tasks.add_task(canan_autopilot.run_single_autopilot_post, "photo")
    return JSONResponse({"ok": True, "started": True, "type": "photo"})


@app.get("/api/trigger-story")
def trigger_story():
    """Bulut üzerinden tek tıkla Story (Hikaye) paylaşımı tetikleme API'si"""
    ok = canan_autopilot.run_daily_story_post(slot_mode="morning")
    return JSONResponse({"ok": ok, "type": "story"})


@app.get("/api/trigger-comments")
def trigger_comments():
    """Bulut üzerinden tek tıkla Yorum Yanıtlayıcıyı tetikleme API'si"""
    canan_community.check_and_reply_comments()
    return JSONResponse({"ok": True, "type": "comments_checked"})


@app.get("/privacy")
def privacy_policy():
    from fastapi.responses import HTMLResponse
    return HTMLResponse("""
    <!DOCTYPE html>
    <html>
    <head><title>Canan Tuna Privacy Policy</title><meta charset='utf-8'></head>
    <body style='font-family:sans-serif; max-width:800px; margin:40px auto; line-height:1.6; padding:0 20px;'>
        <h2>Canan Tuna Gizlilik Politikası (Privacy Policy)</h2>
        <p>Canan Tuna AI Influencer uygulaması kullanıcı verilerinin gizliliğine saygı duyar.</p>
        <p>Bu uygulama yalnızca Instagram ve Facebook Graph API üzerinden içerik paylaşımı amacıyla kullanılmaktadır. Herhangi bir kişisel veri toplanmaz veya üçüncü taraflarla paylaşılmaz.</p>
        <p>İletişim: tunacanan65@gmail.com</p>
    </body>
    </html>
    """)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
