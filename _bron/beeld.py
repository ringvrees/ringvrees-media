"""Vaste Ringvrees-beeldbehandeling: rustige kleur, warme papiertoon, fijne korrel. Maakt WebP in 1600, 1200 en 800 breed
(kwaliteit 70: lichter voor Google en mobiel) en voor Google ook JPG's in 4:3 en 1:1 in img/artikelen/r/."""
import json, pathlib, numpy as np
from PIL import Image, ImageEnhance
ROOT = pathlib.Path(__file__).resolve().parent.parent
UIT = ROOT / "img" / "artikelen" / "v"

def behandel(im):
    im = im.convert("RGB")
    im = ImageEnhance.Color(im).enhance(0.74)
    im = ImageEnhance.Contrast(im).enhance(1.07)
    a = np.asarray(im).astype(np.float32) / 255
    papier = np.array([242, 232, 214], np.float32) / 255
    a = a * 0.82 + (a * papier) * 0.18 + 0.03            # warme toon en iets opgetilde zwarten
    a = 18/255 + a * (1 - 26/255)
    rng = np.random.default_rng(7)
    a += rng.normal(0, 0.016, a.shape[:2])[..., None]    # monochrome korrel
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))

def _focus_lijst():
    p = ROOT / "img" / "artikelen" / "r" / "_focus.json"
    return json.loads(p.read_text()) if p.exists() else {}


def maak(slug, foto=True, focus=None):
    bron = ROOT / "img" / "artikelen" / f"{slug}.jpg"
    if not bron.exists(): return False
    UIT.mkdir(parents=True, exist_ok=True)
    doel = UIT / f"{slug}-1200.webp"
    r43 = ROOT / "img" / "artikelen" / "r" / f"{slug}-4x3.jpg"
    fl = _focus_lijst()
    if doel.exists() and r43.exists() and doel.stat().st_mtime > bron.stat().st_mtime:
        if fl.get(slug) != focus:  # alleen de uitsneden opnieuw als de focus veranderde
            im = Image.open(bron); verhoudingen(slug, behandel(im) if foto else im.convert("RGB"), foto, focus)
        return True
    im = Image.open(bron)
    im = behandel(im) if foto else im.convert("RGB")
    for w in (1600, 1200, 800):
        k = im if im.width <= w else im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
        k.save(UIT / f"{slug}-{w}.webp", "WEBP", quality=70, method=6)
    verhoudingen(slug, im, foto, focus)
    return True

def verhoudingen(slug, im, foto=True, focus=None):
    """4:3 (1200x900) en 1:1 (1200x1200) voor Google Discover en de nieuwsblokken. Foto's: midden uitsnijden;
    getekende beelden: passend op papier zetten, zodat er niets van de tekening wegvalt."""
    R = ROOT / "img" / "artikelen" / "r"; R.mkdir(parents=True, exist_ok=True)
    for naam, (W, H) in {"4x3": (1200, 900), "1x1": (1200, 1200)}.items():
        if foto:
            s = max(W / im.width, H / im.height)
            k = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
            fx, fy = focus or (0.5, 0.5)  # beeld_focus: midden van het onderwerp
            l = min(max(round(k.width * fx - W / 2), 0), k.width - W); t = min(max(round(k.height * fy - H / 2), 0), k.height - H)
            k = k.crop((l, t, l + W, t + H))
        else:
            k = Image.new("RGB", (W, H), (242, 236, 225))
            s = min(W / im.width, H / im.height) * 0.92
            t = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
            k.paste(t, ((W - t.width) // 2, (H - t.height) // 2))
        k.save(R / f"{slug}-{naam}.jpg", "JPEG", quality=72, optimize=True, progressive=True)
    fl = _focus_lijst(); fl[slug] = focus
    (R / "_focus.json").write_text(json.dumps(fl, sort_keys=True, indent=0))
