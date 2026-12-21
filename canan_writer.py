"""
Canan Tuna — Hibrit "İnsan Gibi Yazan" Metin & Yorum Motoru

- GEMINI_API_KEY tanımlıysa (ücretsiz Google AI Studio anahtarı), her paylaşımda o anın
  TSİ saatine, haftanın gününe ve görselin mekan/kombin detayına göre SIFIRDAN, gerçek bir
  33 yaşında İstanbullu kadın (Canan Tuna) ağzından %100 benzersiz:
    * açıklama (caption)
    * 3 kare için kısa ekran üstü cümle (scene_hooks)
    * gönderiyle birebir uyumlu ilk yorum (first_comment)
  üretir ve gelen takipçi yorumlarına özel doğal cevap yazar.
- API anahtarı yoksa veya kota/ağ hatası olursa sıfır çökme ile anında yerel zengin
  havuzlara (alt_captions + özgün hook + canan_community) düşer.
"""
import os
import sys
import json
import re
from datetime import datetime, timezone, timedelta
import requests
import config

if sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

TR_TZ = timezone(timedelta(hours=3))

TR_DAYS = {
    0: "Pazartesi", 1: "Salı", 2: "Çarşamba", 3: "Perşembe",
    4: "Cuma", 5: "Cumartesi", 6: "Pazar"
}

BAD_COMMENT_WORDS = (
    "aptal", "salak", "gerizekalı", "orospu", "fahişe", "piç", "amk", "aq",
    "sik", "yarrak", "göt", "kaşar", "escort", "eskort", "fake", "yapay", "bot", "dolandırıcı"
)


def _get_api_key() -> str:
    return (getattr(config, "GEMINI_API_KEY", "") or os.environ.get("GEMINI_API_KEY", "")).strip()


def _time_context_tr() -> str:
    now = datetime.now(TR_TZ)
    day_name = TR_DAYS.get(now.weekday(), "Bugün")
    h = now.hour
    if 6 <= h < 12:
        part = "sabah"
    elif 12 <= h < 17:
        part = "öğleden sonra"
    elif 17 <= h < 21:
        part = "akşam"
    else:
        part = "gece"
    return f"{day_name} {part} (saat {now.strftime('%H:%M')}, mevsim: kış/soğuk hava)"


def _extract_json_block(text: str) -> dict:
    if not text:
        return {}
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        m = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if m:
            try:
                obj = json.loads(m.group(0))
                return obj if isinstance(obj, dict) else {}
            except Exception:
                return {}
    return {}


def _generate_with_models(prompt: str, max_tokens: int = 380) -> str:
    api_key = _get_api_key()
    if not api_key:
        return ""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.92,
            "maxOutputTokens": max_tokens,
        },
    }
    for model_name in ("gemini-2.5-flash", "gemini-2.0-flash"):
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            r = requests.post(url, json=payload, timeout=20)
            if r.status_code != 200:
                print(f"⚠️ [Canan Writer] {model_name} HTTP {r.status_code}: {r.text[:160]}")
                continue
            data = r.json()
            cands = data.get("candidates") or []
            if not cands:
                continue
            parts = ((cands[0].get("content") or {}).get("parts")) or []
            txt = "".join(str(p.get("text", "")) for p in parts).strip()
            if txt:
                return txt
        except Exception as e:
            print(f"⚠️ [Canan Writer] {model_name} hatası: {e}")
    return ""


def generate_post_copy(scenario: dict, is_video: bool = True) -> dict:
    """
    Paylaşım anında %100 doğal, insan gibi benzersiz açıklama + ekran üstü yazıları + ilk yorum üretir.
    GEMINI_API_KEY yoksa veya hata olursa {} döner (çağıran yer zengin yerel yedeği kullanır).
    """
    if not _get_api_key():
        return {}

    img_name = os.path.basename(scenario.get("image_path", ""))
    base_hint = (scenario.get("caption") or "").split("\n")[0][:180]
    time_ctx = _time_context_tr()
    media_label = "3 karelik 13.5 saniyelik Reels videosu" if is_video else "tekil vitrin fotoğrafı"

    prompt = (
        "Sen Canan Tuna'sın: 33 yaşında, İstanbul'da yaşayan, zarif, esprili, sıcakkanlı ve doğal bir Türk kadın içerik üreticisisin.\n"
        f"Şu an: {time_ctx}\n"
        f"Paylaşım türü: {media_label}\n"
        f"Görsel dosya ipucu: {img_name}\n"
        f"Sahne özeti: {base_hint}\n\n"
        "KESİN KURALLAR:\n"
        "- Asla bot/yapay zeka/şablon gibi yazma. Gerçek bir kadının içinden geldiği gibi, kısa ve doğal Türkçe yaz.\n"
        "- '4. kareye kadar izle', '1. mi yoksa son karedeki halim mi', 'Gözlerinden hiçbir şey kaçmıyor' gibi bayat klişeler KESİNLİKLE YASAK.\n"
        "- Oje/ayak/müstehcen ima/argo/flörtöz aşırı vaat KESİNLİKLE YOK. %100 klas, samimi, sıcak sohbet tonu.\n"
        "- Hashtag EKLEME (hashtagleri sistem ayrıca ekliyor).\n"
        "- 'caption': 2-3 kısa doğal cümle + sonunda sohbet başlatan tek bir samimi soru (toplam 140-260 karakter, 1-2 sade emoji yeterli).\n"
        "- 'scene_hooks': Tam 3 adet kısa ekran üstü cümle (her biri en fazla 40 karakter, emojisiz, akıcı ve merak uyandırıcı; son cümle 1/2/3 seçimi veya puan/sohbet sorusu olabilir).\n"
        "- 'first_comment': Paylaşımdan hemen sonra kendi gönderinin altına yazacağın, o sahneyle birebir alakalı 1 doğal sohbet sorusu (en fazla 130 karakter).\n\n"
        "SADECE geçerli JSON döndür, başka hiçbir açıklama yazma:\n"
        '{"caption": "...", "scene_hooks": ["...", "...", "..."], "first_comment": "..."}'
    )

    raw = _generate_with_models(prompt, max_tokens=420)
    data = _extract_json_block(raw)
    if not data:
        return {}

    out = {}
    cap = (data.get("caption") or "").strip()
    if 40 <= len(cap) <= 450 and "4. kareye kadar" not in cap.lower():
        out["caption"] = cap

    hooks = data.get("scene_hooks")
    if isinstance(hooks, list) and len(hooks) >= 3:
        clean_hooks = [str(h).strip()[:44] for h in hooks[:3] if str(h).strip()]
        if len(clean_hooks) == 3:
            out["scene_hooks"] = clean_hooks

    fc = (data.get("first_comment") or "").strip()
    if 15 <= len(fc) <= 200:
        out["first_comment"] = fc

    if out:
        print(f"✍️ [Canan Writer] Gemini ile %100 özgün insan-dili metin üretildi! (alanlar: {list(out.keys())})")
    return out


def generate_comment_reply(comment_text: str, author_name: str = "") -> str:
    """
    Takipçinin yazdığı spesifik yoruma göre 1-2 cümlelik doğal, sıcak, insansı Türkçe cevap üretir.
    Uygunsuz/hakaret yorumlarda veya API yoksa None döner.
    """
    txt = (comment_text or "").strip()
    if not txt or len(txt) < 2:
        return None
    low = txt.lower()
    if any(bw in low for bw in BAD_COMMENT_WORDS):
        return None
    if not _get_api_key():
        return None

    name_hint = f"Takipçi adı: {author_name}" if author_name else "Takipçi adı bilinmiyor"
    prompt = (
        "Sen Canan Tuna'sın: 33 yaşında, İstanbullu, sıcak, nazik ve zarif bir Türk kadın içerik üreticisisin.\n"
        f"{name_hint}\n"
        f"Takipçinin yorumu: \"{txt[:260]}\"\n\n"
        "Kurallar:\n"
        "- Doğrudan takipçinin yazdığı şeye değinen, gerçek bir insan gibi 1-2 kısa cümlelik Türkçe cevap yaz.\n"
        "- Asla robotik kalıp, aşırı flört, özel foto/DM/numara vaadi, oje/ayak referansı kullanma.\n"
        "- Yıldız veya destekten bahsediyorsa içtenlikle teşekkür et.\n"
        "- En fazla 160 karakter, en fazla 1-2 sade emoji. Sadece cevabı yaz."
    )
    reply = _generate_with_models(prompt, max_tokens=120)
    reply = reply.strip().strip('"').strip("'")
    if 8 <= len(reply) <= 220 and not any(bw in reply.lower() for bw in BAD_COMMENT_WORDS):
        return reply
    return None
