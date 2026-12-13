import os, sqlite3
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests

DB_PATH = os.getenv("DB_PATH", "pokedeal.db")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

app = FastAPI(title="PokéDeal Scanner")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            kind TEXT DEFAULT 'Carte', language TEXT DEFAULT 'Français',
            condition TEXT DEFAULT 'Near Mint', target_price REAL NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS observations (
            id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL,
            platform TEXT NOT NULL, price REAL NOT NULL, shipping REAL DEFAULT 0,
            url TEXT DEFAULT '', created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
init_db()

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def home():
    return FileResponse("static/index.html")

class ProductIn(BaseModel):
    name: str
    kind: str = "Carte"
    language: str = "Français"
    condition: str = "Near Mint"
    target_price: float

class ObservationIn(BaseModel):
    product_id: int
    platform: str
    price: float
    shipping: float = 0
    url: str = ""

@app.get("/api/products")
def products():
    with db() as c:
        rows = c.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

@app.post("/api/products")
def add_product(p: ProductIn):
    if p.target_price <= 0: raise HTTPException(400, "Le prix cible doit être positif.")
    with db() as c:
        cur = c.execute("INSERT INTO products(name,kind,language,condition,target_price) VALUES(?,?,?,?,?)",
            (p.name, p.kind, p.language, p.condition, p.target_price))
        return {"id": cur.lastrowid}

@app.delete("/api/products/{product_id}")
def delete_product(product_id: int):
    with db() as c:
        c.execute("DELETE FROM observations WHERE product_id=?", (product_id,))
        c.execute("DELETE FROM products WHERE id=?", (product_id,))
    return {"ok": True}

@app.get("/api/observations/{product_id}")
def observations(product_id: int):
    with db() as c:
        rows = c.execute("SELECT * FROM observations WHERE product_id=? ORDER BY id DESC", (product_id,)).fetchall()
        return [dict(r) for r in rows]

def telegram(message):
    if not BOT_TOKEN or not CHAT_ID:
        return False
    response = requests.post(
        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": message}, timeout=15)
    response.raise_for_status()
    return True

@app.post("/api/telegram/test")
def telegram_test():
    if not BOT_TOKEN or not CHAT_ID:
        raise HTTPException(400, "Variables TELEGRAM_BOT_TOKEN et TELEGRAM_CHAT_ID non configurées.")
    try:
        telegram("✅ PokéDeal Scanner : connexion Telegram réussie !")
        return {"ok": True}
    except Exception as e:
        raise HTTPException(502, f"Erreur Telegram : {e}")

@app.post("/api/observations")
def add_observation(o: ObservationIn):
    if o.price < 0 or o.shipping < 0: raise HTTPException(400, "Prix invalide.")
    with db() as c:
        p = c.execute("SELECT * FROM products WHERE id=?", (o.product_id,)).fetchone()
        if not p: raise HTTPException(404, "Produit introuvable.")
        c.execute("INSERT INTO observations(product_id,platform,price,shipping,url) VALUES(?,?,?,?,?)",
                  (o.product_id,o.platform,o.price,o.shipping,o.url))
    total = o.price + o.shipping
    alerted = False
    if total <= p["target_price"] and BOT_TOKEN and CHAT_ID:
        msg = (f"🔥 BONNE AFFAIRE — PokéDeal Scanner\n{p['name']}\n{o.platform} : "
               f"{o.price:.2f} € + {o.shipping:.2f} € livraison\nTotal : {total:.2f} € "
               f"(seuil : {p['target_price']:.2f} €)\n{o.url}")
        try:
            alerted = telegram(msg)
        except Exception:
            pass
    return {"ok": True, "total": total, "alerted": alerted}
