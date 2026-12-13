import json
import sys
import urllib.request

SOURCES = {
    "Prix Pokemon": "https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_6.json",
    "Cartes Pokemon": "https://downloads.s3.cardmarket.com/productCatalog/productList/products_singles_6.json",
    "Produits scelles Pokemon": "https://downloads.s3.cardmarket.com/productCatalog/productList/products_nonsingles_6.json",
}

MAX_BYTES = 90 * 1024 * 1024


def fetch_json(url):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "PokeDealScanner/0.2"}
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("Fichier trop volumineux")
        return json.loads(data.decode("utf-8"))


def main():
    failed = False

    for name, url in SOURCES.items():
        try:
            data = fetch_json(url)
            key = "priceGuides" if name == "Prix Pokemon" else "products"
            rows = data.get(key)

            if not isinstance(rows, list) or not rows:
                raise ValueError("Donnees invalides")

            print(f"OK - {name}: {len(rows)} produits")
            print(f"Date: {data.get('createdAt', 'inconnue')}")

        except Exception as error:
            print(f"ERREUR - {name}: {error}")
            failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
