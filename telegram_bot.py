"""Telegram yönetim paneli: zamanlayıcı, taslak onayı ve gönderim.

Akış: her gün TWEET_HOURS saatlerinde (her gün yeniden seçilen rastgele dakikada)
bir taslak hazırlanır: rapor fırsatı (tek tweet ya da thread) veya haber yorumu.
Taslak yetkili kullanıcılara Telegram'dan gelir. Onaylanınca POST_MODE=api ise X API ile
gönderilir; POST_MODE=manual ise kopyalanmaya hazır gelir, sen paylaşıp "Paylaştım" dersin.
"""

import asyncio
import html
import logging
import random
import re
import sys
import urllib.parse
from datetime import datetime, time as dtime
from functools import wraps

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, TypeHandler, filters)

import config
import llm
import store
import tweet_writer
from opportunity_extractor import scan_reports

logging.basicConfig(format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("bot")


# ---------- yetki ----------

def restricted(func):
    @wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if not user or user.id not in config.TELEGRAM_ALLOWED_USERS:
            log.warning("Yetkisiz erişim: %s", user.id if user else "?")
            if update.callback_query:
                await update.callback_query.answer("Yetkin yok.", show_alert=True)
            elif update.message:
                await update.message.reply_text(f"Yetkin yok. Kullanıcı kimliğin: {user.id}")
            return
        return await func(update, context)
    return wrapper


async def log_update(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    what = (update.message.text[:40] if update.message and update.message.text
            else update.callback_query.data if update.callback_query else type(update).__name__)
    log.info("Gelen: kullanıcı=%s izinli=%s içerik=%r", user.id if user else "?",
             bool(user and user.id in config.TELEGRAM_ALLOWED_USERS), what)


async def on_error(update, context: ContextTypes.DEFAULT_TYPE):
    log.error("Handler hatası", exc_info=context.error)


# ---------- taslak üretimi (senkron, thread'de çalışır) ----------

def make_draft(kind: str = None, opportunity_id: int = None, exclude=()) -> dict:
    with store.connect() as conn:
        recent = store.recent_posted_tweets(conn)
        opp = None
        if opportunity_id:
            opp = store.get_opportunity(conn, opportunity_id)
        elif kind != "news":
            want_opp = kind == "opportunity" or random.random() < config.OPPORTUNITY_RATIO
            if want_opp:
                opp = store.pick_opportunity(conn, exclude_ids=exclude)
                if not opp and kind == "opportunity":
                    raise llm.LLMError("Havuzda paylaşılmamış fırsat yok. /tara ile raporları tara.")

    if opp:
        tweets = tweet_writer.write_opportunity(opp, recent=recent)
        kind = "opportunity"
    else:
        tweets = tweet_writer.write_news(recent=recent)
        kind = "news"

    with store.connect() as conn:
        draft_id = store.create_draft(conn, kind, tweets, opp["id"] if opp else None)
        return store.get_draft(conn, draft_id) | {"opportunity": opp}


def render(draft: dict, header: str = "📝 Taslak") -> str:
    opp = draft.get("opportunity")
    tweets = draft["tweets"]
    kind = "thread" if len(tweets) > 1 else "tek tweet"
    lines = [f"<b>{header} #{draft['id']}</b> · {kind}"]
    if opp:
        lines.append(f"📄 <i>{html.escape(opp['report'])}</i>\n🎯 {html.escape(opp['title'])}")
    else:
        lines.append("📰 Haber yorumu")
    for i, t in enumerate(tweets, 1):
        lines.append(f"\n<b>[{i}/{len(tweets)}]</b> <code>{tweet_writer.x_length(t)}</code>\n{html.escape(t)}")
    return "\n".join(lines)


def manual_mode() -> bool:
    return config.POST_MODE != "api"


def intent_url(text: str, reply_to: str = None) -> str:
    """X'te metni hazır yazılmış bir paylaşım ekranı açan bağlantı (reply_to verilirse yanıt olarak)."""
    url = "https://x.com/intent/post?text=" + urllib.parse.quote(text, safe="")
    return url + f"&in_reply_to={reply_to}" if reply_to else url


# Elle thread paylaşımı: kullanıcı → {"draft": id, "next": sıradaki tweet indeksi}
THREADS: dict = {}
STATUS_LINK = re.compile(r"(?:x|twitter)\.com/[^/\s]+/status(?:es)?/(\d+)")


def buttons(draft: dict) -> InlineKeyboardMarkup:
    d = draft["id"]
    approve = "📋 Paylaşıma hazırla" if manual_mode() else "✅ Gönder"
    rows = [[InlineKeyboardButton(approve, callback_data=f"ok:{d}"),
             InlineKeyboardButton("🔄 Yeniden yaz", callback_data=f"re:{d}")]]
    second = [InlineKeyboardButton("❌ İptal", callback_data=f"no:{d}")]
    if draft["kind"] == "opportunity":
        second.insert(0, InlineKeyboardButton("⏭ Başka fırsat", callback_data=f"sk:{d}"))
    rows.append(second)
    return InlineKeyboardMarkup(rows)


async def send_draft(bot, draft: dict, header: str = "📝 Taslak"):
    for uid in config.TELEGRAM_ALLOWED_USERS:
        await bot.send_message(uid, render(draft, header), parse_mode=ParseMode.HTML,
                               reply_markup=buttons(draft))


async def notify(bot, text: str):
    for uid in config.TELEGRAM_ALLOWED_USERS:
        await bot.send_message(uid, text)


# ---------- komutlar ----------

HELP = (
    "🤖 <b>Yatırım Tweet Botu</b>\n\n"
    "/firsat – rapor havuzundan taslak hazırla\n"
    "/haber – haber yorumu taslağı hazırla\n"
    "/tara – rapor klasörünü tara, yeni fırsatları havuza ekle\n"
    "/havuz – havuz durumu\n"
    "/saatler – bugünün tweet saatleri\n"
    "/piyasa – dolar / euro\n\n"
    "Düz mesaj yazarsan Gemini ile sohbet edersin.\n"
    "Zamanlanmış taslaklar onayına gelir; onaylamadıkça hiçbir şey gönderilmez."
)
HELP_MANUAL = ("\n\n📋 <b>Elle paylaşım modu:</b> onayladığın taslağın her tweeti ayrı mesaj olarak gelir. "
               "Kopyala ya da \"X'te aç\" ile paylaş, sonra \"✅ Paylaştım\"a bas.")


@restricted
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP + (HELP_MANUAL if manual_mode() else ""), parse_mode=ParseMode.HTML)


async def _draft_command(update: Update, context: ContextTypes.DEFAULT_TYPE, kind: str):
    await update.message.reply_text("✍️ Taslak hazırlanıyor...")
    try:
        draft = await asyncio.to_thread(make_draft, kind)
    except Exception as e:
        await update.message.reply_text(f"❌ {e}")
        return
    await update.message.reply_text(render(draft), parse_mode=ParseMode.HTML, reply_markup=buttons(draft))


@restricted
async def cmd_firsat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _draft_command(update, context, "opportunity")


@restricted
async def cmd_haber(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await _draft_command(update, context, "news")


@restricted
async def cmd_tara(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔎 Raporlar taranıyor (yeni rapor başına ~10-30 sn)...")
    r = await asyncio.to_thread(scan_reports)
    await update.message.reply_text(_scan_summary(r))


@restricted
async def cmd_havuz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with store.connect() as conn:
        s = store.pool_stats(conn)
    await update.message.reply_text(
        f"📚 İşlenmiş rapor: {s.get('reports', 0)}\n"
        f"🟢 Paylaşılmayı bekleyen fırsat: {s.get('new', 0)}\n"
        f"✅ Paylaşılan: {s.get('posted', 0)}\n"
        f"⏭ Atlanan: {s.get('skipped', 0)}"
    )


@restricted
async def cmd_saatler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    jobs = sorted(t for j in context.job_queue.get_jobs_by_name("slot")
                  if (t := getattr(j, "next_t", None)))
    if not jobs:
        await update.message.reply_text("Bugün için kalan tweet saati yok.")
        return
    times = ", ".join(t.astimezone(config.TIMEZONE).strftime("%H:%M") for t in jobs)
    await update.message.reply_text(f"⏰ Bugün kalan taslak saatleri: {times}")


@restricted
async def cmd_piyasa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = await asyncio.to_thread(tweet_writer.fetch_market_data)
    if not m:
        await update.message.reply_text("Kur verisi şu an alınamıyor.")
        return
    await update.message.reply_text(f"💵 Dolar: {m['dolar']} TL\n💶 Euro: {m['euro']} TL")


@restricted
async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    link = STATUS_LINK.search(update.message.text)
    if link:
        await continue_thread(update.message, update.effective_user.id, link.group(1))
        return
    try:
        reply = await asyncio.to_thread(
            llm.generate_text, update.message.text,
            "Sen Türkçe konuşan bir ekonomi ve yatırım asistanısın. Kısa ve net cevap ver.", 0.7)
    except Exception as e:
        reply = f"❌ {e}"
    await update.message.reply_text(reply[:4000])


# ---------- onay butonları ----------

@restricted
async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    action, draft_id = q.data.split(":")
    draft_id = int(draft_id)

    with store.connect() as conn:
        draft = store.get_draft(conn, draft_id)
        if draft and draft["opportunity_id"]:
            draft["opportunity"] = store.get_opportunity(conn, draft["opportunity_id"])
        if action in ("dn", "bk"):  # elle paylaşım: hazır taslak paylaşıldı / geri alındı
            new_status, from_status = ("posted", "ready") if action == "dn" else ("pending", "ready")
        else:
            from_status = "pending"
            new_status = {"ok": "ready" if manual_mode() else "posting",
                          "re": "superseded", "sk": "superseded", "no": "rejected"}[action]
        claimed = draft and store.claim_draft(conn, draft_id, new_status, from_status)
        if claimed and action == "sk":
            store.set_opportunity_status(conn, draft["opportunity_id"], "skipped")
        if claimed and action == "dn" and draft["opportunity_id"]:
            store.set_opportunity_status(conn, draft["opportunity_id"], "posted")
    if not claimed:
        await q.edit_message_reply_markup(None)
        await q.message.reply_text(f"Taslak #{draft_id} zaten işlenmiş.")
        return

    if action == "no":
        await q.edit_message_text(f"❌ Taslak #{draft_id} iptal edildi. (Fırsat havuzda kalır.)")
        return

    if action in ("dn", "bk"):
        THREADS.pop(update.effective_user.id, None)

    if action == "dn":
        await q.edit_message_text(f"✅ Taslak #{draft_id} paylaşıldı olarak işaretlendi.")
        return

    if action == "bk":
        await q.edit_message_text(f"↩️ Taslak #{draft_id} onaya geri alındı.")
        await q.message.reply_text(render(draft), parse_mode=ParseMode.HTML, reply_markup=buttons(draft))
        return

    if action == "ok" and manual_mode():
        await q.edit_message_reply_markup(None)
        await send_for_manual_post(q.message, draft, update.effective_user.id)
        return

    if action == "ok":
        await q.edit_message_reply_markup(None)
        await q.message.reply_text(f"📤 #{draft_id} gönderiliyor...")
        try:
            from twitter_api import TwitterAPI
            res = await asyncio.to_thread(lambda: TwitterAPI().post_thread(draft["tweets"]))
        except Exception as e:
            res = {"success": False, "tweet_ids": [], "error": str(e)}
        sent = len(res["tweet_ids"])
        with store.connect() as conn:
            if res["success"]:
                store.finish_draft(conn, draft_id, "posted", res["tweet_ids"])
                if draft["opportunity_id"]:
                    store.set_opportunity_status(conn, draft["opportunity_id"], "posted")
            elif sent:
                store.finish_draft(conn, draft_id, "failed", res["tweet_ids"], res["error"])
            else:
                # Hiçbir şey gönderilmedi: taslak yeniden denenebilsin diye beklemeye döner.
                store.finish_draft(conn, draft_id, "pending", None, res["error"])
        if res["success"]:
            await q.message.reply_text(f"✅ Gönderildi: {res['url']}")
        elif sent:
            await q.message.reply_text(
                f"❌ Thread yarıda kaldı: {sent} tweet gönderildi ({res.get('url')}).\n{res['error'][:300]}")
        else:
            await q.message.reply_text(
                f"❌ Gönderilemedi, hiçbir tweet atılmadı:\n{res['error'][:300]}\n\n"
                "Sorunu giderince aşağıdan tekrar deneyebilirsin.")
            await q.message.reply_text(render(draft), parse_mode=ParseMode.HTML, reply_markup=buttons(draft))
        return

    # Yeniden yaz (aynı fırsat) / başka fırsat
    await q.edit_message_reply_markup(None)
    await q.message.reply_text("✍️ Yeni taslak hazırlanıyor...")
    try:
        if action == "re" and draft["opportunity_id"]:
            new = await asyncio.to_thread(make_draft, opportunity_id=draft["opportunity_id"])
        elif action == "re":
            new = await asyncio.to_thread(make_draft, "news")
        else:
            new = await asyncio.to_thread(make_draft, "opportunity", None, (draft["opportunity_id"],))
    except Exception as e:
        await q.message.reply_text(f"❌ {e}")
        return
    await q.message.reply_text(render(new), parse_mode=ParseMode.HTML, reply_markup=buttons(new))


def _tweet_block(draft: dict, i: int, reply_to: str = None):
    """i. tweet (0'dan) için kopyalanabilir metin ve "X'te aç" düğmesi."""
    tweets = draft["tweets"]
    label = f"<b>{i + 1}/{len(tweets)}</b>\n" if len(tweets) > 1 else ""
    markup = InlineKeyboardMarkup([[InlineKeyboardButton(
        "✍️ X'te aç" if not reply_to else "✍️ X'te yanıt olarak aç", url=intent_url(tweets[i], reply_to))]])
    return f"{label}<pre>{html.escape(tweets[i])}</pre>", markup


def _done_buttons(draft_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("✅ Paylaştım", callback_data=f"dn:{draft_id}"),
        InlineKeyboardButton("↩️ Vazgeç", callback_data=f"bk:{draft_id}"),
    ]])


async def send_for_manual_post(message, draft: dict, user_id: int):
    """Tek tweet: metin + X'te aç. Thread: ilk tweet; kullanıcı her paylaştığı tweetin linkini
    yapıştırdıkça sıradaki tweet ona yanıt olarak açılır (X tek bağlantıyla thread açtırmıyor)."""
    d, n = draft["id"], len(draft["tweets"])
    if n == 1:
        await message.reply_text(f"📋 <b>#{d} paylaşıma hazır</b>\nMetne dokununca kopyalanır ya da "
                                 "\"X'te aç\"a bas.", parse_mode=ParseMode.HTML)
    else:
        THREADS[user_id] = {"draft": d, "next": 1}
        await message.reply_text(
            f"📋 <b>#{d} paylaşıma hazır</b> · {n} tweetlik thread\n"
            "1) İlk tweeti \"X'te aç\" ile paylaş.\n"
            "2) Paylaştığın tweetin linkini kopyala (Paylaş → Bağlantıyı kopyala) ve buraya yapıştır.\n"
            "3) Sıradaki tweet, öncekine yanıt olarak hazır açılır. Her tweette tekrarla.",
            parse_mode=ParseMode.HTML)
    text, markup = _tweet_block(draft, 0)
    await message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=markup)
    await message.reply_text("Hepsini paylaşınca işaretle; böylece bu fırsat tekrar önerilmez.",
                             reply_markup=_done_buttons(d))


async def continue_thread(message, user_id: int, reply_to: str):
    state = THREADS.get(user_id)
    with store.connect() as conn:
        draft = store.get_draft(conn, state["draft"]) if state else None
    if not draft or draft["status"] != "ready":
        THREADS.pop(user_id, None)
        await message.reply_text("Devam eden bir thread yok. Taslakta \"📋 Paylaşıma hazırla\"ya basarak başla.")
        return
    i, n = state["next"], len(draft["tweets"])
    text, markup = _tweet_block(draft, i, reply_to)
    await message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=markup)
    if i + 1 < n:
        state["next"] = i + 1
        await message.reply_text("Bunu paylaşınca onun linkini yapıştır.")
    else:
        THREADS.pop(user_id, None)
        await message.reply_text("Bu son tweet. Paylaşınca işaretle.", reply_markup=_done_buttons(draft["id"]))


# ---------- zamanlayıcı ----------

def _scan_summary(r: dict) -> str:
    msg = f"✅ {len(r['processed'])} rapor işlendi, havuza {r['added']} yeni fırsat eklendi."
    for name, total, added in r["processed"]:
        msg += f"\n• {name}: {total} fırsat ({added} yeni)"
    for e in r["errors"]:
        msg += f"\n❌ {e}"
    return msg


async def job_slot(context: ContextTypes.DEFAULT_TYPE):
    try:
        draft = await asyncio.to_thread(make_draft)
        await send_draft(context.bot, draft, "⏰ Zamanlanmış taslak")
    except Exception as e:
        log.exception("Slot hatası")
        await notify(context.bot, f"❌ Zamanlanmış taslak hazırlanamadı: {e}")


async def job_plan_day(context: ContextTypes.DEFAULT_TYPE):
    plan_day(context.application)


def plan_day(app: Application):
    """Bugünün kalan slotlarını her gün yeniden seçilen rastgele dakikalarla kurar."""
    for j in app.job_queue.get_jobs_by_name("slot"):
        j.schedule_removal()
    now = datetime.now(config.TIMEZONE)
    planned = []
    for hour in config.TWEET_HOURS:
        when = now.replace(hour=hour, minute=random.randint(0, config.MAX_RANDOM_MINUTE),
                           second=random.randint(0, 59), microsecond=0)
        if when > now:
            app.job_queue.run_once(job_slot, when=when, name="slot")
            planned.append(when.strftime("%H:%M"))
    log.info("Bugünün taslak saatleri: %s", ", ".join(planned) or "yok")


async def post_init(app: Application):
    plan_day(app)
    jq = app.job_queue
    jq.run_daily(job_plan_day, time=dtime(0, 5, tzinfo=config.TIMEZONE), name="plan")


def main():
    if not config.TELEGRAM_BOT_TOKEN:
        sys.exit("❌ TELEGRAM_BOT_TOKEN tanımlı değil (.env)")
    if not config.TELEGRAM_ALLOWED_USERS:
        sys.exit("❌ TELEGRAM_ALLOWED_USERS boş. Kendi Telegram kullanıcı kimliğini .env'e yaz "
                 "(öğrenmek için Telegram'da @userinfobot'a yaz).")

    app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).post_init(post_init).build()
    app.add_handler(TypeHandler(Update, log_update), group=-1)
    app.add_error_handler(on_error)
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("firsat", cmd_firsat))
    app.add_handler(CommandHandler("haber", cmd_haber))
    app.add_handler(CommandHandler("tara", cmd_tara))
    app.add_handler(CommandHandler("havuz", cmd_havuz))
    app.add_handler(CommandHandler("saatler", cmd_saatler))
    app.add_handler(CommandHandler("piyasa", cmd_piyasa))
    app.add_handler(CallbackQueryHandler(on_button, pattern=r"^(ok|re|sk|no|dn|bk):\d+$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))

    log.info("Bot hazır (paylaşım modu: %s). Telegram'dan /start yaz.", "elle" if manual_mode() else "X API")
    app.run_polling()


if __name__ == "__main__":
    main()
