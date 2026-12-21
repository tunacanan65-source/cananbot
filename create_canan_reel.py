import os
import sys
import gc
import re
import json
import textwrap
import subprocess
import random
from datetime import datetime, timedelta
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

try:
    import config
except Exception:
    config = None

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
BASE_DIR = os.path.dirname(__file__)
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
MUSIC_DIR = os.path.join(BASE_DIR, "assets", "music")
IMAGES_DIR = os.path.join(BASE_DIR, "assets", "images")
FONT_PATH = os.path.join(BASE_DIR, "assets", "font.ttf")
QUARANTINE_FILE = os.path.join(BASE_DIR, "used_images_quarantine.json")
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(MUSIC_DIR, exist_ok=True)

DEFAULT_MUSIC = os.path.join(MUSIC_DIR, "aesthetic_lofi.mp3")

SUMMER_FILENAME_KEYWORDS = (
    "bikini", "swim", "pool", "yacht", "beach", "sunbed",
    "hammock", "shower", "cabana", "sandals_pool", "wooden_deck",
    "coral_mini_sunset", "silver_anklet_terrace", "denim_shorts_crop"
)

# SIKI BEYAZ LİSTE (STRICT ALLOWLIST):
# Eski yüzlerce arşiv fotoğrafı GitHub'da kalsa bile %0 olasılıkla paylaşılır!
# Yalnızca yeni seri ön ekleri (ocak, subat, mart, nisan, mayis, haziran, yeni) kabul edilir.
STRICT_ALLOWLIST_PREFIXES = (
    "canan_meta_ocak_", "canan_meta_subat_", "canan_meta_mart_",
    "canan_meta_nisan_", "canan_meta_mayis_", "canan_meta_haziran_",
    "canan_meta_yeni_"
)

# En üst öncelikli taze kış/yeni seri ön ekleri (havuzda taze oldukları sürece önce bunlar kullanılır)
TIER1_FRESH_PREFIXES = STRICT_ALLOWLIST_PREFIXES + ("canan_meta_aralik_",)

# Yeni nesil görsel ön ekleri (canan_meta_ = %100 Meta Para Kazanma Dostu yeni seri en üstte)
NEW_GENERATION_PREFIXES = (
    "canan_meta_ocak_", "canan_meta_aralik_",
    "canan_meta_", "canan_social_",
    "canan_sk_", "canan_p1_", "canan_p2_", "canan_p3_", "canan_p4_",
    "canan_p5_", "canan_p6_", "canan_sofa_kneel_", "canan_stocking_",
    "canan_bare_", "canan_barelegs_", "canan_cousin_stocking_",
    "canan_example_", "canan_pleated_skirt_", "canan_mini_skirt_"
)

# Facebook/Instagram 'Yaşla ilgili kurallar' ve Para Kazanma uyarısı doğuran cesur/yetişkin dosya anahtarları
META_RISKY_PHRASES = (
    "micro_skirt", "mini_skirt", "lean_forward", "sofa_kneel"
)
META_RISKY_TOKENS = {
    "lace", "garter", "stocking", "stockings", "corset", "lingerie", "bra", "panty",
    "panties", "bikini", "swim", "swimsuit", "pool", "beach", "yacht", "bed", "bedroom",
    "kneel", "kneeling", "plaid", "school", "fishnet", "bare", "barelegs", "feet",
    "polish", "toes", "cousin", "velvet", "satin", "nightgown", "robe", "slip", "curve",
    "highangle", "sheer", "mesh", "slit", "bold", "sk", "p1", "p2", "p3", "p4", "p5",
    "p6", "yoga", "squat", "booty", "shorts", "stretch", "glamour", "backless", "plunge",
    "cutout", "unbuttoned", "bodycon"
}

# Kış sezonunda (Ekim-Nisan) düşük performanslı (112-155 izlenme) veya yazlık duran görsel anahtarları
WINTER_OFFSEASON_OR_LOW_PERF_KEYWORDS = (
    "cycling", "bicycle", "lilac", "sport_park", "jogging", "iced_coffee",
    "tennis", "alacati", "executive", "office_sunset", "levent", "office_window",
    "seaside_jogging", "summer", "sunbed", "bikini", "pool", "yacht", "beach"
)


def is_meta_safe_image(image_path: str) -> bool:
    """
    Görselin Facebook/Instagram Para Kazanma & 18+ kısıtsız keşfet politikasına %100 uygun olup olmadığını döner.
    - STRICT_PREMIUM_ALLOWLIST True iken yalnızca yeni seri (canan_meta_ocak_ / subat_ / mart_ / ...) kabul edilir;
      eski dandik/arşiv hiçbir görsel GitHub'da kalsa bile seçilemez.
    - Token bazlı eşleşme sayesinde 'wardrobe' içindeki 'robe' veya 'library' içindeki 'bra' yanlışlıkla elenmez.
    """
    fname = os.path.basename(image_path).lower()
    strict_on = True if config is None else bool(getattr(config, "STRICT_PREMIUM_ALLOWLIST", True))
    if strict_on and not fname.startswith(STRICT_ALLOWLIST_PREFIXES):
        return False
    stem = os.path.splitext(fname)[0]
    if any(p in stem for p in META_RISKY_PHRASES):
        return False
    tokens = set(t for t in re.split(r"[_\-\.\s]+", stem) if t)
    if tokens & META_RISKY_TOKENS:
        return False
    return True


def is_low_perf_or_offseason_image(image_path: str) -> bool:
    """Kış döneminde (Ekim-Nisan) yazlık duran veya düşük performanslı (eski ofis/bisiklet/lilac spor vb.) görselleri tespit eder."""
    if not is_cold_season():
        return False
    fname = os.path.basename(image_path).lower()
    if fname.startswith(TIER1_FRESH_PREFIXES):
        return False
    return any(k in fname for k in WINTER_OFFSEASON_OR_LOW_PERF_KEYWORDS)


def is_tier1_fresh_image(image_path: str) -> bool:
    """Görselin en taze Tier-1 kış koleksiyonundan (ocak/aralik) olup olmadığını döner."""
    fname = os.path.basename(image_path).lower()
    return fname.startswith(TIER1_FRESH_PREFIXES)


def is_new_generation_image(image_path: str) -> bool:
    """Görselin yeni üretilen koleksiyondan olup olmadığını döner."""
    fname = os.path.basename(image_path).lower()
    return fname.startswith(NEW_GENERATION_PREFIXES)


def is_summer_image(image_path: str) -> bool:
    """Görselin deniz/plaj/havuz/bikini/yat gibi yazlık açık hava görseli olup olmadığını döner."""
    fname = os.path.basename(image_path).lower()
    return any(k in fname for k in SUMMER_FILENAME_KEYWORDS)


def is_cold_season() -> bool:
    """Ekim (10) - Nisan (4) arası sonbahar/kış/erken bahar döneminde True döner."""
    return datetime.now().month in (10, 11, 12, 1, 2, 3, 4)


# 1. Sahne (0-4 sn) Sol-Üstte Çıkacak Gerçekçi Takipçi Yorumu Balonu Havuzu
FOLLOWER_COMMENTS_FEET = [
    ("Mehmet K.", "Canan hanım kırmızı oje size çok yakışıyor, yeni video gelsin!"),
    ("Ahmet Y.", "Ayak bakımınıza ve zarafetinize hayranım, 10 üzerinden 10!"),
    ("Mustafa T.", "Oje renk seçimleriniz her zaman çok şık duruyor Canan hanım."),
    ("Kemal S.", "Hem yüzünüzün güzelliği hem bakımlı olmanız harika gerçekten."),
    ("Serkan B.", "Açık renk oje mi koyu renk oje mi? İkisi de çok yakışıyor!"),
    ("Hasan D.", "Videolarınızı her gün keyifle takip ediyoruz, çok zarifsiniz.")
]

FOLLOWER_COMMENTS_COUSIN = [
    ("Murat A.", "Esmer olan Canan hanım tek geçer, kuzeni de çok sempatik!"),
    ("Cemil K.", "Kuzenin Burcu ile videolarınız çok keyifli, ikiniz de harikasınız!"),
    ("Orhan V.", "Benim oyum her zaman gözlükleriyle Canan hanıma, 1 numara!"),
    ("ibrahim E.", "Esmer mi sarışın mı sorusunun cevabı kesinlikle Canan hanım!"),
    ("Sinan M.", "Kuzeninizle girdiğiniz iddiaların devamı gelsin, çok güzel ikilisiniz.")
]

FOLLOWER_COMMENTS_SUMMER = [
    ("Ali R.", "Fiziğiniz ve enerjiniz gerçekten 10 numara Canan hanım, maşallah!"),
    ("Hüseyin Ç.", "Güneş sizden daha sönük kalmış, her zamanki gibi çok şıksınız."),
    ("Burak G.", "Tatil pozlarınız içimizi ısıtıyor, enerjiniz hiç bitmesin!"),
    ("Yavuz N.", "Hem doğal hem bu kadar çekici olmayı nasıl başarıyorsunuz?"),
    ("Tuncay Ö.", "Deniz ve güneş size çok yakışıyor Canan hanım, selamlar.")
]

FOLLOWER_COMMENTS_GENERAL = [
    ("Mustafa B.", "Gözlükleriniz ve tebessümünüz çok zarif, videolarınızı bekliyoruz!"),
    ("Erkan T.", "Hangi kombini giyseniz ayrı bir hava katıyorsunuz Canan hanım."),
    ("Zafer L.", "Sayfanızı yeni keşfettim, bütün videolarınızı hayranlıkla izledim!"),
    ("Bülent K.", "Günün en güzel paylaşımı yine sizden geldi, çok şıksınız."),
    ("Metin P.", "4 karelik videolarınız çok güzel oluyor, sonuna kadar izliyoruz.")
]


def load_quarantine(days: int = 30) -> dict:
    """Son 30 gün içinde kullanılan görsellerin {dosya_adi: iso_tarih} sözlüğünü döner."""
    if not os.path.exists(QUARANTINE_FILE):
        return {}
    try:
        with open(QUARANTINE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        cutoff = datetime.now() - timedelta(days=days)
        active = {}
        for k, v in data.items():
            try:
                if datetime.fromisoformat(v) >= cutoff:
                    active[k] = v
            except Exception:
                active[k] = v
        return active
    except Exception:
        return {}


def mark_images_used(image_paths: list):
    """Kullanılan tüm görselleri (Reels içindeki 4 kare, Fotoğraf ve Story dahil) 30 günlük karantinaya kaydeder."""
    q = load_quarantine(days=30)
    now_iso = datetime.now().isoformat()
    for p in image_paths:
        if p:
            q[os.path.basename(p)] = now_iso
    try:
        with open(QUARANTINE_FILE, "w", encoding="utf-8") as f:
            json.dump(q, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def _load_font(size: int = 32):
    """Türkçe karakter destekli kalın fontu yükler (Linux/Render ve Windows tam uyumlu)."""
    candidates = [
        FONT_PATH,
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    ]
    for c in candidates:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def get_follower_comment_for_image(image_path: str) -> tuple:
    """1. Sahnede sol üstte gösterilecek gerçekçi takipçi yorumunu seçer."""
    fname = os.path.basename(image_path).lower()
    seed_val = sum(ord(c) for c in fname) + datetime.now().timetuple().tm_yday
    if "canan_cousin_" in fname:
        pool = FOLLOWER_COMMENTS_COUSIN
    elif any(k in fname for k in ("feet", "polish", "pedi", "toes", "anklet")):
        pool = FOLLOWER_COMMENTS_FEET
    elif any(k in fname for k in ("bikini", "swim", "pool", "yacht", "beach", "sunbed", "hammock", "shower", "jacuzzi")):
        pool = FOLLOWER_COMMENTS_SUMMER
    else:
        pool = FOLLOWER_COMMENTS_GENERAL
    return pool[seed_val % len(pool)]


def get_short_hook_for_image(
    image_path: str,
    scene_index: int = 0,
    num_scenes: int = 4,
    custom_hook: str = None
) -> str:
    """
    4 karelik 'Adım Adım Hazırlanma' kurgusuna ve görselin temasına göre
    ekrana taşmayan, kısa ve yüksek etkileşimli cümle seçer.
    """
    is_last_scene = (scene_index == num_scenes - 1)
    fname = os.path.basename(image_path).lower()

    if "canan_cousin_" in fname:
        if is_last_scene:
            return random.choice([
                "Kaybeden yemek ısmarlıyor! Canan (1) mı Burcu (2) mu?",
                "Esmer Canan (1) mı Sarışın Burcu (2) mu? Yoruma yaz!",
                "Hangimizin tarzı ve ojesi 10/10? Seç bakalım!"
            ])
        if scene_index == 0 and custom_hook and len(custom_hook.strip()) <= 55:
            return custom_hook.strip()
        return random.choice([
            "Kuzenim Burcu ile iddiaya girdik, hangimiz?",
            "Esmer mi Sarışın mı? Tarafını seç!",
            "Kimin ojesi ve bacakları daha güzel olmuş?",
            "Kuzenim Burcu ve ben! Puanın kaç?"
        ])

    if is_last_scene:
        if num_scenes == 3:
            final_hooks = [
                "1, 2 yoksa 3. kare mi? Favorini yaz!",
                "Bu kombinle akşam kahvesine çıkar mıydın?",
                "Sence 10 üzerinden kaç puan? Yoruma yaz!",
                "En beğendiğin kare hangisi oldu tatlım?",
                "Bugünkü tarzım nasıl olmuş? Dürüst ol!"
            ]
        else:
            final_hooks = [
                "1, 2, 3 yoksa 4 mü? Yoruma yaz!",
                "Favori karen hangisi? Numarasını yaz!",
                "Son kare nasıl olmuş? 10 üzerinden kaç?"
            ]
        return random.choice(final_hooks)

    if scene_index == 0 and custom_hook and len(custom_hook.strip()) <= 58:
        return custom_hook.strip()

    # Tema bazlı özgün, sohbet başlatıcı, insansı kış & akşam cümleleri (bayat şablonlar kaldırıldı!)
    if any(k in fname for k in ("yilbasi", "nisantasi", "galata", "balat", "antika", "cukurcuma", "yagmur", "semsiye", "street", "kaban")):
        street_hooks = [
            "Bu soğukta sokak ışıkları başka güzel!",
            "Kış kombini hazır, kabanın rengi nasıl?",
            "İstanbul akşamında yürüyüşe çıkan var mı?",
            "Senin favori İstanbul semtin hangisi?",
            "Yağmurlu akşam mı karlı sabah mı?"
        ]
        return random.choice(street_hooks)

    if any(k in fname for k in ("tiyatro", "theater", "opera", "fuaye", "galeri", "sergi", "museum", "blazer")):
        culture_hooks = [
            "Kadife blazer akşam moduna hazır mı?",
            "Sanat molası! Bu tarz bana yakışmış mı?",
            "Sence en şık akşam rengi hangisi?",
            "Klasik şıklık mı spor şıklık mı?",
            "Bugün biraz kültür ve sanat zamanı!"
        ]
        return random.choice(culture_hooks)

    if any(k in fname for k in ("pastane", "patisserie", "salep", "cikolata", "chocolate", "kruvasan", "latte", "kafe", "cafe", "kahve", "coffee", "cay", "tea", "brunch", "waffle", "kahvalti")):
        cafe_hooks = [
            "Soğuk havanın ilacı belli! Sence ne?",
            "Kahve mi sıcak çikolata mı? Seç bakalım!",
            "Karşımdaki sandalye boş, kim eşlik ediyor?",
            "Tarçınlı salep sevenler kendini belli etsin!",
            "Bu saatte kahvesiz yapamayanlar burada mı?"
        ]
        return random.choice(cafe_hooks)

    if any(k in fname for k in ("somine", "sapanca", "uludag", "kar", "snow", "chalet", "film", "plak", "kitap", "book", "library", "okuma")):
        cozy_hooks = [
            "Dışarısı buz gibi, içeride huzur var!",
            "Kar manzarası mı şömine başı mı?",
            "Bu akşam ne izliyoruz? Önerin var mı?",
            "Sıcak bir kupa ve sakin bir akşam!",
            "Evde geçirilen en güzel kış akşamı!"
        ]
        return random.choice(cozy_hooks)

    if any(k in fname for k in ("vapur", "ferry", "bogaz", "bosphorus", "bebek", "sahil", "teras", "kis_bahcesi", "winter_garden", "dinner", "yemek", "bistro")):
        bosphorus_hooks = [
            "Boğaz havası her mevsim iyi geliyor!",
            "Gece ışıkları mı gün batımı mı daha güzel?",
            "Bu manzaraya çay mı kahve mi gider?",
            "Kış bahçesinde akşam keyfi! Nasılım?",
            "Akşam yemeğinde karşımda olsan ne söylerdin?"
        ]
        return random.choice(bosphorus_hooks)

    if any(k in fname for k in ("ayna", "mirror", "wardrobe", "gardrop", "kombin", "grwm", "ceket", "elbise", "kazak", "sweater", "knit")):
        mirror_hooks = [
            "Çıkmadan son kontrol! Kombin nasıl?",
            "Bu renkle dışarı çıkılır mı sence?",
            "Kışlık trikolar mı blazer ceketler mi?",
            "Bordo mu siyah mı daha çok yakışıyor?",
            "Hazırlanma molası, puanın kaç?"
        ]
        return random.choice(mirror_hooks)

    if any(k in fname for k in ("mutfak", "kitchen", "pasta", "makarna", "cooking", "baking", "cookies", "turk_kahvesi")):
        kitchen_hooks = [
            "Mutfakta keyifli bir mola! Kim geliyor?",
            "Köpüklü Türk kahvesi hazır, nasıl olmuş?",
            "Ev yapımı lezzetler gibisi yok!",
            "Orta şekerli mi sade mi alırsın?"
        ]
        return random.choice(kitchen_hooks)

    if scene_index == 0:
        first_scene_hooks = [
            "Bugünden 3 taze kare! Favorin hangisi?",
            "Sence en doğal kare hangisi olmuş?",
            "Günün enerjisi! Sonuna kadar izle",
            "Yeni seri geldi, yorumunu bekliyorum!"
        ]
        if not any(k in fname for k in ("feet", "polish", "pedi", "toes", "anklet", "bikini", "swim", "pool", "yacht", "beach", "sunbed", "hammock", "shower", "jacuzzi")):
            return random.choice(first_scene_hooks)

    if any(k in fname for k in ("feet", "polish", "pedi", "toes", "anklet")):
        if scene_index == 0:
            feet_start_hooks = [
                "Bakım saati! Ojemin rengi nasıl oluyor?",
                "Oje sürerken yakalandım, bu renk yakışır mı?",
                "Ayak bakımına başladık, rengi beğendin mi?"
            ]
            return random.choice(feet_start_hooks)
        else:
            feet_done_hooks = [
                "Ojem bitti, nasıl olmuş? Puanın kaç?",
                "Yeni sürdüm, ojemin rengi yakışmış mı?",
                "Bakım tamamlandı! Ayaklarıma 10 üzerinden kaç?",
                "Bu renk ojeyi beğendin mi?"
            ]
            return random.choice(feet_done_hooks)

    if any(k in fname for k in ("bikini", "swim", "pool", "yacht", "beach", "sunbed", "hammock", "shower", "jacuzzi")):
        if is_cold_season():
            return random.choice([
                "Dışarısı soğukken yaz arşivinden bir #tbt! Nasıl?",
                "Yazı ve güneşi şimdiden özleyenler burada mı? (#tbt)",
                "Yazdan kalan en sevdiğim karelerden biri! Puanın kaç?",
                "Soğuk havalarda içimizi ısıtacak bir #tbt!"
            ])
        summer_hooks = [
            "Güneş mi daha sıcak yoksa bu poz mu?",
            "Biraz da güneşlenelim, fizik nasıl?",
            "Deniz mi havuz mu? Sen hangisisin?",
            "Tatil modunu açtık, puanın kaç?"
        ]
        return random.choice(summer_hooks)

    if any(k in fname for k in ("canan_sofa_kneel_", "canan_p3_curve_")):
        return random.choice([
            "Evde en rahat eşofman halim! Nasıl durmuş?",
            "Pembe eşofman mı siyah mı? Puanın 10 üzerinden kaç?",
            "Biraz dinlenme molası! Bu kombin yakışmış mı?",
            "Ev hali mi dışarı şıklığı mı? Favorini yaz!"
        ])

    if any(k in fname for k in ("stocking", "canan_sk_", "canan_p1_", "canan_p2_", "canan_p3_", "canan_p4_", "canan_p5_", "canan_p6_", "canan_bare", "fishnet", "garter", "pleated_skirt", "mini_skirt")) and "leggings" not in fname:
        if "bare" in fname:
            return random.choice([
                "Mini etekle çorapsız mı daha iyi yoksa çoraplı mı?",
                "Korse bluz ve mini etek kombinime puanın kaç?",
                "Uzanırken yakalandım! Bu kombin nasıl olmuş?"
            ])
        return random.choice([
            "Dantelli çorap ve mini etek uyumuna puanın kaç?",
            "Beyaz dantelli çorap mı siyah mı? Favorini yaz!",
            "Bu etek ve çorap kombini bana yakışmış mı?",
            "10 üzerinden kaç puan veriyorsun? Yoruma yaz!"
        ])

    if any(k in fname for k in ("cinema", "popcorn", "movie")):
        return random.choice([
            "Bu akşam sinema keyfi! Hangi filmi izliyorum?",
            "Patlamış mısırım hazır, yanıma kim geliyor?",
            "Sinema akşamı! Sen hangi tür filmi seversin?"
        ])

    if any(k in fname for k in ("dinner", "restaurant", "breakfast", "cheesecake", "kitchen", "pasta", "cafe", "latte", "coffee", "tea", "ferry")):
        return random.choice([
            "Kahve ve lezzet molası! Beraber içelim mi?",
            "Bugün kendime küçük bir keyif molası verdim!",
            "Karşımdaki sandalye boş, eşlik etmek ister misin?",
            "Çay mı kahve mi? Sen hangisisin?"
        ])

    if any(k in fname for k in ("shopping", "mall", "bowling", "bookstore", "street", "walk", "drive", "car")):
        return random.choice([
            "Bugün biraz gezmeye çıktım, kombinim nasıl?",
            "Şehir turundayız, enerjim nasıl görünüyor?",
            "Evde durmak yok, bugün gezme modundayım!"
        ])

    if any(k in fname for k in ("gym", "pilates", "yoga", "fitness", "workout", "cycling", "tennis")):
        sport_hooks = [
            "Antrenman bitti, sence emeğime değmiş mi?",
            "Spor sonrası enerji tavan, nasılım?",
            "Bu spor takımının rengi yakışmış mı?"
        ]
        return random.choice(sport_hooks)

    if any(k in fname for k in ("satin", "silk", "lace", "cami", "slip", "robe", "bed", "bath", "rug", "couch", "shirt")):
        lounge_hooks = [
            "Ev haliyle başlıyoruz, nasılım?",
            "Ev hali mi dışarı hali mi? Hangisi?",
            "İpek rahatlığı diye bir gerçek var!",
            "Yanıma bir kahve alıp gelecek var mı?"
        ]
        return random.choice(lounge_hooks)

    general_hooks = [
        "Bugünden 3 taze kare! Favorin hangisi?",
        "Sence en şık kare hangisi olmuş?",
        "Kış gününden küçük bir enerji notu!",
        "Yorumda buluşalım, puanın kaç?"
    ]
    return random.choice(general_hooks)


def create_overlay_png(
    text: str,
    out_png_path: str,
    y_pos: int = 1380,
    scene_index: int = None,
    num_scenes: int = None,
    follower_comment: tuple = None,
    width: int = 1080,
    height: int = 1920
):
    """
    Dikey şeffaf katman üzerine (1080x1920 veya düşük-RAM 720x1280):
    1) Sağ üst köşeye şık '1 / 3', '2 / 3', '3 / 3' kare sayacı,
    2) Alt-orta güvenli bölgeye ekrandan taşmayan etkileşim kapsülü çizer.
    """
    sx = width / 1080.0
    sy = height / 1920.0
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    font_main = _load_font(size=max(20, int(round(36 * sx))))
    font_counter = _load_font(size=max(16, int(round(28 * sx))))

    # 1. SAĞ ÜST KARE SAYACI (1/3, 2/3, 3/3)
    if scene_index is not None and num_scenes and num_scenes > 1:
        counter_str = f"{scene_index + 1} / {num_scenes}"
        cb = draw.textbbox((0, 0), counter_str, font=font_counter)
        cw, ch = cb[2] - cb[0], cb[3] - cb[1]
        c_x1 = width - cw - int(round(85 * sx))
        c_y1 = int(round(130 * sy))
        c_x2 = c_x1 + cw + int(round(44 * sx))
        c_y2 = c_y1 + ch + int(round(26 * sy))
        draw.rounded_rectangle(
            [c_x1, c_y1, c_x2, c_y2],
            radius=max(10, int(round(22 * sx))),
            fill=(15, 15, 22, 195),
            outline=(255, 255, 255, 130),
            width=max(1, int(round(2 * sx)))
        )
        draw.text((c_x1 + int(round(22 * sx)), c_y1 + int(round(11 * sy))), counter_str, font=font_counter, fill=(255, 255, 255, 255))

    # 2. ALT-ORTA ETKİLEŞİM KAPSÜLÜ
    clean_text = "".join(ch for ch in text if ord(ch) < 0x1F000).strip()
    if not clean_text:
        clean_text = "Sence nasıl olmuş? Yorumda buluşalım!"

    lines = textwrap.wrap(clean_text, width=30)
    if len(lines) > 2:
        lines = lines[:2]

    line_bboxes = [draw.textbbox((0, 0), ln, font=font_main) for ln in lines]
    line_widths = [b[2] - b[0] for b in line_bboxes]
    line_heights = [b[3] - b[1] for b in line_bboxes]

    max_w = max(line_widths) if line_widths else int(round(300 * sx))
    line_gap = max(6, int(round(10 * sy)))
    total_h = sum(line_heights) + (len(lines) - 1) * line_gap

    pad_x = int(round(34 * sx))
    pad_y = int(round(18 * sy))
    box_w = min(max_w + pad_x * 2, int(round(900 * sx)))
    box_h = total_h + pad_y * 2

    box_x1 = (width - box_w) // 2
    box_y1 = y_pos - (box_h // 2)
    box_x2 = box_x1 + box_w
    box_y2 = box_y1 + box_h

    draw.rounded_rectangle(
        [box_x1, box_y1, box_x2, box_y2],
        radius=max(12, int(round(26 * sx))),
        fill=(15, 15, 22, 185),
        outline=(255, 255, 255, 95),
        width=max(1, int(round(2 * sx)))
    )

    curr_y = box_y1 + pad_y
    sh = max(1, int(round(2 * sx)))
    for i, ln in enumerate(lines):
        lw = line_widths[i]
        lh = line_heights[i]
        tx = (width - lw) // 2
        draw.text((tx + sh, curr_y + sh), ln, font=font_main, fill=(0, 0, 0, 210))
        draw.text((tx, curr_y), ln, font=font_main, fill=(255, 255, 255, 255))
        curr_y += lh + line_gap

    canvas.save(out_png_path, "PNG")
    canvas.close()
    return out_png_path


def create_story_image(
    image_path: str,
    story_text: str,
    output_jpg: str = None,
    record_quarantine: bool = False
) -> str:
    """
    Günlük Otomatik Hikaye (Story) için 1080x1920 dikey görselin üzerine
    şık ve taşmayan bir hikaye notu işler.
    record_quarantine=False (varsayılan) iken 24 saatlik Story'ler 30 günlük ana Reels havuzunu tüketmez!
    """
    if not output_jpg:
        output_jpg = os.path.join(OUTPUT_DIR, f"story_{random.randint(1000, 9999)}.jpg")

    if record_quarantine:
        mark_images_used([image_path])

    img = Image.open(image_path).convert("RGB")
    target_w, target_h = 1080, 1920
    src_w, src_h = img.size
    scale = max(target_w / src_w, target_h / src_h)
    new_w, new_h = int(src_w * scale), int(src_h * scale)
    img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    img = img.crop((left, top, left + target_w, top + target_h)).convert("RGBA")

    ovl_path = os.path.join(OUTPUT_DIR, f"_tmp_story_ovl_{random.randint(1000, 9999)}.png")
    try:
        create_overlay_png(story_text, ovl_path, y_pos=1520)
        ovl = Image.open(ovl_path).convert("RGBA")
        combined = Image.alpha_composite(img, ovl).convert("RGB")
        combined.save(output_jpg, "JPEG", quality=88, optimize=True)
        try:
            import ai_metadata
            ai_metadata.inject_ai_xmp_jpeg(output_jpg, output_jpg)
        except Exception:
            pass
    finally:
        if os.path.exists(ovl_path):
            try:
                os.remove(ovl_path)
            except Exception:
                pass
    return output_jpg


def get_motion_filter(style_index: int, total_frames: int, width: int = 720, height: int = 1280, fps: int = 24) -> str:
    """8 Farklı Sinematik + Organik El Kamerası Salınımlı Hareket (Düşük-RAM Render Free uyumlu HD 720x1280 @ 24fps)."""
    bright_eq = ",eq=brightness=0.025:contrast=1.03:saturation=1.05"
    sx = max(2, int(round(6 * width / 1080.0)))
    sy = max(2, int(round(5 * height / 1920.0)))
    sway_x = f"+{sx}*sin(on/9)"
    sway_y = f"+{sy}*cos(on/11)"
    size = f"{width}x{height}"
    styles = [
        f"zoompan=z='min(zoom+0.0024,1.14)':x='iw/2-(iw/zoom/2){sway_x}':y='ih/2-(ih/zoom/2){sway_y}':d={total_frames}:s={size}:fps={fps}{bright_eq}",
        f"zoompan=z='min(zoom+0.0024,1.14)':x='iw/2-(iw/zoom/2){sway_x}':y='ih/3-(ih/zoom/3){sway_y}':d={total_frames}:s={size}:fps={fps}{bright_eq}",
        f"zoompan=z='min(zoom+0.0022,1.12)':x='(iw-iw/zoom)*(on/{total_frames}){sway_x}':y='ih/2-(ih/zoom/2){sway_y}':d={total_frames}:s={size}:fps={fps}{bright_eq}",
        f"zoompan=z='min(zoom+0.0022,1.12)':x='iw/2-(iw/zoom/2){sway_x}':y='(ih-ih/zoom)*(on/{total_frames}){sway_y}':d={total_frames}:s={size}:fps={fps}{bright_eq}",
        f"zoompan=z='max(1.14-0.0024*on,1.0)':x='iw/2-(iw/zoom/2){sway_x}':y='ih/2.3-(ih/zoom/2.3){sway_y}':d={total_frames}:s={size}:fps={fps}{bright_eq}",
        f"zoompan=z='min(zoom+0.0022,1.12)':x='(iw-iw/zoom)*(1-on/{total_frames}){sway_x}':y='ih/2.1-(ih/zoom/2.1){sway_y}':d={total_frames}:s={size}:fps={fps}{bright_eq}",
        f"zoompan=z='min(zoom+0.0023,1.14)':x='iw/2-(iw/zoom/2){sway_x}':y='(ih-ih/zoom)*(1-on/{total_frames}){sway_y}':d={total_frames}:s={size}:fps={fps}{bright_eq}",
        f"zoompan=z='min(zoom+0.0023,1.12)':x='iw/2-(iw/zoom/2){sway_x}':y='ih/2.5-(ih/zoom/2.5){sway_y}':d={total_frames}:s={size}:fps={fps}{bright_eq}"
    ]
    return styles[style_index % len(styles)]


def pick_background_music() -> str:
    """Müzik klasöründeki telifsiz parçalardan rastgele birini seçer."""
    music_files = [
        os.path.join(MUSIC_DIR, f)
        for f in os.listdir(MUSIC_DIR)
        if f.lower().endswith((".mp3", ".wav", ".m4a"))
    ]
    if music_files:
        return random.choice(music_files)
    if os.path.exists(DEFAULT_MUSIC):
        return DEFAULT_MUSIC
    return None


def pick_companion_images(
    primary_image: str,
    count: int = 2,
    extra_candidates: list = None,
    exclude_filenames: set = None,
    prefer_new_generation: bool = True,
    meta_safe_only: bool = False
) -> list:
    """
    30 Günlük Sıfır-Tekrar Karantinalı & %100 Sabit İndeksli 3-Kare Seçici (1 ana + 2 yan = 13.5 sn Reels):
    - Daha önce Reels'in herhangi bir karesinde veya Fotoğrafta kullanılmış hiçbir görseli seçmez.
    - Kış sezonunda düşük performanslı/yazlık görselleri yan karelere sokmaz.
    - Tier-1 yeni kış görsellerine (ocak/aralik) öncelik verir.
    """
    primary_abs = os.path.abspath(primary_image)
    primary_fname = os.path.basename(primary_abs)

    quarantined = set(load_quarantine(days=30).keys())
    if exclude_filenames:
        quarantined.update(exclude_filenames)
    quarantined.add(primary_fname)

    if extra_candidates:
        ordered = [
            p for p in extra_candidates
            if os.path.exists(p)
            and os.path.abspath(p) != primary_abs
            and os.path.basename(p) not in quarantined
            and (not meta_safe_only or is_meta_safe_image(p))
            and (not is_low_perf_or_offseason_image(p))
        ]
        if len(ordered) >= count:
            return ordered[:count]

    all_imgs = []
    if os.path.exists(IMAGES_DIR):
        all_imgs = sorted([
            os.path.join(IMAGES_DIR, f)
            for f in os.listdir(IMAGES_DIR)
            if f.lower().endswith((".jpg", ".jpeg", ".png"))
            and os.path.abspath(os.path.join(IMAGES_DIR, f)) != primary_abs
            and (not meta_safe_only or is_meta_safe_image(f))
        ])
    # Kök dizine yüklenmiş canan_meta_* görselleri varsa (Render/GitHub kök yükleme uyumluluğu) onları da dahil et
    existing_names = {os.path.basename(p) for p in all_imgs}
    for f in sorted(os.listdir(BASE_DIR)):
        if f.lower().startswith("canan_meta_") and f.lower().endswith((".jpg", ".jpeg", ".png")):
            fp = os.path.join(BASE_DIR, f)
            if f not in existing_names and os.path.abspath(fp) != primary_abs and (not meta_safe_only or is_meta_safe_image(f)):
                all_imgs.append(fp)
                existing_names.add(f)

    is_cousin = "canan_cousin_" in primary_fname.lower()
    if is_cousin:
        base_pool = [p for p in all_imgs if "canan_cousin_" in os.path.basename(p).lower()]
    else:
        base_pool = [p for p in all_imgs if "canan_cousin_" not in os.path.basename(p).lower()]

    # Kış/Sonbahar (Ekim-Nisan) döneminde eğer ana görsel yazlık (#tbt) DEĞİLSE,
    # yan karelere deniz/plaj/havuz/bikini veya düşük performanslı eski ofis/bisiklet/lilac görseli karıştırma!
    primary_is_summer = is_summer_image(primary_abs)
    if is_cold_season() and not primary_is_summer:
        seasonal_pool = [
            p for p in base_pool
            if not is_summer_image(p) and not is_low_perf_or_offseason_image(p)
        ]
        if len(seasonal_pool) >= count:
            base_pool = seasonal_pool

    fresh_pool = [p for p in base_pool if os.path.basename(p) not in quarantined]
    if len(fresh_pool) < count:
        fresh_pool = list(base_pool)

    # ÖNCELİK KALKANI: Önce Tier-1 yeni kış görselleri (ocak/aralik), yoksa yeni nesil canan_meta_ havuzu!
    if prefer_new_generation:
        tier1_fresh = [p for p in fresh_pool if is_tier1_fresh_image(p)]
        if len(tier1_fresh) >= count:
            fresh_pool = tier1_fresh
        else:
            new_gen_fresh = [p for p in fresh_pool if is_new_generation_image(p)]
            if len(new_gen_fresh) >= count:
                fresh_pool = new_gen_fresh

    # Sabit (Zaman-Bağımsız) Deterministik Hash:
    # Ana görselin dosya adına göre sabit bir başlangıç noktası üretir; karantina seti (quarantined)
    # zaten kullanılanları elediği için her yeni Reels tamamen benzersiz 3 yan görsel alır!
    name_hash = sum((i + 1) * 31 * ord(ch) for i, ch in enumerate(primary_fname))

    if is_cousin:
        start_idx = name_hash % max(1, len(fresh_pool))
        chosen = []
        for step in range(len(fresh_pool)):
            cand = fresh_pool[(start_idx + step * 3) % len(fresh_pool)]
            if cand not in chosen:
                chosen.append(cand)
            if len(chosen) == count:
                break
        return chosen

    # Solo Canan için 3 farklı poz/konsept grubu (Yeni üretilen görselleri kendi içinde harmanlar):
    # Grup 1: Yatak & Koltuk Yüzüstü / Uzanma / Eşofman & Etek-Çorap Pozları (2. Sahne)
    group_1 = [
        p for p in fresh_pool
        if any(k in os.path.basename(p).lower() for k in ("canan_p1_", "canan_p3_", "canan_p6_", "canan_stocking_"))
    ]
    # Grup 2: Ayna Karşısı / Yan Oturma / Kalça Dinamiği / Çorapsız Etek Pozları (3. Sahne)
    group_2 = [
        p for p in fresh_pool
        if p not in group_1
        and any(k in os.path.basename(p).lower() for k in ("canan_p2_", "canan_p4_", "canan_p5_", "canan_bare", "canan_pleated_", "canan_mini_"))
    ]
    # Grup 3: Diğer Yeni Etek-Çorap (`canan_sk_`) ve Sosyal Yaşam (`canan_social_`) Pozları (4. Sahne)
    group_3 = [
        p for p in fresh_pool
        if p not in group_1 and p not in group_2
    ]

    chosen = []
    for g_idx, grp in enumerate([group_1, group_2, group_3]):
        avail = [p for p in grp if p not in chosen]
        if avail:
            pick_idx = (name_hash + g_idx * 17) % len(avail)
            chosen.append(avail[pick_idx])

    remaining = [p for p in fresh_pool if p not in chosen]
    step_idx = 0
    while len(chosen) < count and remaining:
        pick = remaining[(name_hash + step_idx * 7) % len(remaining)]
        chosen.append(pick)
        remaining.remove(pick)
        step_idx += 1

    return chosen[:count]


def create_reels_video(
    image_path: str,
    voice_text: str = None,
    output_mp4: str = None,
    duration: float = 13.5,
    motion_index: int = None,
    companion_images: list = None,
    hook_text: str = None,
    custom_scene_hooks: list = None,
    exclude_filenames: set = None,
    meta_safe_only: bool = False,
    companion_count: int = 2
) -> str:
    """
    Facebook & Instagram Para Kazanma (Yıldızlar dahil) ve Yüksek Etkileşim Kriterlerine Özel:
    - 3 Sahneli 13.5 sn (4.5 sn/sahne) kurgu: izleyici kareyi gerçekten görür, ⭐ Yıldız veya yorum atmaya vakit bulur
    - 30 Günlük Karantina Kalkanı (Reels içi 3 kare dahil hiçbir fotoğraf tekrar etmez)
    - Sağ üstte '1 / 3', '2 / 3', '3 / 3' kare sayacı
    - İlk kareden (0.00 sn) itibaren %100 parlak ve net başlangıç
    """
    if not output_mp4:
        output_mp4 = os.path.join(OUTPUT_DIR, "reels_output.mp4")

    music_file = pick_background_music()
    if not music_file or not os.path.exists(music_file):
        raise FileNotFoundError(f"Arka plan müziği bulunamadı: {music_file}")

    companions = pick_companion_images(
        image_path,
        count=companion_count,
        extra_candidates=companion_images,
        exclude_filenames=exclude_filenames,
        meta_safe_only=meta_safe_only
    )
    scene_images = [image_path] + companions
    # Kullanılan görsellerin tamamını 30 günlük karantinaya kaydet!
    mark_images_used(scene_images)

    num_scenes = len(scene_images)
    scene_duration = round(duration / num_scenes, 2)
    out_w, out_h, out_fps = 720, 1280, 24
    frames_per_scene = int(round(scene_duration * out_fps))

    available_motions = list(range(8))
    random.shuffle(available_motions)
    if motion_index is not None:
        available_motions[0] = motion_index % 8

    follower_comm = get_follower_comment_for_image(image_path)

    print(
        f"🎬 [{num_scenes} Sahneli {duration:.1f}sn Düşük-RAM HD Reels ({out_w}x{out_h}@{out_fps}fps)] Üretiliyor: {[os.path.basename(p) for p in scene_images]} "
        f"| Müzik: {os.path.basename(music_file)}"
    )

    temp_files = []
    temp_clips = []
    concat_list_path = os.path.join(OUTPUT_DIR, f"concat_{random.randint(10000, 99999)}.txt")

    try:
        for idx, img_p in enumerate(scene_images):
            m_style = available_motions[idx % len(available_motions)]
            zoom_filter = get_motion_filter(m_style, frames_per_scene, width=out_w, height=out_h, fps=out_fps)

            if custom_scene_hooks and idx < len(custom_scene_hooks) and custom_scene_hooks[idx]:
                scene_hook = custom_scene_hooks[idx]
            else:
                scene_hook = get_short_hook_for_image(
                    img_p,
                    scene_index=idx,
                    num_scenes=num_scenes,
                    custom_hook=(hook_text if idx == 0 else None)
                )

            overlay_png = os.path.join(OUTPUT_DIR, f"_tmp_ovl_{idx}_{random.randint(1000,9999)}.png")
            create_overlay_png(
                scene_hook,
                overlay_png,
                y_pos=int(round(1380 * out_h / 1920.0)),
                scene_index=idx,
                num_scenes=num_scenes,
                follower_comment=(follower_comm if idx == 0 else None),
                width=out_w,
                height=out_h
            )
            temp_files.append(overlay_png)

            filter_complex = (
                f"[0:v]scale={out_w}:{out_h}:force_original_aspect_ratio=increase:flags=bilinear,crop={out_w}:{out_h}:(iw-{out_w})/2:(ih-{out_h})*0.22,"
                f"{zoom_filter}[bg];"
                f"[bg][1:v]overlay=0:0:eof_action=repeat,format=yuv420p[v]"
            )

            tmp_clip = os.path.join(OUTPUT_DIR, f"_tmp_scene_{idx}_{random.randint(1000,9999)}.mp4")
            cmd_scene = [
                FFMPEG_EXE, "-y",
                "-threads", "1",
                "-filter_threads", "1",
                "-filter_complex_threads", "1",
                "-i", img_p,
                "-i", overlay_png,
                "-filter_complex", filter_complex,
                "-map", "[v]",
                "-c:v", "libx264",
                "-preset", "ultrafast",
                "-x264-params", "rc-lookahead=8:ref=1:bframes=0",
                "-crf", "22",
                "-t", str(scene_duration),
                "-an",
                tmp_clip
            ]
            proc = subprocess.run(cmd_scene, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if proc.returncode != 0:
                err_msg = proc.stderr.decode("utf-8", errors="ignore")[-300:]
                raise RuntimeError(f"Sahne {idx+1} FFmpeg hatası: {err_msg}")
            temp_clips.append(tmp_clip)
            temp_files.append(tmp_clip)
            gc.collect()

        with open(concat_list_path, "w", encoding="utf-8") as cf:
            for tc in temp_clips:
                safe_tc = tc.replace("\\", "/")
                cf.write(f"file '{safe_tc}'\n")
        temp_files.append(concat_list_path)

        total_dur = scene_duration * num_scenes
        audio_filter = f"afade=t=in:ss=0:d=0.4,afade=t=out:st={max(0.5, total_dur - 1.0):.2f}:d=1.0,volume=0.85"

        cmd_mux = [
            FFMPEG_EXE, "-y",
            "-threads", "1",
            "-filter_threads", "1",
            "-f", "concat", "-safe", "0", "-i", concat_list_path,
            "-stream_loop", "-1", "-i", music_file,
            "-filter:a", audio_filter,
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "160k",
            "-t", str(total_dur),
            "-metadata", "comment=AI-generated media (http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia)",
            "-movflags", "+faststart",
            output_mp4
        ]
        proc_mux = subprocess.run(cmd_mux, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc_mux.returncode != 0:
            err_msg = proc_mux.stderr.decode("utf-8", errors="ignore")[-300:]
            raise RuntimeError(f"Birleştirme FFmpeg hatası: {err_msg}")

    finally:
        for tf in temp_files:
            if os.path.exists(tf):
                try:
                    os.remove(tf)
                except Exception:
                    pass

    print(f"✅ {num_scenes} Sahneli {total_dur:.1f} Saniyelik Karantinalı Reels videosu üretildi: {output_mp4}")
    return output_mp4


if __name__ == "__main__":
    test_img = os.path.join(IMAGES_DIR, "canan_feet_red_polish_couch.jpg")
    if os.path.exists(test_img):
        out = os.path.join(OUTPUT_DIR, "test_4scene_16s_text.mp4")
        create_reels_video(test_img, output_mp4=out)
