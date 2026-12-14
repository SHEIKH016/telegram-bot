import asyncio
import os
import re
import sqlite3

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, KeyboardButton, Message, ReplyKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

TOKEN = os.getenv("BOT_TOKEN", "9241316498:AAFOzfODkedBWry2VKs_i7rc6MtHRSpibdA")
OWNER_ID = 8626929821   # bot egasining ID raqami

db = sqlite3.connect("kinolar.db")
db.create_function("kichik", 1, lambda s: (s or "").casefold())
db.execute("CREATE TABLE IF NOT EXISTS kino (kod TEXT PRIMARY KEY, file_id TEXT, nom TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY)")
# eski bazaga yangi ustunlarni qo'shish
ustunlar = [r[1] for r in db.execute("PRAGMA table_info(kino)")]
if "janr" not in ustunlar:
    db.execute("ALTER TABLE kino ADD COLUMN janr TEXT DEFAULT 'Boshqa'")
if "soni" not in ustunlar:
    db.execute("ALTER TABLE kino ADD COLUMN soni INTEGER DEFAULT 0")
if "ban" not in [r[1] for r in db.execute("PRAGMA table_info(users)")]:
    db.execute("ALTER TABLE users ADD COLUMN ban INTEGER DEFAULT 0")
db.execute("CREATE TABLE IF NOT EXISTS admins (id INTEGER PRIMARY KEY)")
db.execute("CREATE TABLE IF NOT EXISTS kanal (nom TEXT PRIMARY KEY)")
db.execute("CREATE TABLE IF NOT EXISTS havola (nom TEXT PRIMARY KEY, soni INTEGER DEFAULT 0)")
db.execute("CREATE TABLE IF NOT EXISTS matnlar (kalit TEXT PRIMARY KEY, matn TEXT)")
db.commit()

dp = Dispatcher()
STANDART = {
    "start": "Salom! Kino kodi yoki nomini yuboring.\n/top - TOP kinolar\n/janr - janrlar",
    "obuna": "Avval kanallarga obuna bo'ling.",
}


def adminmi(user_id):
    return user_id == OWNER_ID or bool(
        db.execute("SELECT 1 FROM admins WHERE id = ?", (user_id,)).fetchone())


def matn_ol(kalit):
    r = db.execute("SELECT matn FROM matnlar WHERE kalit = ?", (kalit,)).fetchone()
    return r[0] if r else STANDART[kalit]


def kanallar():
    return [r[0] for r in db.execute("SELECT nom FROM kanal")]


admin = F.from_user.id.func(adminmi)


def saqla_user(user_id):
    with db:
        db.execute("INSERT OR IGNORE INTO users (id) VALUES (?)", (user_id,))


async def obuna(bot, user_id):
    for kanal in kanallar():
        try:
            a = await bot.get_chat_member(kanal, user_id)
            if a.status not in ("creator", "administrator", "member"):
                return False
        except Exception as e:
            print("Obunani tekshirib bo'lmadi:", kanal, e)
            return False
    return True


async def obuna_sora(message):
    kb = InlineKeyboardBuilder()
    for kanal in kanallar():
        kb.button(text=kanal, url=f"https://t.me/{kanal[1:]}")
    kb.button(text="Tekshirish", callback_data="tekshir")
    kb.adjust(1)
    await message.answer(matn_ol("obuna"), reply_markup=kb.as_markup())


def royxat(qatorlar):
    kb = InlineKeyboardBuilder()
    for kod, nom in qatorlar:
        kb.button(text=f"{nom} ({kod})", callback_data=f"k:{kod}")
    kb.adjust(1)
    return kb.as_markup()


async def kino_yubor(message, kod):
    k = db.execute("SELECT file_id, nom FROM kino WHERE kod = ?", (kod,)).fetchone()
    if not k:
        return False
    await message.answer_video(k[0], caption=f"{k[1]}\nKod: {kod}")
    with db:
        db.execute("UPDATE kino SET soni = soni + 1 WHERE kod = ?", (kod,))
    return True


class Kutish(StatesGroup):
    qiymat = State()


TUGMALAR = ["📊 Statistika", "✉️ Xabarlar", "📢 Kanallar", "👨‍💼 Adminlar",
            "👤 Foydalanuvchilar", "🎬 Kinolar", "📣 Reklama", "👥 Havolalar"]
PANEL = ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
    [KeyboardButton(text=t) for t in TUGMALAR[i:i + 2]] for i in range(0, 8, 2)])

SOROV = {
    "start": "Yangi start matnini yuboring.",
    "obuna": "Yangi obuna matnini yuboring.",
    "kanal+": "Kanal username'ini yuboring (@kanal). Bot u yerda admin bo'lsin.",
    "kanal-": "O'chiriladigan kanal username'ini yuboring.",
    "admin+": "Yangi admin ID raqamini yuboring.",
    "admin-": "O'chiriladigan admin ID raqamini yuboring.",
    "ban": "Bloklanadigan foydalanuvchi ID raqamini yuboring.",
    "unban": "Blokdan chiqariladigan ID raqamini yuboring.",
    "kino-": "O'chiriladigan kino kodini yuboring.",
    "reklama": "Reklama xabarini yuboring (matn, rasm yoki video).",
    "havola+": "Havola nomini yuboring (lotin harf va raqam).",
    "havola-": "O'chiriladigan havola nomini yuboring.",
}


def amallar(*juft):
    kb = InlineKeyboardBuilder()
    for text, amal in juft:
        kb.button(text=text, callback_data=f"a:{amal}")
    kb.adjust(2)
    return kb.as_markup()


def bitta(sql):
    return db.execute(sql).fetchone()[0]


@dp.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    uid = message.from_user.id
    yangi = not db.execute("SELECT 1 FROM users WHERE id = ?", (uid,)).fetchone()
    saqla_user(uid)
    qism = message.text.split()
    if yangi and len(qism) > 1:
        with db:
            db.execute("UPDATE havola SET soni = soni + 1 WHERE nom = ?", (qism[1],))
    await message.answer(matn_ol("start"))


@dp.message(Command("admin"), admin)
async def admin_panel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Admin panel", reply_markup=PANEL)


@dp.message(F.text.in_(TUGMALAR), admin)
async def panel_tugma(message: Message, state: FSMContext):
    await state.clear()
    i = TUGMALAR.index(message.text)
    kb = None
    if i == 0:
        t = (f"Foydalanuvchilar: {bitta('SELECT COUNT(*) FROM users')}\n"
             f"Kinolar: {bitta('SELECT COUNT(*) FROM kino')}\n"
             f"Ko'rishlar: {bitta('SELECT COALESCE(SUM(soni), 0) FROM kino')}")
    elif i == 1:
        t = f"Start matni:\n{matn_ol('start')[:1500]}\n\nObuna matni:\n{matn_ol('obuna')[:1500]}"
        kb = amallar(("Start matni", "start"), ("Obuna matni", "obuna"))
    elif i == 2:
        t = "Majburiy kanallar:\n" + ("\n".join(kanallar()) or "yo'q")
        kb = amallar(("Qo'shish", "kanal+"), ("O'chirish", "kanal-"))
    elif i == 3:
        t = "Adminlar:\n" + "\n".join(
            [f"{OWNER_ID} (ega)"] + [str(r[0]) for r in db.execute("SELECT id FROM admins")])
        kb = amallar(("Qo'shish", "admin+"), ("O'chirish", "admin-"))
    elif i == 4:
        t = (f"Jami: {bitta('SELECT COUNT(*) FROM users')}\n"
             f"Bloklangan: {bitta('SELECT COUNT(*) FROM users WHERE ban = 1')}")
        kb = amallar(("Bloklash", "ban"), ("Blokdan chiqarish", "unban"))
    elif i == 5:
        q = db.execute("SELECT kod, nom FROM kino ORDER BY CAST(kod AS INTEGER) DESC LIMIT 30")
        t = ("Oxirgi kinolar:\n" + "\n".join(f"{k} - {n[:80]}" for k, n in q) +
             "\n\nQo'shish: videoni 'Nomi | Janr' izohi bilan yuboring.")
        kb = amallar(("O'chirish", "kino-"))
    elif i == 6:
        t = "Barcha foydalanuvchilarga reklama yuborish."
        kb = amallar(("Yuborish", "reklama"))
    else:
        bot = await message.bot.me()
        q = db.execute("SELECT nom, soni FROM havola LIMIT 30")
        t = "Havolalar:\n" + "\n".join(
            f"https://t.me/{bot.username}?start={n} - {s} ta" for n, s in q)
        kb = amallar(("Yaratish", "havola+"), ("O'chirish", "havola-"))
    await message.answer(t, reply_markup=kb)


@dp.callback_query(F.data.startswith("a:"), admin)
async def amal_tanlash(call: CallbackQuery, state: FSMContext):
    amal = call.data[2:]
    if amal.startswith("admin") and call.from_user.id != OWNER_ID:
        await call.answer("Faqat bot egasi uchun.", show_alert=True)
        return
    await call.answer()
    await state.set_state(Kutish.qiymat)
    await state.update_data(amal=amal)
    await call.message.answer(SOROV[amal] + "\nBekor qilish: /admin")


@dp.message(Kutish.qiymat, admin)
async def qiymat_qabul(message: Message, state: FSMContext):
    amal = (await state.get_data())["amal"]
    await state.clear()
    if amal == "reklama":
        ok = xato = 0
        for (uid,) in db.execute("SELECT id FROM users WHERE ban = 0").fetchall():
            try:
                await message.copy_to(uid)
                ok += 1
            except Exception:
                xato += 1
            await asyncio.sleep(0.05)
        await message.answer(f"Yuborildi: {ok}, yuborilmadi: {xato}")
        return
    v = (message.text or "").strip()
    raqam = amal in ("admin+", "admin-", "ban", "unban")
    if (not v or (raqam and not (v.isdecimal() and len(v) < 16))
            or (amal == "kanal+" and not re.fullmatch(r"@\w{4,32}", v))
            or (amal == "havola+" and not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", v))):
        await message.answer("Noto'g'ri qiymat. Tugmani qayta bosing.")
        return
    sql = {
        "start": "INSERT OR REPLACE INTO matnlar VALUES ('start', ?)",
        "obuna": "INSERT OR REPLACE INTO matnlar VALUES ('obuna', ?)",
        "kanal+": "INSERT OR IGNORE INTO kanal VALUES (?)",
        "kanal-": "DELETE FROM kanal WHERE nom = ?",
        "admin+": "INSERT OR IGNORE INTO admins VALUES (?)",
        "admin-": "DELETE FROM admins WHERE id = ?",
        "ban": "UPDATE users SET ban = 1 WHERE id = ?",
        "unban": "UPDATE users SET ban = 0 WHERE id = ?",
        "kino-": "DELETE FROM kino WHERE kod = ?",
        "havola+": "INSERT OR IGNORE INTO havola (nom) VALUES (?)",
        "havola-": "DELETE FROM havola WHERE nom = ?",
    }[amal]
    with db:
        n = db.execute(sql, (v,)).rowcount
    await message.answer("Bajarildi." if n else "O'zgarish bo'lmadi.")


# Video izohi: "Kino nomi | Janr" (kod avtomatik beriladi)
@dp.message(F.video, admin)
async def qoshish(message: Message):
    nom, _, janr = (message.caption or "").partition("|")
    nom, janr = nom.strip(), janr.strip().capitalize() or "Boshqa"
    if not nom:
        await message.answer("Izohga yozing: Kino nomi | Janr")
        return
    kod = str(db.execute("SELECT COALESCE(MAX(CAST(kod AS INTEGER)), 100) + 1 FROM kino").fetchone()[0])
    with db:
        db.execute("INSERT INTO kino (kod, file_id, nom, janr) VALUES (?, ?, ?, ?)",
                   (kod, message.video.file_id, nom, janr[:20]))
    await message.answer(f"Saqlandi. Kod: {kod}")


@dp.message(Command("del"), admin)
async def ochirish(message: Message):
    qism = message.text.split()
    if len(qism) != 2:
        await message.answer("Shunday yozing: /del 101")
        return
    with db:
        n = db.execute("DELETE FROM kino WHERE kod = ?", (qism[1],)).rowcount
    await message.answer("O'chirildi." if n else "Bunday kod yo'q.")


@dp.message(Command("stat"), admin)
async def stat(message: Message):
    u = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    k, s = db.execute("SELECT COUNT(*), COALESCE(SUM(soni), 0) FROM kino").fetchone()
    await message.answer(f"Foydalanuvchilar: {u}\nKinolar: {k}\nKo'rishlar: {s}")


# Xabarga javob (reply) qilib /send yozing
@dp.message(Command("send"), admin)
async def reklama(message: Message):
    if not message.reply_to_message:
        await message.answer("Yuboriladigan xabarga reply qilib /send yozing.")
        return
    ok = xato = 0
    for (uid,) in db.execute("SELECT id FROM users").fetchall():
        try:
            await message.reply_to_message.copy_to(uid)
            ok += 1
        except Exception:
            xato += 1
        await asyncio.sleep(0.05)   # Telegram limiti uchun
    await message.answer(f"Yuborildi: {ok}, yuborilmadi: {xato}")


@dp.message(F.text)
async def matn(message: Message):
    saqla_user(message.from_user.id)
    if not await obuna(message.bot, message.from_user.id):
        await obuna_sora(message)
        return
    t = message.text.strip()
    if t == "/top":
        q = db.execute("SELECT kod, nom FROM kino ORDER BY soni DESC LIMIT 10").fetchall()
        await message.answer("TOP kinolar:" if q else "Hali kino yo'q.", reply_markup=royxat(q))
    elif t == "/janr":
        kb = InlineKeyboardBuilder()
        for (j,) in db.execute("SELECT DISTINCT janr FROM kino").fetchall():
            kb.button(text=j, callback_data=f"j:{j}"[:32])
        kb.adjust(2)
        await message.answer("Janrni tanlang:", reply_markup=kb.as_markup())
    elif not await kino_yubor(message, t):
        q = db.execute("SELECT kod, nom FROM kino WHERE instr(kichik(nom), ?) > 0 LIMIT 10",
                       (t.casefold(),)).fetchall()
        await message.answer("Topilganlar:" if q else "Hech narsa topilmadi.", reply_markup=royxat(q))


@dp.callback_query()
async def tugma(call: CallbackQuery):
    if not await obuna(call.bot, call.from_user.id):
        await call.answer("Avval kanalga obuna bo'ling.", show_alert=True)
        return
    await call.answer()
    if call.data == "tekshir":
        await call.message.answer("Rahmat! Endi kod yoki nom yuboring.")
    elif call.data.startswith("k:"):
        if not await kino_yubor(call.message, call.data[2:]):
            await call.message.answer("Bu kino o'chirilgan.")
    elif call.data.startswith("j:"):
        q = db.execute("SELECT kod, nom FROM kino WHERE janr = ? ORDER BY soni DESC LIMIT 30",
                       (call.data[2:],)).fetchall()
        await call.message.answer(call.data[2:], reply_markup=royxat(q))


async def ban_tekshir(handler, event, data):
    uid = event.from_user.id
    if not adminmi(uid) and db.execute(
            "SELECT 1 FROM users WHERE id = ? AND ban = 1", (uid,)).fetchone():
        return
    return await handler(event, data)


dp.message.outer_middleware(ban_tekshir)
dp.callback_query.outer_middleware(ban_tekshir)


async def main():
    await dp.start_polling(Bot(TOKEN))


if __name__ == "__main__":
    asyncio.run(main())
