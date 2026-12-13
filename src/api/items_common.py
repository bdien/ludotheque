import base64
import contextlib
import hashlib
import html
import io
import logging
import os
from urllib.parse import quote

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

import api
from api.pwmodels import BigItem, Item, db

# Pillow safety limits
# Cap decoded pixel count to mitigate decompression bombs (default Pillow warns at
# ~89 Mpx; we set a hard error well above legitimate input but far below DoS sizes).
Image.MAX_IMAGE_PIXELS = 40_000_000
# Allowed input formats for uploaded pictures.
_ALLOWED_IMAGE_FORMATS = {"PNG", "JPEG", "WEBP", "AVIF", "GIF"}
# Maximum size of a single base64-encoded picture payload (~12 MB of decoded bytes).
_MAX_PICTURE_B64_LEN = 16 * 1024 * 1024

LUDO_STORAGE = os.getenv("LUDO_STORAGE", "../../storage").removesuffix("/")


def generate_opengraph(item: Item | BigItem) -> str:
    # All user-controlled fields must be% HTML-escaped to prevent XSS.
    name = html.escape(item.name or "", quote=True)
    description = html.escape((item.description or "").replace("\n", " "), quote=True)

    out = "<!doctype html>\n<html>\n<head>\n"
    out += f"  <title>{name}</title>\n"
    out += f'  <meta property="og:title" content="{name}"/>\n'
    out += '  <meta property="og:type" content="website"/>\n'
    out += '  <meta property="og:site_name" content="Ludo du Poisson-Lune"/>\n'
    out += '  <meta property="og:locale" content="fr_FR"/>\n'
    out += f'  <meta property="og:url" content="https://ludotheque.fly.dev/bigitems/{int(item.id)}"/>\n'
    out += f'  <meta property="og:description" content="{description}"/>\n'
    for i in item.pictures or []:
        # URL-encode the filename, then HTML-escape the resulting URL.
        safe_url = html.escape(
            f"https://ludotheque.fly.dev/storage/img/{quote(str(i), safe='')}",
            quote=True,
        )
        out += f'  <meta property="og:image" content="{safe_url}"/>\n'
    out += "</head>\n<body></body>\n</html>\n"
    return out


def find_next_itemid() -> int:
    "Find the smallest positive integer not used as an ID in Item or BigItem"

    # Take every used id (plus a virtual 0 so that a free id 1 is detected) and
    # return the smallest one whose successor is unused, i.e. the first gap.
    with db:
        (candidate,) = db.execute_sql(
            "WITH used(id) AS ("
            "  SELECT id FROM item UNION SELECT id FROM bigitem UNION SELECT 0"
            ") "
            "SELECT MIN(u.id) + 1 FROM used u "
            "WHERE u.id + 1 NOT IN (SELECT id FROM used)"
        ).fetchone()

    return candidate


def pictures_modif(
    item_id: int, oldpictures: list[str] | str, newpictures: list[str] | str
) -> list[str]:
    """Receive pictures (might be data), create and remove files"""

    if isinstance(oldpictures, str) or isinstance(newpictures, str):
        raise RuntimeError("Invalid type")

    if oldpictures == newpictures:
        return oldpictures

    # Build all movements
    retnewpictures = []
    for p in newpictures:
        # Already existing pictures
        if not p.startswith("data:"):
            if p in oldpictures:
                retnewpictures.append(p)
                oldpictures.remove(p)
            continue

        # New pictures (base64-encoded bytes). Cap input size to prevent
        # memory/CPU exhaustion via huge payloads.
        if len(p) > _MAX_PICTURE_B64_LEN:
            raise HTTPException(413, "Picture too large")
        try:
            raw = base64.b64decode(p.split(",", 1)[1], validate=False)
        except (ValueError, IndexError) as e:
            raise HTTPException(400, "Invalid picture encoding") from e
        imgdata = io.BytesIO(raw)

        # Open and validate format/decompression-bomb safety.
        try:
            img = Image.open(imgdata)
            if img.format not in _ALLOWED_IMAGE_FORMATS:
                raise HTTPException(400, f"Unsupported image format: {img.format}")
            # Force decoding now so MAX_IMAGE_PIXELS / format errors raise here
            # rather than later in save().
            img.load()
        except (UnidentifiedImageError, Image.DecompressionBombError) as e:
            raise HTTPException(400, "Invalid or oversized image") from e
        image_max_dim = api.config.image_max_dim
        if (img.width > image_max_dim) or (img.height > image_max_dim):
            img.thumbnail((image_max_dim, image_max_dim))

        # Filename based on hash
        hash = hashlib.md5(img.tobytes()).hexdigest()  # noqa: S324
        filename = f"jeu_{item_id:05d}_{hash}.webp"
        if filename not in retnewpictures:
            logging.info("Saving new picture '%s'", filename)
            img.save(f"{LUDO_STORAGE}/img/{filename}")
            img.thumbnail((api.config.thumb_dim, api.config.thumb_dim))
            img.save(f"{LUDO_STORAGE}/thumb/{filename}")
            retnewpictures.append(filename)

    # Remove all non-referenced pictures
    for p in oldpictures:
        logging.info("Removing picture '%s'", p)
        with contextlib.suppress(Exception):
            os.unlink(f"{LUDO_STORAGE}/img/{p}")
        with contextlib.suppress(Exception):
            os.unlink(f"{LUDO_STORAGE}/thumb/{p}")

    # Final structure for DB
    return retnewpictures
