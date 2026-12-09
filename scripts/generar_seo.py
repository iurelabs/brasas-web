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


def site_css():
    """Reutiliza los CSS de la portada oficial, sin crear otro tema visual."""
    origin = Path(__file__).resolve().parent.parent / "index.html"
    if not origin.exists():
        raise ValueError("Falta index.html oficial: no se pueden generar paginas sin su estetica")
    original = origin.read_text(encoding="utf-8")
    blocks = re.findall(r"<style(?:\s[^>]*)?>(.*?)</style>", original, re.I | re.S)
    if not blocks or "--or:#e4bc6e" not in blocks[0]:
        raise ValueError("No se pudo extraer el estilo oficial de BRASAS")
    return "\n".join(blocks)


SEO_CSS = """
/* Complementos SOLO para paginas SEO. Variables, header, galeria y ficha salen de index.html */
.seo-main{min-height:72vh}
.seo-dato{font-size:14px;color:var(--tx2);line-height:1.7}
.seo-price-notice{margin:20px 0 22px}
.seo-price-notice .cap{display:block;margin-bottom:8px}
.seo-price-notice p{margin:0;color:var(--tx2);font-size:14px}
.seo-price-notice b{font-weight:600;color:var(--tx)}
.seo-versiones{margin:26px 0}
.seo-versiones .cap{display:block;margin-bottom:12px}
.seo-versiones .vars a{display:inline-flex;flex-direction:column;justify-content:center;
  min-height:46px;padding:8px 16px;border:1px solid var(--ln2);border-radius:var(--r);
  background:var(--s1);font-size:14px;line-height:1.3;text-decoration:none}
.seo-versiones .vars a:hover{border-color:var(--or);background:var(--or-bg)}
.seo-versiones .vars a small{display:block;color:var(--tx3);margin-top:3px;font-size:12px}
.seo-cta{width:100%;margin-top:10px}
.seo-hint{font-size:12px;color:var(--tx3);margin:13px 0}
.seo-gal .tira{overflow:hidden}
.seo-gal .tira img{cursor:default}
.seo-gal .tira>*{width:100%}
.seo-fotoleye{font-size:12px;line-height:1.5;color:var(--tx3);padding:9px 0}
.seo-header-link{font:400 12px/1.3 var(--f2);color:var(--tx2);text-decoration:none}
.seo-header-link:hover{color:var(--or)}
.seo-footer .firma{margin-top:0}
.seo-footer .pie-base{justify-content:space-between;gap:20px}
.seo-footer .pie-base a{color:var(--tx2);text-decoration:none}
.seo-collections{padding:35px 0 70px}
.seo-collections .grid{margin-top:25px}
.seo-card{display:block;text-decoration:none;background:var(--s1);border:1px solid var(--ln);border-radius:var(--r);overflow:hidden}
.seo-card:hover{border-color:var(--or)}
.seo-card img{width:100%;aspect-ratio:1/1;object-fit:contain;background:#fff}
.seo-card .seo-card-content{padding:17px}
.seo-card .seo-card-content h3{font-size:22px;margin:6px 0 8px}
.seo-card .seo-card-content p{font-size:13px;color:var(--tx2)}
.seo-card .seo-card-content span{font-size:13px;color:var(--or)}
.seo-empty{height:180px;display:grid;place-items:center;background:var(--s2);color:var(--or);font:500 23px var(--f1)}
@media(max-width:720px){.seo-header-link{font-size:11px}.seo-fotoleye{padding:9px 2px}}
"""


def seo_header():
    # Clases, logo y grilla de cabecera tomados directamente del index 66 oficial.
    return ('''<header id="hd"><div class="hd-in">
<nav class="nav-d" aria-label="Secciones"><a href="/#tienda">Colección</a><a href="/">Cómo comprar</a><a href="/">Comunidad</a></nav>
<a class="logo" href="/" aria-label="BRASAS inicio"><b>BRASAS<sup>®</sup></b></a>
<div class="hd-acc"><a class="seo-header-link" href="/#/mis-compras">Mi cuenta</a><a class="seo-header-link" href="/#/carrito">Carrito</a></div>
</div></header>''')


def seo_footer():
    return ('''<footer id="pie" class="seo-footer">
<div class="firma" id="taller"><div class="st-oro">★★★★★★</div><p>Si no está perfecto, <span class="brillo">no sale del taller.</span></p></div>
<div class="w"><div class="pie-cols">
<div><h4>Atención</h4><p>Compra directa en la tienda oficial BRASAS®.</p><p><a href="https://wa.me/5492284216738" rel="noopener" target="_blank">Atención personalizada por WhatsApp ↗</a></p></div>
<div><h4>Taller</h4><p>Olavarría · Buenos Aires · Argentina</p></div>
<div><h4>Tienda</h4><p><a href="/">Catálogo completo</a></p><p><a href="/#/legal/garantia">Cambios, devoluciones y garantía</a></p></div>
</div><div class="pie-base"><span>BRASAS® Argentina · Diseño y fabricación</span><span>Hecho a mano. Uno a uno.</span></div></div></footer>''')


PRODUCT_TEMPLATE = Template('''<!doctype html>
<html lang="es-AR"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>$title</title><meta name="description" content="$description">
<link rel="canonical" href="$canonical">
<meta name="theme-color" content="#040608">
<meta property="og:type" content="product"><meta property="og:site_name" content="BRASAS®">
<meta property="og:title" content="$title"><meta property="og:description" content="$description">
<meta property="og:url" content="$canonical">$og_image
<link rel="icon" href="../../favicon-32.png" type="image/png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;700&family=Oswald:wght@400;500;600;700&family=Jost:wght@300;400;500;600&family=Cormorant+Garamond:ital,wght@1,400&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<script type="application/ld+json">$structured_data</script>
<style>$site_css
$extra_css</style></head><body>
$site_header
<main class="seo-main" id="app"><article class="ficha"><div class="w">
<nav class="migas" aria-label="Navegación"><a href="/#tienda">← Todos los productos</a></nav>
<div class="fx"><div class="col-g">$cover_html</div>
<section class="col-i">
<div class="f-tit"><h1 class="notranslate" translate="no">$name</h1></div>
<div class="precio seo-price-notice"><span class="cap">Compra directa de fábrica</span>
<p><b>Precio, financiación, disponibilidad y entrega actualizados</b> en la tienda oficial.</p></div>
<div class="bloque"><span class="cap">Acerca de este modelo</span><p class="seo-dato">$full_description</p></div>
<div class="bloque seo-versiones"><span class="cap">Medidas y configuraciones</span>
<div class="vars">$versions</div></div>
<a class="btn seo-cta" href="$buy_link">Ver precio y comprar</a>
<p class="seo-hint">El precio y las opciones se muestran al elegir la medida. Podés comprar sin registrarte o solicitar asesoramiento.</p>
</section></div>
<div class="sec" style="padding:34px 0"><div class="sec-hd"><div><div class="cap">Explorá BRASAS®</div><h2>Más diseños <span>del taller</span></h2></div></div>
<p class="seo-dato">Conocé otras medidas y modelos en nuestro <a href="/asadores/" style="color:var(--or)">catálogo de asadores</a>.</p></div>
</div></article></main>
$site_footer
</body></html>''')


CATEGORY_TEMPLATE = Template('''<!doctype html><html lang="es-AR"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Asadores artesanales y a la cruz | BRASAS® Argentina</title>
<meta name="description" content="Descubrí los modelos de asadores artesanales BRASAS: distintos diseños, medidas y opciones. Fabricados en Argentina.">
<link rel="canonical" href="https://brasasargentina.com/asadores/">
<link rel="icon" href="../favicon-32.png" type="image/png">
<link href="https://fonts.googleapis.com/css2?family=Archivo:wght@400;500;600;700&family=Oswald:wght@400;500;600;700&family=Jost:wght@300;400;500;600&display=swap" rel="stylesheet">
<style>$site_css
$extra_css</style></head><body>
$site_header<main id="app"><section class="sec seo-collections"><div class="w">
<div class="sec-hd"><div><div class="cap">BRASAS® · COLECCIÓN</div><h1>Elegí tu <span>asador.</span></h1>
<p class="sub">Diseños de nuestro taller. Elegí un modelo para conocer sus medidas; los precios actualizados están en la tienda oficial.</p></div></div>
<div class="grid">$cards</div></div></section></main>
$site_footer</body></html>''')

def render_product(product):
    canonical = SITE + "/asadores/" + product["slug"] + "/"
    title = clean("Asador artesanal " + product["name"] + " | BRASAS® Argentina", 85)
    desc = clean(product["desc"], 155)
    ld = {"@context": "https://schema.org", "@type": "Product", "name": product["name"],
          "description": product["desc"], "brand": {"@type": "Brand", "name": "BRASAS"}, "url": canonical}
    if product["cover"]:
        ld["image"] = [product["cover"]]
    if product["cover"]:
        image = ('<div class="gal seo-gal"><div class="tira"><div>'
                 '<img src="%s" alt="%s" width="900" height="900" fetchpriority="high" decoding="async">'
                 '</div></div></div><p class="seo-fotoleye">Foto real del catálogo BRASAS. '
                 'La configuración elegida puede presentar diferencias.</p>' %
                 (esc(product["cover"]), esc(product["name"])))
    else:
        image = '<div class="gal seo-gal" style="background:var(--s1);height:320px;display:grid;place-items:center"><div style="font:500 34px var(--f1);color:var(--or)">BRASAS®</div></div>'
    links = []
    for v in product["variants"]:
        label = clean(" · ".join(x for x in [v.get("medida"), v.get("armado")] if x), 150) or str(v.get("tag",""))
        links.append('<a href="%s">%s<small>Ver precio y detalles</small></a>' %
                     (esc(buy_url(product, v)), esc(label)))
    return PRODUCT_TEMPLATE.substitute(
        title=esc(title), description=esc(desc), canonical=esc(canonical),
        og_image=('<meta property="og:image" content="%s">' % esc(product["cover"])) if product["cover"] else "",
        structured_data=json.dumps(ld, ensure_ascii=True).replace("<", "\\u003c"),
        name=esc(product["name"]), full_description=esc(product["desc"]),
        cover_html=image, versions="\n".join(links), buy_link=esc(buy_url(product)),
        site_css=site_css(), extra_css=SEO_CSS,
        site_header=seo_header(), site_footer=seo_footer())


def render_category(products):
    cards = []
    for product in products:
        url = "/asadores/" + product["slug"] + "/"
        figure = ('<img src="%s" alt="%s" loading="lazy" width="400" height="400">' %
                  (esc(product["cover"]),esc(product["name"]))) if product["cover"] else '<div class="seo-empty">BRASAS®</div>'
        cards.append('<a class="seo-card" href="%s">%s<div class="seo-card-content"><div class="cap">BRASAS® · ASADORES</div>'
                     '<h3>%s</h3><p>%s</p><span>Conocer modelo ↗</span></div></a>' %
                     (esc(url),figure,esc(product["name"]),esc(clean(product["desc"],125))))
    return CATEGORY_TEMPLATE.substitute(site_css=site_css(),extra_css=SEO_CSS,site_header=seo_header(),
                                        site_footer=seo_footer(),cards="\n".join(cards))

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
