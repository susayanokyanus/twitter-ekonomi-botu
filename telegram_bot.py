#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram Bot - Twitter Bot Yönetimi + Gemini Sohbet
Tweet onay sistemi ile.
"""

import os
import sys
from datetime import datetime

# Paket kontrolü
try:
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
except ImportError:
    print("❌ python-telegram-bot paketi yüklü değil!")
    print("Yüklemek için: pip install python-telegram-bot")
    sys.exit(1)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# Token kontrolü
TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
if not TOKEN:
    print("❌ TELEGRAM_BOT_TOKEN bulunamadı!")
    sys.exit(1)

# Bekleyen tweet'leri sakla
pending_tweets = {}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start komutu."""
    await update.message.reply_text(
        "🤖 *Twitter Bot Yönetim Paneli*\n\n"
        "Komutlar:\n"
        "/tweet - Tweet hazırla (onay bekler)\n"
        "/news - Haberler\n"
        "/market - Piyasa\n\n"
        "Mesaj yazarak Gemini ile sohbet edebilirsin!",
        parse_mode='Markdown'
    )


async def tweet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tweet hazırla ve onaya sun."""
    await update.message.reply_text("🔄 Tweet hazırlanıyor...")
    
    try:
        from gemini_manager import GeminiManager
        
        gemini = GeminiManager()
        result = gemini.generate_full_tweet('tip')
        tweet_text = result['full_tweet']
        
        # Tweet'i sakla
        user_id = update.effective_user.id
        pending_tweets[user_id] = tweet_text
        
        # Onay butonları
        keyboard = [
            [
                InlineKeyboardButton("✅ Onayla ve Gönder", callback_data="approve_tweet"),
                InlineKeyboardButton("🔄 Yeniden Üret", callback_data="regenerate_tweet"),
            ],
            [
                InlineKeyboardButton("❌ İptal", callback_data="cancel_tweet"),
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"📝 *Tweet Önizleme:*\n\n{tweet_text}\n\n"
            f"📊 Karakter: {len(tweet_text)}/280\n\n"
            "Ne yapmak istersin?",
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
        
    except Exception as e:
        await update.message.reply_text(f"❌ Hata: {e}")


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Buton callback'leri."""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    action = query.data
    
    if action == "approve_tweet":
        # Tweet'i gönder
        tweet_text = pending_tweets.get(user_id)
        
        if not tweet_text:
            await query.edit_message_text("❌ Tweet bulunamadı. /tweet ile yeni oluştur.")
            return
        
        await query.edit_message_text(f"📤 Tweet gönderiliyor...\n\n{tweet_text}")
        
        try:
            from twitter_api import TwitterAPI
            
            twitter = TwitterAPI()
            response = twitter.post_tweet(tweet_text)
            
            if response['success']:
                del pending_tweets[user_id]
                await query.edit_message_text(
                    f"✅ *Tweet Gönderildi!*\n\n"
                    f"📝 {tweet_text}\n\n"
                    f"🔗 {response.get('url', '')}",
                    parse_mode='Markdown'
                )
            else:
                await query.edit_message_text(f"❌ Hata: {response.get('error')}")
                
        except Exception as e:
            await query.edit_message_text(f"❌ Hata: {e}")
    
    elif action == "regenerate_tweet":
        # Yeni tweet üret
        await query.edit_message_text("🔄 Yeni tweet üretiliyor...")
        
        try:
            from gemini_manager import GeminiManager
            
            gemini = GeminiManager()
            result = gemini.generate_full_tweet('tip')
            tweet_text = result['full_tweet']
            
            pending_tweets[user_id] = tweet_text
            
            keyboard = [
                [
                    InlineKeyboardButton("✅ Onayla ve Gönder", callback_data="approve_tweet"),
                    InlineKeyboardButton("🔄 Yeniden Üret", callback_data="regenerate_tweet"),
                ],
                [
                    InlineKeyboardButton("❌ İptal", callback_data="cancel_tweet"),
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(
                f"📝 *Yeni Tweet Önizleme:*\n\n{tweet_text}\n\n"
                f"📊 Karakter: {len(tweet_text)}/280\n\n"
                "Ne yapmak istersin?",
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
            
        except Exception as e:
            await query.edit_message_text(f"❌ Hata: {e}")
    
    elif action == "cancel_tweet":
        # İptal
        if user_id in pending_tweets:
            del pending_tweets[user_id]
        await query.edit_message_text("❌ Tweet iptal edildi.")


async def news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Haberler."""
    try:
        from news_scraper import MultiNewsSource
        
        ns = MultiNewsSource()
        headlines = ns.fetch_headlines(5, rotate=True)
        
        if headlines:
            text = f"📰 *{ns.current_source}*\n\n"
            for i, h in enumerate(headlines, 1):
                text += f"{i}. {h['title']}\n\n"
            await update.message.reply_text(text, parse_mode='Markdown')
        else:
            await update.message.reply_text("Haber bulunamadı.")
    except Exception as e:
        await update.message.reply_text(f"❌ Hata: {e}")


async def market(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Piyasa verileri."""
    try:
        from gemini_manager import GeminiManager
        
        g = GeminiManager()
        g.fetch_market_data()
        
        await update.message.reply_text(
            f"💰 *Piyasa*\n\n"
            f"💵 Dolar: {g.market_data.get('dolar')} TL\n"
            f"💶 Euro: {g.market_data.get('euro')} TL",
            parse_mode='Markdown'
        )
    except Exception as e:
        await update.message.reply_text(f"❌ Hata: {e}")


async def chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Gemini sohbet."""
    user_msg = update.message.text
    
    try:
        import google.generativeai as genai
        
        api_key = os.getenv('GEMINI_API_KEY')
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-2.0-flash')
        
        response = model.generate_content(
            f"Sen Türkçe ekonomi asistanısın. Kısa cevap ver.\n\nKullanıcı: {user_msg}"
        )
        
        reply = response.text.strip()
        if len(reply) > 4000:
            reply = reply[:4000] + "..."
        
        await update.message.reply_text(reply)
    except Exception as e:
        await update.message.reply_text(f"❌ Hata: {e}")


def main():
    print("🤖 Telegram Bot başlatılıyor...")
    
    app = Application.builder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("tweet", tweet))
    app.add_handler(CommandHandler("news", news))
    app.add_handler(CommandHandler("market", market))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat))
    
    print("✅ Bot hazır! Telegram'dan /start yaz.")
    print("Durdurmak için Ctrl+C")
    
    app.run_polling()


if __name__ == "__main__":
    main()
