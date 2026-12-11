"""Scan simulé : le PDF devient une image par page, de travers, bruitée, parfois tamponnée.

Chaque page est rastérisée (pdfium), reçoit le tampon éventuel sur le champ désigné, est
tournée autour de son centre, vieillie (teinte du papier, flou, points de bruit) puis
compressée en JPEG. Le PDF obtenu n'a plus de couche texte : il faut un OCR pour le lire.
Les boîtes des champs subissent la même rotation (boîte englobante des coins tournés).

Déterministe : le bruit vient d'une graine du défaut, pdfium et libjpeg sont figés par les
versions des paquets. Complexité : O(pixels) par page.
"""

from __future__ import annotations

import io
import math
import random
from dataclasses import dataclass

import pypdfium2 as pdfium
import reportlab
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from intendant.demo.domain.documents import Defect, FieldPosition
from intendant.demo.infrastructure.pdf import PAGE_HEIGHT, PAGE_WIDTH

_POINTS_PER_INCH = 72
_WHITE = (255, 255, 255)
_STAMP_COLORS = ((178, 34, 34), (25, 60, 160))
_STAMP_FONT = f"{reportlab.__path__[0]}/fonts/VeraBd.ttf"
_STAMP_SIZE = 15.0
_NOISE_THRESHOLD = 2
"""Un pixel sur 128 devient un point de bruit (octet aléatoire inférieur au seuil)."""


@dataclass(frozen=True)
class _Scan:
    angle: float
    dpi: int
    quality: int
    seed: int
    stamp_on: str | None
    stamp: str | None

    @classmethod
    def of(cls, defect: Defect) -> _Scan:
        def number(name: str) -> str:
            value = defect.detail(name)
            if value is None:
                raise ValueError(f"défaut scan sans « {name} »")
            return value

        return cls(
            angle=float(number("angle")),
            dpi=int(number("resolution_dpi")),
            quality=int(number("qualite_jpeg")),
            seed=int(number("graine")),
            stamp_on=defect.detail("tampon_sur"),
            stamp=defect.detail("tampon"),
        )

    @property
    def scale(self) -> float:
        """Pixels par point."""
        return self.dpi / _POINTS_PER_INCH


def scan(
    pdf: bytes, positions: tuple[FieldPosition, ...], defect: Defect
) -> tuple[bytes, tuple[FieldPosition, ...]]:
    """PDF image seule et positions des champs après rotation."""
    params = _Scan.of(defect)
    rng = random.Random(params.seed)  # noqa: S311 - bruit d'image reproductible, sans usage de sécurité
    stamp_box = next((p for p in positions if p.name == params.stamp_on), None)
    buffer = io.BytesIO()
    canvas = Canvas(buffer, pagesize=(PAGE_WIDTH, PAGE_HEIGHT), invariant=True)
    document = pdfium.PdfDocument(pdf)
    try:
        for number in range(1, len(document) + 1):
            bitmap = document[number - 1].render(scale=params.scale, grayscale=True)
            image = bitmap.to_pil().convert("RGB")
            if stamp_box is not None and stamp_box.page == number and params.stamp:
                image = _stamp(image, stamp_box, params, rng)
            jpeg = _jpeg(
                _age(image.rotate(params.angle, Image.Resampling.BICUBIC, fillcolor=_WHITE), rng),
                params.quality,
            )
            canvas.drawImage(ImageReader(io.BytesIO(jpeg)), 0, 0, PAGE_WIDTH, PAGE_HEIGHT)
            canvas.showPage()
    finally:
        document.close()
    canvas.save()
    return buffer.getvalue(), tuple(rotated(p, params.angle) for p in positions)


def rotated(position: FieldPosition, angle: float) -> FieldPosition:
    """Boîte englobante de la boîte tournée de `angle` degrés (sens trigonométrique, comme
    `Image.rotate`) autour du centre de la page, en coordonnées haut-gauche."""
    x0, top, x1, bottom = position.box
    cx, cy = PAGE_WIDTH / 2, PAGE_HEIGHT / 2
    cos, sin = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    corners = [
        (cx + (x - cx) * cos + (y - cy) * sin, cy - (x - cx) * sin + (y - cy) * cos)
        for x in (x0, x1)
        for y in (top, bottom)
    ]
    xs, ys = [c[0] for c in corners], [c[1] for c in corners]
    box = (round(min(xs), 2), round(min(ys), 2), round(max(xs), 2), round(max(ys), 2))
    return FieldPosition(position.name, position.page, box)


def _stamp(
    image: Image.Image, field: FieldPosition, params: _Scan, rng: random.Random
) -> Image.Image:
    """Tampon encreur centré sur le champ : l'encre se superpose au texte (multiplication)."""
    scale = params.scale
    font = ImageFont.truetype(_STAMP_FONT, round(_STAMP_SIZE * scale))
    text = params.stamp or ""
    left, top, right, bottom = font.getbbox(text)
    margin = round(6 * scale)
    width, height = right - left + 2 * margin, bottom - top + 2 * margin
    x0, y0, x1, y1 = (value * scale for value in field.box)
    origin = (round((x0 + x1 - width) / 2), round((y0 + y1 - height) / 2))
    color = rng.choice(_STAMP_COLORS)
    layer = Image.new("RGB", image.size, _WHITE)
    draw = ImageDraw.Draw(layer)
    corner = (origin[0] + width, origin[1] + height)
    draw.rectangle((origin, corner), outline=color, width=max(2, round(2 * scale)))
    draw.text((origin[0] + margin - left, origin[1] + margin - top), text, fill=color, font=font)
    return ImageChops.multiply(image, layer)


def _age(image: Image.Image, rng: random.Random) -> Image.Image:
    """Papier légèrement gris, flou d'optique et points de poussière."""
    tinted = image.point(lambda value: 18 + value * 215 // 255).filter(
        ImageFilter.GaussianBlur(0.6)
    )
    noise = Image.frombytes("L", image.size, rng.randbytes(image.width * image.height))
    specks = noise.point(lambda value: 255 if value < _NOISE_THRESHOLD else 0)
    return Image.composite(Image.new("RGB", image.size, (70, 70, 70)), tinted, specks)


def _jpeg(image: Image.Image, quality: int) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=quality, optimize=False)
    return buffer.getvalue()
