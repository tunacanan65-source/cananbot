import os
import sys
import json
import time
import random
import requests
import config
try:
    import canan_writer
except Exception:
    canan_writer = None

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

BASE_DIR = os.path.dirname(__file__)
REPLIED_FILE = os.path.join(BASE_DIR, "replied_comments.json")

# Paylaşım yapıldığı saniye Canan'ın kendi gönderisinin altına bıraktığı ilk yorumlar
# (Tamamen %100 Meta-safe, şık yaşam, kahve/kış sohbeti ve 1-2-3. kare seçimi odaklı; alakasız oje/ayak metni yok!)
FIRST_COMMENTS_VIDEO = [
    "Sizce 1, 2 yoksa 3. kare mi daha güzel olmuş? Seçiminizi aşağıya bekliyorum 👇✨",
    "Bugünkü kombinime ve enerjime 10 üzerinden kaç veriyorsunuz? Dürüst yorumunuzu merak ediyorum 🥰",
    "Yorumların hepsini tek tek okuyup cevaplıyorum, bu akşam kahve mi çay mı içiyorsunuz? ☕💬",
    "Son kareye kadar izleyenler kendini belli etsin! Favoriniz kaçıncı kare oldu? 👇🔥",
    "Bu tarz kış kombinlerini daha fazla paylaşayım mı? Fikrinizi aşağıya yazın bakalım ✨",
    "Şehirde akşam yürüyüşü mü yoksa evde sıcak bir kupa eşliğinde film mi? Sen hangisisin? 💬"
]

FIRST_COMMENTS_PHOTO = [
    "Bu kombinime ve enerjime 10 üzerinden kaç veriyorsunuz? Samimi fikrinizi aşağıya bekliyorum 👇✨",
    "Yorumların hepsini tek tek okuyorum, gününüz nasıl geçiyor bakalım? ☕💬",
    "Sizce bu renk ve tarz bana yakışmış mı? Dürüst olun ama 🙈✨",
    "Bir sonraki paylaşım hangi konseptte olsun? Kafe, sokak stili yoksa evde akşam modu mu? 👇"
]

FACEBOOK_STARS_COMMENT_SUFFIXES = [
    "Yeni içeriklerime destek olmak istersen ⭐ Yıldız bırakabilirsin, destek veren herkesin yorumuna tek tek dönüyorum ✨",
    "İçeriklerimi beğeniyorsan ⭐ Yıldız göndererek destek olabilirsin, şimdiden çok teşekkür ederim 🤍",
    "Yeni çekimlere ve kahve serilerime destek olmak istersen ⭐ Yıldız ile yanımda olabilirsin, yorumda buluşalım ✨"
]

# Takipçi yorumunun içeriğine göre Canan'ın vereceği akıllı & samimi cevaplar
REPLIES_STARS_SUPPORT = [
    "Yıldız desteğin için çok ama çok teşekkür ederim, yüzümü kocaman güldürdün! İyi ki varsın ⭐🥰",
    "Ne kadar incesin, desteğin beni çok mutlu etti! Yeni içeriklerde görüşmek üzere ✨💛",
    "Harikasın, bu güzel destek için yürekten teşekkürler! Her zaman yorumlarda bekliyorum ⭐🤍"
]

REPLIES_COFFEE_PLACE = [
    "Kahve ve sıcak sohbet gibisi yok gerçekten, afiyetler olsun şimdiden! ☕✨",
    "O mekanın atmosferine ben de bayılıyorum, bir dahaki sefere senin de favorini deneyeceğim! 😊",
    "Kış akşamında sıcacık bir kupa bütün yorgunluğu alıyor değil mi? Çok teşekkür ederim yorumun için 🤍"
]

REPLIES_STYLE_COMPLIMENT = [
    "Çok teşekkür ederim, bu kombini hazırlarken ben de çok severek seçmiştim! ✨🥰",
    "Gözlükler ve kışlık tonlar benim de vazgeçilmezim oldu, beğenmene çok sevindim! 🤍",
    "Güzel zevkin ve nazik yorumun için çok teşekkürler, bir sonraki kombin önerini de beklerim! 😊"
]

REPLIES_SCENE_CHOICE = [
    "Harika seçim, gözün kesinlikle güzelden anlıyor! ✨🥰",
    "Benim de gizli favorim tam olarak o kareydi, zevklerimiz çok benziyor! 😊",
    "Sonuna kadar dikkatle izlemişsin, çok teşekkür ederim güzel seçimin için! 🤍",
    "O kareyi paylaşırken ben de çok beğenmiştim, yorumun beni çok mutlu etti! ✨"
]

REPLIES_GENERAL = [
    "Çok naziksin, güzel enerjin bana kadar geldi teşekkür ederim! 🥰✨",
    "Yorumun yüzümü güldürdü, iyi ki buradasın! 🤍",
    "Çok teşekkür ederim, peki senin favori karen hangisi oldu? 👀✨",
    "Güzel sözlerin için çok teşekkürler, sana da harika bir gün dilerim! ❤️🥰",
    "Senin güzel bakan gözlerin öyle görmüş, çok mutlu ettin beni! 😊",
    "Harikasın, yorumlarda seni görmek çok güzel! ✨🥰"
]

BAD_WORDS = (
    "aptal", "salak", "gerizekalı", "orospu", "fahişe", "piç", "amk", "aq",
    "sik", "yarrak", "göt", "kaşar", "escort", "eskort", "fake", "yapay", "bot"
)


def _load_replied() -> set:
    if os.path.exists(REPLIED_FILE):
        try:
            with open(REPLIED_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()


def _save_replied(replied_set: set):
    try:
        items = list(replied_set)[-1500:]
        with open(REPLIED_FILE, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False)
    except Exception:
        pass


def _pick_smart_reply(comment_text: str, author_name: str = "") -> str:
    if canan_writer is not None:
        ai_rep = canan_writer.generate_comment_reply(comment_text, author_name=author_name)
        if ai_rep:
            return ai_rep
    low = comment_text.lower()
    if any(k in low for k in ("yıldız", "yildiz", "star", "destek", "⭐", "🌟", "gönderdim", "attım")):
        return random.choice(REPLIES_STARS_SUPPORT)
    if any(k in low for k in ("kahve", "çay", "cay", "salep", "latte", "kafe", "mekan", "galata", "bebek", "nişantaşı", "istanbul", "kar", "yağmur", "pastane")):
        return random.choice(REPLIES_COFFEE_PLACE)
    if any(k in low for k in ("kombin", "kaban", "blazer", "kazak", "elbise", "gözlük", "renk", "şık", "tarz", "saç")):
        return random.choice(REPLIES_STYLE_COMPLIMENT)
    if any(k in low for k in ("1", "2", "3", "kare", "birinci", "ikinci", "üçüncü", "son", "hepsi")):
        return random.choice(REPLIES_SCENE_CHOICE)
    return random.choice(REPLIES_GENERAL)


def _is_own_or_unsafe_comment(text: str, author_name: str = "", author_id: str = "") -> bool:
    if not text or len(text.strip()) < 2:
        return True
    low = text.lower().strip()
    page_id = getattr(config, "FACEBOOK_PAGE_ID", "1355526950985735")
    if author_id and str(author_id) == str(page_id):
        return True
    if author_name and "canan" in author_name.lower():
        return True
    for fc in FIRST_COMMENTS_VIDEO + FIRST_COMMENTS_PHOTO:
        if fc[:22].lower() in low:
            return True
    for bw in BAD_WORDS:
        if bw in low:
            return True
    return False


def post_first_comment_instagram(media_id: str, is_video: bool = True, custom_message: str = None) -> bool:
    """Paylaşılan Instagram gönderisinin altına anında Canan'ın ilk etkileşim yorumunu bırakır."""
    token = getattr(config, "FACEBOOK_ACCESS_TOKEN", "")
    if not media_id or not token:
        return False
    msg = (custom_message or "").strip() or random.choice(FIRST_COMMENTS_VIDEO if is_video else FIRST_COMMENTS_PHOTO)
    try:
        r = requests.post(
            f"https://graph.facebook.com/v21.0/{media_id}/comments",
            data={"message": msg, "access_token": token},
            timeout=15
        ).json()
        if "id" in r:
            print(f"📌 [Instagram İlk Yorum] Başarıyla sabitlendi: {msg}")
            return True
        print(f"⚠️ [Instagram İlk Yorum Uyarısı]: {r}")
    except Exception as e:
        print(f"⚠️ [Instagram İlk Yorum İstisnası]: {e}")
    return False


def post_first_comment_facebook(post_id: str, is_video: bool = True, fallback_id: str = None, custom_message: str = None) -> bool:
    """
    Paylaşılan Facebook Reels/Fotoğraf gönderisinin altına anında Canan'ın ilk yorumunu bırakır.
    - FACEBOOK_STARS_ENABLED True iken nazik bir ⭐ Yıldız destek satırı ekler.
    - Birincil ID (post_id) ve hata alırsa fallback_id (video_id) dener; gerekirse 6 sn sonra retry yapar.
    """
    token = getattr(config, "FACEBOOK_ACCESS_TOKEN", "")
    if not token or (not post_id and not fallback_id):
        return False

    msg = (custom_message or "").strip() or random.choice(FIRST_COMMENTS_VIDEO if is_video else FIRST_COMMENTS_PHOTO)
    if getattr(config, "FACEBOOK_STARS_ENABLED", False):
        msg = f"{msg}\n\n{random.choice(FACEBOOK_STARS_COMMENT_SUFFIXES)}"

    target_ids = []
    if post_id:
        target_ids.append(str(post_id))
    if fallback_id and str(fallback_id) not in target_ids:
        target_ids.append(str(fallback_id))

    for attempt in range(2):
        for tid in target_ids:
            try:
                r = requests.post(
                    f"https://graph.facebook.com/v21.0/{tid}/comments",
                    data={"message": msg, "access_token": token},
                    timeout=15
                ).json()
                if "id" in r:
                    print(f"📌 [Facebook İlk Yorum] Başarıyla bırakıldı (ID: {tid}): {msg[:70]}...")
                    return True
                print(f"⚠️ [Facebook İlk Yorum Uyarısı - {tid} / deneme {attempt+1}]: {r}")
            except Exception as e:
                print(f"⚠️ [Facebook İlk Yorum İstisnası - {tid}]: {e}")
        if attempt == 0:
            time.sleep(6)
    return False


def check_and_reply_comments():
    """
    Instagram ve Facebook'taki son gönderilerin altına gelen takipçi yorumlarını tarar
    ve henüz yanıtlanmamış olanlara Canan Tuna ağzından samimi/flörtöz cevap verir.
    """
    token = getattr(config, "FACEBOOK_ACCESS_TOKEN", "")
    ig_id = getattr(config, "INSTAGRAM_ACCOUNT_ID", "17841458805624158")
    page_id = getattr(config, "FACEBOOK_PAGE_ID", "1355526950985735")
    if not token:
        return

    replied_ids = _load_replied()
    new_replies_count = 0

    # 1. INSTAGRAM YORUMLARI
    if ig_id:
        try:
            ig_url = (
                f"https://graph.facebook.com/v21.0/{ig_id}/media"
                f"?fields=id,comments.limit(15){{id,text,username,replies{{id}}}}"
                f"&limit=6&access_token={token}"
            )
            resp = requests.get(ig_url, timeout=15).json()
            if "error" in resp:
                print(f"⚠️ [IG Yorum Listeleme API Hatası]: {resp['error']}")
            for media in resp.get("data", []):
                comments = media.get("comments", {}).get("data", [])
                for c in comments:
                    cid = c.get("id")
                    ctext = c.get("text", "")
                    cuser = c.get("username", "")
                    existing_replies = c.get("replies", {}).get("data", [])

                    if not cid or cid in replied_ids or existing_replies:
                        continue
                    if _is_own_or_unsafe_comment(ctext, author_name=cuser):
                        replied_ids.add(cid)
                        continue

                    reply_msg = _pick_smart_reply(ctext, author_name=cuser)
                    if cuser:
                        reply_msg = f"@{cuser} {reply_msg}"

                    r_rep = requests.post(
                        f"https://graph.facebook.com/v21.0/{cid}/replies",
                        data={"message": reply_msg, "access_token": token},
                        timeout=15
                    ).json()
                    if "id" in r_rep:
                        replied_ids.add(cid)
                        new_replies_count += 1
                        print(f"💬 [IG Yorum Yanıtlandı] @{cuser}: '{ctext[:30]}' -> '{reply_msg}'")
                    else:
                        print(f"⚠️ [IG Yorum Yanıt API Hatası] @{cuser} ({cid}): {r_rep.get('error', r_rep)}")
        except Exception as e:
            print(f"⚠️ [IG Yorum Tarama Uyarısı]: {e}")

    # 2. FACEBOOK YORUMLARI (published_posts + video_reels birlikte taranır!)
    if page_id:
        def _handle_fb_comments_list(comments_list: list):
            nonlocal new_replies_count
            for c in comments_list:
                cid = c.get("id")
                ctext = c.get("message", "")
                from_obj = c.get("from") or {}
                cuser = from_obj.get("name", "")
                cuid = from_obj.get("id", "")
                existing_replies = c.get("comments", {}).get("data", [])

                if not cid or cid in replied_ids or existing_replies:
                    continue
                if _is_own_or_unsafe_comment(ctext, author_name=cuser, author_id=cuid):
                    replied_ids.add(cid)
                    continue

                # Önce yorumu beğen
                try:
                    requests.post(
                        f"https://graph.facebook.com/v21.0/{cid}/likes",
                        data={"access_token": token},
                        timeout=10
                    )
                except Exception:
                    pass

                reply_msg = _pick_smart_reply(ctext, author_name=cuser)
                r_rep = requests.post(
                    f"https://graph.facebook.com/v21.0/{cid}/comments",
                    data={"message": reply_msg, "access_token": token},
                    timeout=15
                ).json()
                if "id" in r_rep:
                    replied_ids.add(cid)
                    new_replies_count += 1
                    print(f"💬 [FB Yorum Yanıtlandı] {cuser}: '{ctext[:30]}' -> '{reply_msg}'")
                else:
                    print(f"⚠️ [FB Yorum Yanıt API Hatası] {cuser} ({cid}): {r_rep.get('error', r_rep)}")

        try:
            fb_url = (
                f"https://graph.facebook.com/v21.0/{page_id}/published_posts"
                f"?fields=id,comments.limit(15){{id,message,from,comments{{id}}}}"
                f"&limit=8&access_token={token}"
            )
            resp_fb = requests.get(fb_url, timeout=15).json()
            if "error" in resp_fb:
                print(f"⚠️ [FB Gönderi Yorum API Hatası]: {resp_fb['error']}")
            for post in resp_fb.get("data", []):
                _handle_fb_comments_list(post.get("comments", {}).get("data", []))
        except Exception as e:
            print(f"⚠️ [FB Gönderi Yorum Tarama Uyarısı]: {e}")

        # Facebook Reels yorumları (video_reels endpoint'i üzerinden)
        try:
            reels_url = (
                f"https://graph.facebook.com/v21.0/{page_id}/video_reels"
                f"?fields=id,post_id,comments.limit(15){{id,message,from,comments{{id}}}}"
                f"&limit=10&access_token={token}"
            )
            resp_reels = requests.get(reels_url, timeout=15).json()
            if "error" in resp_reels:
                print(f"⚠️ [FB Reels Yorum API Hatası]: {resp_reels['error']}")
            for reel in resp_reels.get("data", []):
                _handle_fb_comments_list(reel.get("comments", {}).get("data", []))
        except Exception as e:
            print(f"⚠️ [FB Reels Yorum Tarama Uyarısı]: {e}")

    _save_replied(replied_ids)
    if new_replies_count > 0:
        print(f"✅ Toplam {new_replies_count} yeni takipçi yorumuna samimi yanıt verildi!")
