import tempfile
import unittest
from pathlib import Path
from scripts.generar_seo import generate, product_data, slug, render_product

EXAMPLE = {
    "ok": True,
    "grupos": [{
        "id": "C5070",
        "nombre": "Asador Cruz 50x70",
        "descripcion": "Diseno propio en acero & acabado artesanal.",
        "variantes": [
            {"tag": "C5070A", "medida": "50x70", "armado": "150x70", "transferencia": 500000},
            {"tag": "C5070B", "medida": "60x80", "transferencia": 630000}
        ],
        "fotos": []
    }]
}

class SeoTests(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(slug("Asador a la Cruz 50x70"), "asador-a-la-cruz-50x70")

    def test_render_uses_escaped_content_and_live_buy_link(self):
        page = render_product(product_data(EXAMPLE["grupos"][0]))
        self.assertIn('rel="canonical" href="https://brasasargentina.com/asadores/asador-cruz-50x70/"', page)
        self.assertIn("acero &amp; acabado", page)
        self.assertIn('/#/p/asador-cruz-50x70/50x70', page)
        self.assertIn('application/ld+json', page)
        self.assertNotIn('500000', page)  # Precio siempre de Sheets al comprar

    def test_generate_and_sitemap(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = generate(EXAMPLE, Path(tmp), 1)
            self.assertEqual(paths, ["asador-cruz-50x70"])
            self.assertTrue((Path(tmp)/"asadores"/"asador-cruz-50x70"/"index.html").exists())
            xml = (Path(tmp)/"sitemap.xml").read_text()
            self.assertIn("asadores/asador-cruz-50x70/", xml)

    def test_invalid_catalog_does_not_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                generate({"ok":False}, Path(tmp), 1)
            self.assertFalse((Path(tmp)/"sitemap.xml").exists())

    def test_private_test_products_excluded(self):
        self.assertIsNone(product_data({"nombre":"Prueba","variantes":[{"tag":"PRUEBA-A","transferencia":999}]}))

if __name__ == "__main__":
    unittest.main()
