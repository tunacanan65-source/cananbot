"""
Canan Tuna — GitHub Actions 7/24 Bulut Çalıştırıcısı (Facebook + Instagram + Telegram)

Render ücretsiz sunucusunun 15 dakikalık uyku / Cloudflare 429 sorunundan tamamen bağımsız çalışır.
Günlük 5 zamanlı slotta (TSİ) çalışır:
  - 10:30 Sabah Hikâyesi (Story) + Yorum Yanıtlayıcı
  - 13:00 Öğlen Reels Videosu (FB + IG + TG) + Yorum Yanıtlayıcı
  - 16:30 Akşamüstü Vitrin Fotoğrafı (FB + IG + TG) + Yorum Yanıtlayıcı
  - 20:30 Akşam Reels Videosu (FB + IG + TG) + Yorum Yanıtlayıcı
  - 23:00 Gece Hikâyesi (Story) + Yorum Yanıtlayıcı
"""
import os
import sys
import json
import argparse
from datetime import datetime, timezone, timedelta

if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

import canan_autopilot
import canan_community
import canan_scheduler

TR_TZ = timezone(timedelta(hours=3))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STORY_STATE_FILE = os.path.join(BASE_DIR, "meta_story_state.json")


def _load_story_state() -> dict:
    if os.path.isfile(STORY_STATE_FILE):
        try:
            with open(STORY_STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}
    return {}


def _save_story_state(state: dict):
    try:
        with open(STORY_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"⚠️ Story state kaydedilemedi: {e}")


def _find_slot(slot_id: str) -> dict:
    for s in canan_scheduler.SCHEDULE_SLOTS:
        if s["id"] == slot_id:
            return s
    return {}


def _run_story_if_due(slot_mode: str, today_str: str, force: bool = False) -> bool:
    state = _load_story_state()
    key = f"{today_str}_{slot_mode}"
    if not force and state.get(key):
        print(f"✅ [Bulut] Bugünün '{slot_mode}' hikâyesi zaten paylaşılmış, atlanıyor.")
        return False
    print(f"📲 [Bulut] '{slot_mode}' hikâyesi paylaşılıyor...")
    ok = bool(canan_autopilot.run_daily_story_post(slot_mode=slot_mode))
    if ok:
        state[key] = datetime.now(TR_TZ).isoformat()
        _save_story_state(state)
    return ok


def _run_main_slot_if_due(slot_id: str, force_type: str, force: bool = False) -> bool:
    if not force:
        slot = _find_slot(slot_id)
        if slot:
            today_posts = canan_scheduler.get_today_instagram_posts_tr()
            if canan_scheduler.has_slot_posted_today(slot, today_posts):
                print(f"✅ [Bulut] '{slot['label']}' bugün Instagram'da zaten paylaşılmış, mükerrer önlendi.")
                return False
    print(f"🚀 [Bulut] Ana paylaşım başlatılıyor (slot={slot_id}, type={force_type})...")
    return bool(canan_autopilot.run_single_autopilot_post(force_type=force_type))


def resolve_auto_action(now_tr: datetime) -> str:
    """TSİ saatine göre otomatik çalıştırılacak aksiyonu döndürür."""
    mins = now_tr.hour * 60 + now_tr.minute
    if 10 * 60 <= mins <= 12 * 60 + 30:
        return "morning_story"
    if 12 * 60 + 45 <= mins <= 16 * 60:
        return "noon_reels"
    if 16 * 60 + 15 <= mins <= 19 * 60 + 30:
        return "daily_afternoon_photo"
    if 20 * 60 + 15 <= mins <= 22 * 60 + 40:
        return "evening_reels"
    if 22 * 60 + 45 <= mins <= 23 * 60 + 59:
        return "night_story"
    return "comments_only"


def main():
    parser = argparse.ArgumentParser(description="Canan Tuna GitHub Actions Bulut Çalıştırıcısı")
    parser.add_argument(
        "--mode",
        default="auto",
        choices=["auto", "reels", "photo", "morning_story", "night_story", "comments_only"],
        help="Çalıştırma modu (varsayılan: auto)",
    )
    args = parser.parse_args()

    now_tr = datetime.now(TR_TZ)
    today_str = now_tr.strftime("%Y-%m-%d")
    print("=" * 60)
    print(f"☁️ Canan Tuna Bulut Çalıştırıcısı | TSİ {now_tr.strftime('%Y-%m-%d %H:%M')} | mod={args.mode}")
    print("=" * 60)

    if args.mode == "auto":
        action = resolve_auto_action(now_tr)
        print(f"🧭 Otomatik seçilen görev: {action}")
        if action == "morning_story":
            _run_story_if_due("morning", today_str, force=False)
        elif action == "night_story":
            _run_story_if_due("night", today_str, force=False)
        elif action == "noon_reels":
            _run_main_slot_if_due("noon_reels", "video", force=False)
        elif action == "daily_afternoon_photo":
            _run_main_slot_if_due("daily_afternoon_photo", "photo", force=False)
        elif action == "evening_reels":
            _run_main_slot_if_due("evening_reels", "video", force=False)
        else:
            print("ℹ️ Zaman penceresi dışında; yalnızca yorum taraması yapılacak.")
    elif args.mode == "reels":
        _run_main_slot_if_due("manual_reels", "video", force=True)
    elif args.mode == "photo":
        _run_main_slot_if_due("manual_photo", "photo", force=True)
    elif args.mode == "morning_story":
        _run_story_if_due("morning", today_str, force=True)
    elif args.mode == "night_story":
        _run_story_if_due("night", today_str, force=True)
    elif args.mode == "comments_only":
        print("💬 Yalnızca yorum taraması modu.")

    print("💬 Facebook ve Instagram yorumları taranıyor...")
    try:
        canan_community.check_and_reply_comments()
    except Exception as e:
        print(f"⚠️ Yorum tarama uyarısı: {e}")

    print("✅ Bulut görevi tamamlandı.")


if __name__ == "__main__":
    main()
