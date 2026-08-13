import os
import asyncio
import tempfile
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler, 
    CallbackQueryHandler, filters, ContextTypes
)
import yt_dlp

# আপনার টেলিগ্রাম বট টোকেন
BOT_TOKEN = "8629377419:AAHzAP_4FIpz-xaANBuQNH3LkhkPAhNbziA"

STRINGS = {
    'bn': {
        'welcome': "👋 **হ্যালো {name}!**\n\nআমি আপনার **Universal Downloader Bot** 🤖\n\n👇 **আপনি কোন প্ল্যাটফর্মের ভিডিও ডাউনলোড করতে চান?**",
        'select_platform': "✅ **আপনি {platform} সিলেক্ট করেছেন!**\n\n📥 এখন আপনার **{platform}** ভিডিওর লিংকটি পেস্ট করে পাঠান:",
        'invalid_url': "⚠️ অনুগ্রহ করে একটি সঠিক ভিডিও লিংক (URL) পাঠান!\n\nবাটন পেতে /start লিখুন।",
        'downloading': "⏳ **{platform}** ভিডিওটি ডাউনলোড করা হচ্ছে... অনুগ্রহ করে অপেক্ষা করুন।",
        'uploading': "📤 ফাইলটি টেলিগ্রামে আপলোড করা হচ্ছে...",
        'download_more': "🔄 অন্য ভিডিও ডাউনলোড করুন",
        'change_lang_btn': "🌐 ভাষা পরিবর্তন (Language)",
        'choose_lang': "🌐 আপনার পছন্দের ভাষা নির্বাচন করুন:",
        'lang_updated': "✅ ভাষা বাংলায় পরিবর্তন করা হয়েছে!",
        'file_too_large': "❌ **দুঃখিত!** ভিডিও ফাইলটির সাইজ ৫০MB-এর বেশি। ফ্রি টেলিগ্রাম বট ৫০MB-এর বড় ভিডিও সেন্ড করতে পারে না।",
        'download_error': "❌ **ডাউনলোড সম্ভব হয়নি!** ইউটিউব বা প্ল্যাটফর্মের সিকিউরিটির কারণে প্রসেস আটকে গেছে।"
    },
    'en': {
        'welcome': "👋 **Hello {name}!**\n\nI am your **Universal Downloader Bot** 🤖\n\n👇 **Select the platform you want to download from:**",
        'select_platform': "✅ **You selected {platform}!**\n\n📥 Now paste and send your **{platform}** video link:",
        'invalid_url': "⚠️ Please send a valid video URL!\n\nType /start to get the menu.",
        'downloading': "⏳ Downloading **{platform}** video... Please wait a moment.",
        'uploading': "📤 Uploading file to Telegram...",
        'download_more': "🔄 Download Another Video",
        'change_lang_btn': "🌐 Change Language",
        'choose_lang': "🌐 Select your preferred language:",
        'lang_updated': "✅ Language set to English!",
        'file_too_large': "❌ **Sorry!** File size is larger than 50MB.",
        'download_error': "❌ **Download Failed!** Failed to process video link due to platform security."
    }
}

def get_main_keyboard(lang='bn'):
    keyboard = [
        [
            InlineKeyboardButton("🎵 TikTok", callback_data="platform_TikTok"),
            InlineKeyboardButton("📘 Facebook", callback_data="platform_Facebook")
        ],
        [
            InlineKeyboardButton("▶️ YouTube", callback_data="platform_YouTube"),
            InlineKeyboardButton("📷 Instagram", callback_data="platform_Instagram")
        ],
        [
            InlineKeyboardButton("🌐 Custom Link", callback_data="platform_Custom")
        ],
        [
            InlineKeyboardButton(STRINGS[lang]['change_lang_btn'], callback_data="open_lang_menu")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_lang_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("🇧🇩 বাংলা (Bangla)", callback_data="setlang_bn"),
            InlineKeyboardButton("🇺🇸 English", callback_data="setlang_en")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_name = update.effective_user.first_name
    lang = context.user_data.get('lang', 'bn')
    welcome_text = STRINGS[lang]['welcome'].format(name=user_name)
    await update.message.reply_text(
        welcome_text, 
        reply_markup=get_main_keyboard(lang), 
        parse_mode='Markdown'
    )

async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "open_lang_menu":
        lang = context.user_data.get('lang', 'bn')
        await query.edit_message_text(
            STRINGS[lang]['choose_lang'], 
            reply_markup=get_lang_keyboard(), 
            parse_mode='Markdown'
        )
    elif data.startswith("setlang_"):
        new_lang = data.split("_")[1]
        context.user_data['lang'] = new_lang
        user_name = query.from_user.first_name
        welcome_text = f"{STRINGS[new_lang]['lang_updated']}\n\n" + STRINGS[new_lang]['welcome'].format(name=user_name)
        await query.edit_message_text(
            welcome_text, 
            reply_markup=get_main_keyboard(new_lang), 
            parse_mode='Markdown'
        )

async def platform_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    lang = context.user_data.get('lang', 'bn')

    if data.startswith("platform_"):
        platform_name = data.split("_")[1]
        context.user_data['selected_platform'] = platform_name
        msg_text = STRINGS[lang]['select_platform'].format(platform=platform_name)
        await query.edit_message_text(msg_text, parse_mode='Markdown')

# 🛠️ ফিক্স করা ডাউনলোডার ফাংশন (YouTube Bot-block Bypass সহ)
def download_media_sync(video_url: str, chat_id: int) -> tuple[str, str]:
    temp_dir = tempfile.gettempdir()
    out_tmpl = os.path.join(temp_dir, f"tg_dl_{chat_id}_%(id)s.%(ext)s")

    ydl_opts = {
        'format': 'best[filesize<=50M][ext=mp4]/bestvideo[filesize<=40M][ext=mp4]+bestaudio/best[filesize<=50M]/best',
        'outtmpl': out_tmpl,
        'quiet': True,
        'no_warnings': True,
        'max_filesize': 50 * 1024 * 1024,  # Telegram 50MB Limit
        # YouTube Bot Detection Bypass Settings
        'extractor_args': {
            'youtube': {
                'player_client': ['android', 'web', 'ios']
            }
        },
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        }
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(video_url, download=True)
        file_path = ydl.prepare_filename(info)
        title = info.get('title', 'Media File')
        return file_path, title

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    chat_id = update.effective_chat.id
    lang = context.user_data.get('lang', 'bn')

    if not (text.startswith("http://") or text.startswith("https://")):
        await update.message.reply_text(STRINGS[lang]['invalid_url'])
        return

    platform = context.user_data.get('selected_platform', 'Media')

    status_msg = await update.message.reply_text(
        STRINGS[lang]['downloading'].format(platform=platform), 
        parse_mode='Markdown'
    )

    file_path = None
    try:
        loop = asyncio.get_event_loop()
        file_path, title = await loop.run_in_executor(None, download_media_sync, text, chat_id)

        if file_path and os.path.exists(file_path):
            await status_msg.edit_text(STRINGS[lang]['uploading'])

            next_btn = InlineKeyboardMarkup([
                [InlineKeyboardButton(STRINGS[lang]['download_more'], callback_data="reset_menu")]
            ])

            with open(file_path, 'rb') as file_data:
                await context.bot.send_video(
                    chat_id=chat_id,
                    video=file_data,
                    caption=f"✅ **{title[:60]}**\n📌 Source: {platform}\n\n🤖 *Downloaded via Universal Bot*",
                    reply_markup=next_btn,
                    parse_mode='Markdown'
                )
            
            await status_msg.delete()

    except Exception as e:
        print(f"Error Details: {e}") # টার্মিনালে আসল এরর দেখার জন্য
        err_str = str(e)
        if "File is larger than" in err_str or "max_filesize" in err_str:
            await status_msg.edit_text(STRINGS[lang]['file_too_large'])
        else:
            await status_msg.edit_text(STRINGS[lang]['download_error'])

    finally:
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass

async def reset_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "reset_menu":
        user_name = query.from_user.first_name
        lang = context.user_data.get('lang', 'bn')
        welcome_text = STRINGS[lang]['welcome'].format(name=user_name)
        await query.message.reply_text(welcome_text, reply_markup=get_main_keyboard(lang), parse_mode='Markdown')

def main():
    print("🚀 ডাউনলোডার বট চালু হচ্ছে...")
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CallbackQueryHandler(platform_callback, pattern="^platform_"))
    app.add_handler(CallbackQueryHandler(language_callback, pattern="^(open_lang_menu|setlang_)"))
    app.add_handler(CallbackQueryHandler(reset_callback, pattern="^reset_menu$"))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("✅ বট সফলভাবে সচল হয়েছে!")
    app.run_polling()

if __name__ == '__main__':
    main()
