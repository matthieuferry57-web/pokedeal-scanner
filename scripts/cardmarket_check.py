import json
import os
import uuid
import urllib.request
import urllib.parse
import urllib.error
import psycopg

BASE = "https://downloads.s3.cardmarket.com/productCatalog/"
IMAGES = "https://product-images.s3.cardmarket.com/51/"

def fetch(path, key):
    request = urllib.request.Request(
        BASE + path,
        headers={"User-Agent": "PokeDealScanner/0.7"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.load(response)
    rows = data[key]
    if not isinstance(rows, list) or not rows:
        raise ValueError("Donnees invalides")
    return rows

def telegram(message, photo=None):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]

    if photo:
        try:
            request = urllib.request.Request(
                photo,
                headers={"User-Agent": "PokeDealScanner/0.7"}
            )

            with urllib.request.urlopen(
                request, timeout=20
            ) as response:
                image = response.read(10 * 1024 * 1024 + 1)

            if len(image) > 10 * 1024 * 1024:
                raise ValueError("Image trop volumineuse")

            if not image.startswith(b"\xff\xd8"):
                raise ValueError("Image JPEG invalide")

            boundary = uuid.uuid4().hex
            body = bytearray()

            for key, value in {
                "chat_id": chat_id,
                "caption": message
            }.items():
                body.extend(
                    (
                        f"--{boundary}\r\n"
                        f'Content-Disposition: form-data; name="{key}"\r\n\r\n'
                        f"{value}\r\n"
                    ).encode("utf-8")
                )

            body.extend(
                (
                    f"--{boundary}\r\n"
                    'Content-Disposition: form-data; '
                    'name="photo"; filename="pokemon.jpg"\r\n'
                    "Content-Type: image/jpeg\r\n\r\n"
                ).encode()
            )

            body.extend(image)
            body.extend(
                f"\r\n--{boundary}--\r\n".encode()
            )

            url = f"https://api.telegram.org/bot{token}/sendPhoto"

            request = urllib.request.Request(
                url,
                data=bytes(body),
                headers={
                    "Content-Type":
                    f"multipart/form-data; boundary={boundary}"
                }
            )

            with urllib.request.urlopen(
                request, timeout=40
            ) as response:
                result = json.load(response)

            if result.get("ok"):
                print("OK - Photo envoyee")
                return

            print("Telegram refuse la photo")

        except urllib.error.HTTPError as error:
            print("Erreur photo HTTP :", error.code)

        except Exception as error:
            print("Erreur photo :", type(error).__name__)

        print("Photo indisponible - envoi texte")

    data = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": message,
        "disable_web_page_preview": "true"
    }).encode()

    url = f"https://api.telegram.org/bot{token}/sendMessage"

    try:
        with urllib.request.urlopen(
            url, data=data, timeout=30
        ) as response:
            result = json.load(response)

        if not result.get("ok"):
            raise ValueError("Telegram refuse")

    except Exception:
        raise RuntimeError(
            "Echec envoi Telegram"
        ) from None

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
                    VALUES (%s,%s,%s,%s,NOW())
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

            cur.execute("""
                SELECT p.id_product,
                       p.name,
                       p.product_type,
                       p.id_expansion,
                       c.low_price,
                       c.avg30,
                       ROUND(
                           (1-c.low_price/NULLIF(c.avg30,0))*100,2
                       ),
                       ROUND(c.avg30-c.low_price,2)
                FROM public.cardmarket_products p
                JOIN public.cardmarket_prices c
                ON p.id_product = c.id_product
                WHERE c.low_price BETWEEN 5 AND 150
                AND c.avg30 >= 20
                AND c.low_price BETWEEN c.avg30*0.40
                                    AND c.avg30*0.70
                AND c.avg30-c.low_price >= 10
                AND c.avg7 >= c.avg30*0.80
                AND c.updated_at >= NOW() - INTERVAL '1 hour'
                ORDER BY c.avg30-c.low_price DESC
                LIMIT 10
            """)

            deals = cur.fetchall()

    print("OK - Cartes importees :", len(cards))
    print("OK - Scelles importes :", len(sealed))
    print("OK - Prix importes :", len(prices))
    print("Opportunites retenues :", len(deals))

    telegram(
        "✅ POKEDEAL SCANNER V0.7\n\n"
        f"Cartes : {len(cards)}\n"
        f"Scelles : {len(sealed)}\n"
        f"Prix : {len(prices)}\n"
        f"Opportunites retenues : {len(deals)}"
    )

    for pid, name, kind, expansion, low, avg, discount, gap in deals:

        category = "Carte" if kind == "card" else "Scelle"

        link = (
            "https://www.cardmarket.com/fr/Pokemon/"
            f"Products?idProduct={pid}"
        )

        photo = None

        if expansion and kind == "card":
            photo = (
                f"{IMAGES}{expansion}/"
                f"{pid}/{pid}.jpg"
            )

        message = (
            "🚨 POKEDEAL SCANNER\n\n"
            f"📦 {name}\n"
            f"Type : {category}\n"
            f"Reference : {pid}\n\n"
            f"💰 Prix bas : {low:.2f} €\n"
            f"📊 Moyenne 30j : {avg:.2f} €\n"
            f"📉 Reduction : {discount:.1f} %\n"
            f"💶 Ecart brut : {gap:.2f} €\n\n"
            "Verifier etat, langue, stock et frais.\n\n"
            f"🔗 {link}"
        )

        telegram(message, photo)

    print("OK - Notifications Telegram envoyees")

if __name__ == "__main__":
    main()
