import json
import os
import urllib.request
import urllib.parse
from decimal import Decimal
import psycopg

BASE = "https://downloads.s3.cardmarket.com/productCatalog/"

MAX_ALERTS = 10
PRICE_DROP = Decimal("0.95")

COMMISSION = Decimal("0.05")
SHIPPING = Decimal("5")
OTHER_COSTS = Decimal("2")
RESALE_FACTOR = Decimal("0.90")
MIN_PROFIT = Decimal("20")
MIN_ROI = Decimal("25")

HISTORY_LIMIT = 5000
HISTORY_DAYS = 90

def fetch(path, key):
    request = urllib.request.Request(
        BASE + path,
        headers={"User-Agent": "PokeDealScanner/0.10"}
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

            # HISTORIQUE DES PRIX

            cur.execute("""
                DELETE FROM public.cardmarket_price_history
                WHERE snapshot_date <=
                      CURRENT_DATE - %s
            """, (HISTORY_DAYS,))

            deleted_history = cur.rowcount

            cur.execute("""
                INSERT INTO public.cardmarket_price_history
                (id_product, snapshot_date,
                 low_price, avg_price, trend_price,
                 avg1, avg7, avg30, recorded_at)

                SELECT id_product, CURRENT_DATE,
                       low_price, avg_price, trend_price,
                       avg1, avg7, avg30, NOW()

                FROM public.cardmarket_prices

                WHERE updated_at = NOW()
                AND avg30 >= 20
                AND low_price > 0

                ORDER BY
                    CASE WHEN EXISTS (
                        SELECT 1
                        FROM public.cardmarket_price_history h
                        WHERE h.id_product =
                              cardmarket_prices.id_product
                        AND h.snapshot_date = CURRENT_DATE
                    ) THEN 0 ELSE 1 END,
                    CASE WHEN EXISTS (
                        SELECT 1
                        FROM public.cardmarket_alerts a
                        WHERE a.id_product =
                              cardmarket_prices.id_product
                    ) THEN 0 ELSE 1 END,
                    avg30 DESC,
                    id_product

                LIMIT %s

                ON CONFLICT
                (id_product, snapshot_date)
                DO UPDATE SET
                    low_price = EXCLUDED.low_price,
                    avg_price = EXCLUDED.avg_price,
                    trend_price = EXCLUDED.trend_price,
                    avg1 = EXCLUDED.avg1,
                    avg7 = EXCLUDED.avg7,
                    avg30 = EXCLUDED.avg30,
                    recorded_at = NOW()
            """, (HISTORY_LIMIT,))

            history_saved = cur.rowcount

            cur.execute("""
                SELECT COUNT(*)
                FROM public.cardmarket_price_history
            """)

            history_total = cur.fetchone()[0]

            # RECHERCHE DES OPPORTUNITES

            cur.execute("""
                SELECT p.id_product,
                       p.name,
                       p.product_type,
                       c.low_price,
                       c.avg30,
                       ROUND(
                           (1-c.low_price/NULLIF(c.avg30,0))*100,2
                       )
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
            """)

            raw_deals = cur.fetchall()

            deals = []

            for pid, name, kind, low, avg, discount in raw_deals:

                resale = avg * RESALE_FACTOR
                commission = resale * COMMISSION
                total_cost = low + SHIPPING + OTHER_COSTS

                profit = resale - commission - total_cost
                roi = profit / total_cost * 100

                if profit < MIN_PROFIT:
                    continue

                if roi < MIN_ROI:
                    continue

                deals.append((
                    pid, name, kind, low, avg,
                    discount, resale, commission,
                    total_cost, profit, roi
                ))

            deals.sort(
                key=lambda deal: deal[9],
                reverse=True
            )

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

                pid = deal[0]
                low = deal[3]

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

                (
                    pid, name, kind, low, avg,
                    discount, resale, commission,
                    total_cost, profit, roi
                ) = deal

                category = (
                    "Carte" if kind == "card" else "Scelle"
                )

                link = (
                    "https://www.cardmarket.com/fr/Pokemon/"
                    f"Products?idProduct={pid}"
                )

                if kind == "card":
                    quality = (
                        "🌍 Langues souhaitees : "
                        "FR / EN / JP / CN / KR\n"
                        "💎 Etats souhaites : EX / NM / M\n"
                    )
                else:
                    quality = (
                        "🌍 Langues souhaitees : "
                        "FR / EN / JP / CN / KR\n"
                        "📦 Neuf, scelle et non endommage\n"
                    )

                message = (
                    "🚨 POKEDEAL SCANNER V0.10\n\n"
                    f"🔥 {reason}\n\n"
                    f"📦 {name}\n"
                    f"Type : {category}\n"
                    f"Reference : {pid}\n\n"
                    f"💰 Prix bas : {low:.2f} €\n"
                    f"📊 Moyenne 30j : {avg:.2f} €\n"
                    f"📉 Reduction : {discount:.1f} %\n\n"
                    f"🛒 Cout total estime : {total_cost:.2f} €\n"
                    f"🏷 Revente estimee : {resale:.2f} €\n"
                    f"💳 Commission : {commission:.2f} €\n\n"
                    f"💶 Benefice net estime : {profit:.2f} €\n"
                    f"📈 Rentabilite estimee : {roi:.1f} %\n\n"
                    "⚠️ A VERIFIER MANUELLEMENT\n"
                    f"{quality}"
                    "Prix, stock, langue, etat et frais reels.\n"
                    "Estimation avant fiscalite.\n\n"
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
            rejected = len(raw_deals) - len(deals)

            print("Cartes importees :", len(cards))
            print("Scelles importes :", len(sealed))
            print("Prix importes :", len(prices))
            print("Historique enregistre :", history_saved)
            print("Historique total :", history_total)
            print("Anciens releves supprimes :", deleted_history)
            print("Opportunites brutes :", len(raw_deals))
            print("Opportunites retenues :", len(deals))
            print("Doublons evites :", ignored)
            print("Alertes envoyees :", sent)
            print("Alertes en attente :", waiting)

            telegram(
                "✅ POKEDEAL SCANNER V0.10\n\n"
                f"Cartes : {len(cards)}\n"
                f"Scelles : {len(sealed)}\n"
                f"Prix : {len(prices)}\n\n"
                "📚 HISTORIQUE DES PRIX\n"
                f"Releves du scan : {history_saved}\n"
                f"Total historique : {history_total}\n"
                f"Conservation : {HISTORY_DAYS} jours\n\n"
                f"🔎 Opportunites brutes : {len(raw_deals)}\n"
                f"❌ Rentabilite insuffisante : {rejected}\n"
                f"💎 Opportunites retenues : {len(deals)}\n"
                f"🚨 Alertes envoyees : {sent}\n"
                f"🛡 Doublons evites : {ignored}\n"
                f"⏳ Alertes en attente : {waiting}\n\n"
                "Langues et etats non verifies automatiquement."
            )

if __name__ == "__main__":
    main()
