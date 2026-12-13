import json
import os
import urllib.request
import psycopg

BASE = "https://downloads.s3.cardmarket.com/productCatalog/"

def fetch(path, key):
    request = urllib.request.Request(
        BASE + path,
        headers={"User-Agent": "PokeDealScanner/0.3"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.load(response)
    rows = data[key]
    if not isinstance(rows, list) or not rows:
        raise ValueError("Donnees invalides")
    return rows

def main():
    cards = fetch(
        "productList/products_singles_6.json",
        "products"
    )
    sealed = fetch(
        "productList/products_nonsingles_6.json",
        "products"
    )
    prices = fetch(
        "priceGuide/price_guide_6.json",
        "priceGuides"
    )

    with psycopg.connect(
        host=os.environ["DB_HOST"],
        port=os.environ["DB_PORT"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        sslmode="require"
    ) as conn:
        with conn.cursor() as cur:
            for rows, kind in [
                (cards, "card"),
                (sealed, "sealed")
            ]:
                cur.executemany("""
                    INSERT INTO public.cardmarket_products
                    (id_product, name, product_type,
                     id_expansion, updated_at)
                    VALUES (%s, %s, %s, %s, NOW())
                    ON CONFLICT (id_product) DO UPDATE SET
                    name = EXCLUDED.name,
                    product_type = EXCLUDED.product_type,
                    id_expansion = EXCLUDED.id_expansion,
                    updated_at = NOW()
                """, [
                    (
                        p["idProduct"],
                        p["name"],
                        kind,
                        p.get("idExpansion")
                    )
                    for p in rows
                ])

            cur.executemany("""
                INSERT INTO public.cardmarket_prices
                (id_product, low_price, avg_price,
                 trend_price, avg1, avg7, avg30,
                 updated_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,NOW())
                ON CONFLICT (id_product) DO UPDATE SET
                low_price = EXCLUDED.low_price,
                avg_price = EXCLUDED.avg_price,
                trend_price = EXCLUDED.trend_price,
                avg1 = EXCLUDED.avg1,
                avg7 = EXCLUDED.avg7,
                avg30 = EXCLUDED.avg30,
                updated_at = NOW()
            """, [
                (
                    p["idProduct"],
                    p.get("low"),
                    p.get("avg"),
                    p.get("trend"),
                    p.get("avg1"),
                    p.get("avg7"),
                    p.get("avg30")
                )
                for p in prices
            ])

    print("OK - Cartes importees :", len(cards))
    print("OK - Scelles importes :", len(sealed))
    print("OK - Prix importes :", len(prices))

if __name__ == "__main__":
    main()
