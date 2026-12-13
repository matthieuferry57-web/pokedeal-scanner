import json
import os
import urllib.request
import urllib.parse
from decimal import Decimal
import psycopg

BASE = "https://downloads.s3.cardmarket.com/productCatalog/"
MAX_ALERTS = 10
PRICE_DROP = Decimal("0.95")

def fetch(path, key):
    request = urllib.request.Request(
        BASE + path,
        headers={"User-Agent": "PokeDealScanner/0.8"}
    )

    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.load(response)

    rows = data[key]

    if not isinstance(rows, list) or not rows:
        raise ValueError("Donnees invalides")

    return rows

def telegram(message):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]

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

            cur.execute(
                "SELECT pg_try_advisory_lock(8062026)"
            )

            if not cur.fetchone()[0]:
                print("Un autre scan est deja actif")
                return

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
                AND c.updated_at = NOW()
                ORDER BY c.avg30-c.low_price DESC
            """)

            deals = cur.fetchall()

            active_ids = [deal[0] for deal in deals]

            cur.execute("""
                UPDATE public.cardmarket_alerts
                SET active = FALSE
                WHERE active = TRUE
                AND NOT (id_product = ANY(%s::bigint[]))
            """, (active_ids,))

            cur.execute("""
                SELECT id_product,
                       last_alert_price,
                       active
                FROM public.cardmarket_alerts
            """)

            previous = {
                row[0]: (row[1], row[2])
                for row in cur.fetchall()
            }

            conn.commit()

            pending = []
            ignored = 0

            for deal in deals:

                pid, name, kind, low, avg, discount, gap = deal

                old = previous.get(pid)

                if old is None:
                    reason = "Nouvelle opportunite"

                elif not old[1]:
                    reason = "Opportunite de retour"

                elif low <= old[0] * PRICE_DROP:
                    reason = "Nouvelle baisse de prix"

                else:
                    ignored += 1
                    continue

                pending.append((deal, reason))

            sent = 0

            for deal, reason in pending[:MAX_ALERTS]:

                pid, name, kind, low, avg, discount, gap = deal

                category = (
                    "Carte" if kind == "card" else "Scelle"
                )

                link = (
                    "https://www.cardmarket.com/fr/Pokemon/"
                    f"Products?idProduct={pid}"
                )

                message = (
                    "🚨 POKEDEAL SCANNER\n\n"
                    f"🔥 {reason}\n\n"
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

                telegram(message)

                cur.execute("""
                    INSERT INTO public.cardmarket_alerts
                    (id_product,
                     last_alert_price,
                     last_alert_avg30,
                     last_alert_at,
                     first_alert_at,
                     alert_count,
                     active)
                    VALUES (%s,%s,%s,NOW(),NOW(),1,TRUE)
                    ON CONFLICT (id_product) DO UPDATE SET
                    last_alert_price = EXCLUDED.last_alert_price,
                    last_alert_avg30 = EXCLUDED.last_alert_avg30,
                    last_alert_at = NOW(),
                    alert_count =
                        cardmarket_alerts.alert_count + 1,
                    active = TRUE
                """, (pid, low, avg))

                conn.commit()
                sent += 1

            waiting = len(pending) - sent

            print("Cartes importees :", len(cards))
            print("Scelles importes :", len(sealed))
            print("Prix importes :", len(prices))
            print("Opportunites detectees :", len(deals))
            print("Doublons evites :", ignored)
            print("Alertes envoyees :", sent)
            print("Alertes en attente :", waiting)

            telegram(
                "✅ POKEDEAL SCANNER V0.8\n\n"
                f"Cartes : {len(cards)}\n"
                f"Scelles : {len(sealed)}\n"
                f"Prix : {len(prices)}\n\n"
                f"🔎 Opportunites : {len(deals)}\n"
                f"🚨 Alertes envoyees : {sent}\n"
                f"🛡 Doublons evites : {ignored}\n"
                f"⏳ Alertes en attente : {waiting}"
            )

if __name__ == "__main__":
    main()
