import html
from urllib.parse import quote

from api.pwmodels import BigItem, Item, db


def generate_opengraph(item: Item | BigItem) -> str:
    # All user-controlled fields must be HTML-escaped to prevent XSS.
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
