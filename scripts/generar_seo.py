#!/usr/bin/env python3
"""Generate SEO product landing pages from the public BRASAS catalog.

Read-only: does not edit Sheets, create orders or access private data.
Usage:
  python3 scripts/generar_seo.py --catalog catalogo.json --limit 1
  python3 scripts/generar_seo.py --live --limit 1
"""
import argparse
import html
import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from string import Template

SITE = "https://brasasargentina.com"
PHOTO_HOSTS = {"lh3.googleusercontent.com", "drive.google.com"}


def clean(value, limit=2000):
    value = re.sub(r"<[^>]*>", " ", str(value or ""))
    return re.sub(r"\s+", " ", value).strip()[:limit].strip()


def esc(value):
    return html.escape(str(value), quote=True)


def slug(value):
    value = unicodedata.normalize("NFD", str(value or "").lower().replace("\u00d7", "x"))
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"(^-+|-+$)", "", re.sub(r"[^a-z0-9]+", "-", value))


def photo_url(value):
    try:
        parsed = urllib.parse.urlparse(str(value))
        return str(value) if parsed.scheme == "https" and parsed.hostname in PHOTO_HOSTS else ""
    except ValueError:
        return ""


def product_data(raw):
    variants = [v for v in raw.get("variantes", []) if isinstance(v, dict)
                and float(v.get("transferencia") or 0) > 0
                and not str(v.get("tag", "")).upper().startswith("PRUEBA")]
    name = clean(raw.get("nombre"), 95)
    if not name or not variants or not slug(name):
        return None
    pictures = raw.get("fotos") or []
    preferred = [f for f in pictures if isinstance(f, dict) and not f.get("cota") and not f.get("tag") and photo_url(f.get("u"))]
    preferred += [f for f in pictures if isinstance(f, dict) and not f.get("cota") and photo_url(f.get("u"))]
    cover = photo_url(preferred[0]["u"]) if preferred else ""
    desc = clean(raw.get("descripcion") or variants[0].get("descripcion"), 1700)
    if not desc:
        desc = "Conoce las medidas y configuraciones disponibles de este modelo BRASAS."
    return {"name": name, "slug": slug(name), "desc": desc, "cover": cover, "variants": variants}


def buy_url(product, variant=None):
    url = SITE + "/#/p/" + product["slug"]
    if variant is not None and len(product["variants"]) > 1:
        url += "/" + slug(variant.get("medida") or variant.get("tag"))
    return url


PRODUCT_TEMPLATE = Template('''<!doctype html>
<html lang="es-AR"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>$title</title><meta name="description" content="$description">
<link rel="canonical" href="$canonical">
<meta property="og:type" content="product"><meta property="og:site_name" content="BRASAS">
<meta property="og:title" content="$title"><meta property="og:description" content="$description">
<meta property="og:url" content="$canonical">$og_image
<link rel="icon" href="../../favicon-32.png" type="image/png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;700&family=Oswald:wght@400;500;600;700&display=swap" rel="stylesheet">
<script type="application/ld+json">$structured_data</script>
<style>
:root{color-scheme:dark;--bg:#0b0b0a;--s1:#121211;--line:#3b3833;--gold:#e4bc6e;--txt:#ece7dc;--muted:#bdb7ab}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.65 "Archivo",sans-serif}
a{color:inherit}a:focus-visible{outline:2px solid var(--gold);outline-offset:4px}
.wrap{width:min(1160px,calc(100% - 36px));margin:auto}
header{background:#080909;border-bottom:1px solid var(--line)}header .wrap{min-height:80px;display:flex;align-items:center;justify-content:space-between;gap:15px}
.logo{color:var(--gold);font:600 32px/1 "Oswald",sans-serif;letter-spacing:.06em;text-decoration:none}.logo sup{font:11px "Archivo"}
nav{display:flex;gap:22px;font-size:13px}main{padding:36px 0 68px}.crumb{color:var(--muted);font-size:12px;margin-bottom:26px}.crumb a{color:var(--muted);text-decoration:none}
.kicker{color:var(--gold);font-size:12px;font-weight:700;letter-spacing:.17em;text-transform:uppercase}
h1{font:500 clamp(37px,5vw,63px)/1.1 "Oswald",sans-serif;margin:12px 0 25px}
h2{font:500 28px "Oswald",sans-serif;margin:0 0 12px}
.layout{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:clamp(22px,4vw,54px);align-items:start}
.image{margin:0;background:var(--s1);border:1px solid var(--line);border-radius:9px;overflow:hidden}
.image img{width:100%;height:auto;aspect-ratio:6/5;object-fit:contain;display:block}
.image figcaption{font-size:11px;padding:12px;color:var(--muted)}
.image.empty{height:340px;display:grid;place-content:center;text-align:center;color:var(--gold);font:500 40px "Oswald"}
.summary{color:var(--muted);white-space:pre-line;margin:0 0 25px}.hint{font-size:12px;color:var(--muted);margin:4px 0 16px}
.versions{list-style:none;padding:0;margin:0 0 25px}.versions li{display:flex;align-items:center;justify-content:space-between;gap:18px;border-bottom:1px solid var(--line);padding:14px 0}
.versions li span{font-size:13px}.versions a{color:var(--gold);font-size:12px;text-decoration:none;white-space:nowrap}
.btn{display:inline-block;color:#111;background:var(--gold);font-weight:700;text-decoration:none;border-radius:6px;padding:13px 20px;font-size:14px}
.secondary{color:var(--muted);font-size:13px;margin-top:20px}.secondary a{color:var(--gold)}
footer{border-top:1px solid var(--line);color:var(--muted);font-size:12px;padding:23px 0}
@media(max-width:740px){.layout{grid-template-columns:1fr}.versions li{flex-direction:column;align-items:flex-start;gap:5px}.logo{font-size:25px}}
</style></head><body>
<header><div class="wrap"><a class="logo" href="/">BRASAS<sup>&reg;</sup></a><nav><a href="/">Tienda oficial</a><a href="/#/mis-compras">Mis compras</a></nav></div></header>
<main class="wrap"><div class="crumb"><a href="/">Inicio</a> / <a href="/asadores/">Asadores</a> / $name</div>
<div class="kicker">BRASAS &middot; Hecho a mano. Uno a uno.</div><h1>$name</h1>
<div class="layout">$cover_html<section><h2>Conoce este modelo</h2><p class="summary">$full_description</p>
<h2>Medidas y versiones</h2><p class="hint">Para ver precios, stock, entrega y financiacion actualizados, ingresa a la ficha de compra.</p>
<ul class="versions">$versions</ul>
<a class="btn" href="$buy_link">Ver precio y comprar</a>
<p class="secondary">Para una configuracion especial, <a href="$buy_link">consultanos desde la ficha</a>.</p></section></div></main>
<footer><div class="wrap">BRASAS &reg; &middot; Olavarria, Buenos Aires, Argentina.</div></footer>
</body></html>
''')


def render_product(product):
    canonical = SITE + "/asadores/" + product["slug"] + "/"
    title = clean(product["name"] + " | Asadores BRASAS Argentina", 85)
    desc = clean(product["desc"], 155)
    ld = {"@context": "https://schema.org", "@type": "Product", "name": product["name"],
          "description": product["desc"], "brand": {"@type": "Brand", "name": "BRASAS"}, "url": canonical}
    if product["cover"]:
        ld["image"] = [product["cover"]]
    image = ('<figure class="image"><img src="%s" alt="%s" width="900" height="750" fetchpriority="high">'
             '<figcaption>Foto del catalogo BRASAS. La variante elegida puede tener diferencias.</figcaption></figure>' %
             (esc(product["cover"]), esc(product["name"]))) if product["cover"] else '<div class="image empty">BRASAS &reg;</div>'
    rows = []
    for var in product["variants"]:
        label = clean(" - ".join(x for x in [var.get("medida"), var.get("armado")] if x), 160) or str(var.get("tag", ""))
        rows.append('<li><span>%s</span><a href="%s">Ver precio y comprar</a></li>' % (esc(label), esc(buy_url(product, var))))
    return PRODUCT_TEMPLATE.substitute(title=esc(title), description=esc(desc), canonical=esc(canonical),
        og_image=('<meta property="og:image" content="%s">' % esc(product["cover"])) if product["cover"] else "",
        structured_data=json.dumps(ld, ensure_ascii=True).replace("<", "\\u003c"), name=esc(product["name"]),
        full_description=esc(product["desc"]), cover_html=image, versions="\n".join(rows),
        buy_link=esc(buy_url(product)))


def render_category(products):
    rows = "\n".join('<li><a href="/asadores/%s/">%s</a></li>' % (p["slug"], esc(p["name"])) for p in products)
    return ('''<!doctype html><html lang="es-AR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Asadores artesanales | BRASAS Argentina</title><meta name="description" content="Explora los asadores y modelos BRASAS. Disenos propios y fabricacion argentina."><link rel="canonical" href="https://brasasargentina.com/asadores/"><style>body{font:16px/1.6 Arial;background:#0b0b0a;color:#ece7dc;max-width:900px;padding:30px;margin:auto}a{color:#e4bc6e}li{padding:13px;border-bottom:1px solid #38332a}</style></head><body><a href="/">BRASAS &reg; - Tienda oficial</a><h1>Asadores BRASAS</h1><p>Conoce modelos y variantes. Los precios vigentes estan en la tienda oficial.</p><ul>''' + rows + '</ul></body></html>')


def generate(catalog, root, limit):
    if not isinstance(catalog, dict) or catalog.get("ok") is not True or not isinstance(catalog.get("grupos"), list):
        raise ValueError("El servidor no devolvio un catalogo publico valido")
    products = [p for raw in catalog["grupos"] if isinstance(raw, dict) if (p := product_data(raw))]
    if not products:
        raise ValueError("No hay productos listos para generar")
    names = [p["slug"] for p in products]
    if len(set(names)) != len(names):
        raise ValueError("Dos productos tienen el mismo nombre SEO: corregir antes de publicar")
    chosen = products[:limit] if limit > 0 else products
    asadores = root / "asadores"
    asadores.mkdir(parents=True, exist_ok=True)
    for p in chosen:
        target = asadores / p["slug"]
        target.mkdir(exist_ok=True)
        (target / "index.html").write_text(render_product(p), encoding="utf-8")
    (asadores / "index.html").write_text(render_category(chosen), encoding="utf-8")
    urls = [SITE + "/", SITE + "/asadores/"] + [SITE + "/asadores/" + p["slug"] + "/" for p in chosen]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join('  <url><loc>%s</loc></url>\n' % esc(u) for u in urls) + '</urlset>\n'
    (root / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    return [p["slug"] for p in chosen]


def load_live(root):
    source = (root / "index.html").read_text(encoding="utf-8")
    match = re.search(r'appsScript:\s*"(https://script\.google\.com/macros/s/[^\"]+/exec)"', source)
    if not match:
        raise ValueError("No se encontro el Apps Script del sitio oficial")
    url = match.group(1) + "?accion=catalogo"
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "BRASAS-SEO-Generator/1.0"})
    with urllib.request.urlopen(req, timeout=35) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--catalog", help="Archivo JSON publicamente descargado del catalogo")
    group.add_argument("--live", action="store_true", help="Leer solo el catalogo publico desde Apps Script")
    parser.add_argument("--limit", type=int, default=1, help="1 modelo piloto; 0 para todos")
    parser.add_argument("--root", default=".", help="Raiz de web publica")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    catalog = load_live(root) if args.live else json.loads(Path(args.catalog).read_text(encoding="utf-8"))
    urls = generate(catalog, root, args.limit)
    print("Modelos SEO generados:", ", ".join(urls))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        sys.exit("No se generaron paginas SEO: " + str(e))
