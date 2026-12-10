import os, json, hmac, hashlib, time, sqlite3
from urllib.parse import parse_qsl
from fastapi import FastAPI, HTTPException, Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DB_PATH = os.getenv("DB_PATH", "market.db")
app = FastAPI(title="Game Market API")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users (
            telegram_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, created_at INTEGER)""")
        con.execute("""CREATE TABLE IF NOT EXISTS listings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER NOT NULL,
            game TEXT NOT NULL, title TEXT NOT NULL, description TEXT DEFAULT '',
            price REAL NOT NULL, status TEXT DEFAULT 'active', created_at INTEGER)""")
        con.execute("""CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id INTEGER NOT NULL,
            buyer_id INTEGER NOT NULL, seller_id INTEGER NOT NULL,
            price REAL NOT NULL, status TEXT DEFAULT 'created', created_at INTEGER)""")

@app.on_event("startup")
def startup():
    init_db()

def verify_init_data(init_data: str):
    if not BOT_TOKEN:
        raise HTTPException(503, "BOT_TOKEN is not configured")
    try:
        pairs = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = pairs.pop("hash")
        auth_date = int(pairs.get("auth_date", "0"))
        if time.time() - auth_date > 86400:
            raise ValueError("expired")
        data_check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
        secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        calculated = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(calculated, received_hash):
            raise ValueError("bad hash")
        user = json.loads(pairs["user"])
        return user
    except Exception:
        raise HTTPException(401, "Invalid or expired Telegram session")

def current_user(authorization: str | None):
    if not authorization or not authorization.startswith("tma "):
        raise HTTPException(401, "Open this app from the Telegram bot")
    return verify_init_data(authorization[4:])

class ListingIn(BaseModel):
    game: str
    title: str
    description: str = ""
    price: float

@app.get("/api/listings")
def listings():
    with db() as con:
        rows = con.execute("""SELECT l.*, u.username FROM listings l
            LEFT JOIN users u ON u.telegram_id=l.seller_id
            WHERE l.status='active' ORDER BY l.id DESC LIMIT 100""").fetchall()
        return [dict(r) for r in rows]

@app.post("/api/listings")
def create_listing(data: ListingIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if data.price <= 0 or len(data.title.strip()) < 3 or len(data.game.strip()) < 2:
        raise HTTPException(400, "Check title, game and price")
    with db() as con:
        con.execute("INSERT OR REPLACE INTO users VALUES(?,?,?,?)",
                    (user["id"], user.get("username"), user.get("first_name"), int(time.time())))
        cur = con.execute("""INSERT INTO listings
            (seller_id,game,title,description,price,created_at) VALUES(?,?,?,?,?,?)""",
            (user["id"], data.game.strip(), data.title.strip(),
             data.description.strip(), data.price, int(time.time())))
        return {"id": cur.lastrowid, "status": "active"}

@app.post("/api/orders/{listing_id}")
def create_order(listing_id: int, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as con:
        listing = con.execute("SELECT * FROM listings WHERE id=? AND status='active'",
                              (listing_id,)).fetchone()
        if not listing:
            raise HTTPException(404, "Listing not found")
        if listing["seller_id"] == user["id"]:
            raise HTTPException(400, "You cannot buy your own listing")
        cur = con.execute("""INSERT INTO orders
            (listing_id,buyer_id,seller_id,price,created_at) VALUES(?,?,?,?,?)""",
            (listing_id, user["id"], listing["seller_id"], listing["price"], int(time.time())))
        return {"order_id": cur.lastrowid, "status": "created",
                "notice": "Demo order only: payment is not connected."}

@app.get("/api/me")
def me(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as con:
        con.execute("INSERT OR REPLACE INTO users VALUES(?,?,?,?)",
                    (user["id"], user.get("username"), user.get("first_name"), int(time.time())))
    return {"id": user["id"], "username": user.get("username"),
            "first_name": user.get("first_name")}

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def index():
    return FileResponse("static/index.html")
