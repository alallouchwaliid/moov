"""Génère toutes les icônes MOOV (Android, iOS, web) à partir d'un dessin vectoriel du logo.

Usage (depuis le dossier mobile, avec Pillow installé, ex. le venv du backend) :
    ..\\backend\\.venv\\Scripts\\python tool\\make_icons.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
BLUE = (30, 69, 152)
WHITE = (255, 255, 255)
GREEN = (20, 122, 80)
S = 1024  # dessin en haute résolution puis réduction (anti-crénelage)


def glyph(draw, scale=1.0, color=WHITE, ring_color=GREEN, mono=False):
    """Dessine le « M » terminé par l'anneau vert, centré, à l'échelle `scale`."""
    o = S * (1 - scale) / 2

    def p(x, y):
        return (o + x * scale, o + y * scale)

    w = int(84 * scale)
    pts = [p(260, 760), p(260, 250), p(512, 540), p(764, 250), p(764, 700)]
    draw.line(pts, fill=color, width=w, joint="curve")
    for x, y in pts[:4]:
        draw.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=color)
    cx, cy = p(764, 790)
    r = 110 * scale
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    if not mono:
        r = 74 * scale
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ring_color)
        r, dy = 50 * scale, 22 * scale
        draw.ellipse([cx - r, cy - r - dy, cx + r, cy + r - dy], fill=color)


def full_icon(size, shape="square"):
    """Icône complète : fond bleu (carré, arrondi ou rond) + logo."""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if shape == "round":
        d.ellipse([0, 0, S - 1, S - 1], fill=BLUE)
        glyph(d, 0.86)
    elif shape == "rounded":
        d.rounded_rectangle([0, 0, S - 1, S - 1], radius=230, fill=BLUE)
        glyph(d)
    else:
        d.rectangle([0, 0, S, S], fill=BLUE)
        glyph(d)
    return img.resize((size, size), Image.LANCZOS)


def adaptive_layer(size, mono=False):
    """Calque avant-plan d'icône adaptative Android (logo dans la zone sûre de 66/108)."""
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    glyph(ImageDraw.Draw(img), 0.60, mono=mono)
    return img.resize((size, size), Image.LANCZOS)


def android():
    res = ROOT / "android/app/src/main/res"
    densities = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}
    for name, k in densities.items():
        folder = res / f"mipmap-{name}"
        folder.mkdir(parents=True, exist_ok=True)
        full_icon(int(48 * k), "rounded").save(folder / "ic_launcher.png")
        full_icon(int(48 * k), "round").save(folder / "ic_launcher_round.png")
        adaptive_layer(int(108 * k)).save(folder / "ic_launcher_foreground.png")
        adaptive_layer(int(108 * k), mono=True).save(folder / "ic_launcher_monochrome.png")

    anydpi = res / "mipmap-anydpi-v26"
    anydpi.mkdir(exist_ok=True)
    xml = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background"/>
    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>
    <monochrome android:drawable="@mipmap/ic_launcher_monochrome"/>
</adaptive-icon>
"""
    (anydpi / "ic_launcher.xml").write_text(xml, encoding="utf-8")
    (anydpi / "ic_launcher_round.xml").write_text(xml, encoding="utf-8")

    values = res / "values"
    (values / "colors.xml").write_text(
        """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="ic_launcher_background">#1E4598</color>
</resources>
""",
        encoding="utf-8",
    )


def ios():
    folder = ROOT / "ios/Runner/Assets.xcassets/AppIcon.appiconset"
    for f in folder.glob("Icon-App-*.png"):
        # ex. Icon-App-83.5x83.5@2x.png → 167 px ; iOS refuse la transparence
        base, mult = f.stem.removeprefix("Icon-App-").split("@")
        px = round(float(base.split("x")[0]) * int(mult.rstrip("x")))
        full_icon(px, "square").convert("RGB").save(f)


def web():
    icons = ROOT / "web/icons"
    full_icon(192).save(icons / "Icon-192.png")
    full_icon(512).save(icons / "Icon-512.png")
    full_icon(180).convert("RGB").save(icons / "apple-touch-icon.png")
    for size in (192, 512):
        img = Image.new("RGBA", (S, S), BLUE + (255,))
        glyph(ImageDraw.Draw(img), 0.72)
        img.resize((size, size), Image.LANCZOS).save(icons / f"Icon-maskable-{size}.png")
    full_icon(64, "rounded").save(ROOT / "web/favicon.png")


if __name__ == "__main__":
    android()
    ios()
    web()
    print("Icônes MOOV générées (Android, iOS, web).")
