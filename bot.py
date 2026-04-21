"""
FilePush Bot - Multi-File Distribution with Links
Owner uploads files, gets shareable links. Users click link to get file.
"""

import os
import json
import logging
import string
import random
from datetime import datetime
from pathlib import Path
from telegram import Update, KeyboardButton, ReplyKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

import config

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

PENDING_FILE = "pending_file_upload"
WATERMARK = "Shenzino"


def init_data_dirs():
    """Initialize data directories"""
    Path(config.DATA_DIR).mkdir(exist_ok=True)
    Path(config.FILES_DIR).mkdir(exist_ok=True)


def load_users() -> list:
    """Load users from JSON file"""
    if not os.path.exists(config.USERS_FILE):
        return []
    try:
        with open(config.USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []


def save_users(users: list):
    """Save users to JSON file"""
    with open(config.USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2, ensure_ascii=False)


def get_all_files() -> dict:
    """Get all stored files"""
    files_file = "data/files.json"
    if not os.path.exists(files_file):
        return {}
    try:
        with open(files_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return {}


def save_all_files(files: dict):
    """Save all files"""
    files_file = "data/files.json"
    with open(files_file, "w", encoding="utf-8") as f:
        json.dump(files, f, indent=2, ensure_ascii=False)


def clear_all_files():
    """Clear all stored files"""
    files = get_all_files()
    for file_code, file_data in files.items():
        if "file_path" in file_data:
            file_path = os.path.join(config.FILES_DIR, file_data["file_path"])
            if os.path.exists(file_path):
                os.remove(file_path)
    if os.path.exists("data/files.json"):
        os.remove("data/files.json")


def generate_code(length: int = 6) -> str:
    """Generate random code for file"""
    chars = string.ascii_uppercase + string.digits
    return ''.join(random.choice(chars) for _ in range(length))


def is_owner(update: Update) -> bool:
    """Check if user is owner"""
    return update.effective_user.id == config.OWNER_ID


def format_size(size_bytes: int) -> str:
    """Format file size in human readable format"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


async def notify_owner(context: ContextTypes.DEFAULT_TYPE, username: str, file_name: str, file_code: str):
    """Notify owner when user gets file"""
    try:
        await context.bot.send_message(
            chat_id=config.OWNER_ID,
            text=f"📤 <b>File Downloaded</b>\n\n"
                 f"👤 User: @{username}\n"
                 f"📄 File: <code>{file_name}</code>\n"
                 f"🔗 Code: <code>{file_code}</code>\n\n"
                 f"🔖 🔖 🔖 {WATERMARK} 🔖 🔖 🔖",
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Failed to notify owner: {e}")


async def track_download(context: ContextTypes.DEFAULT_TYPE, file_code: str, user_id: int, username: str):
    """Track file downloads"""
    files = get_all_files()
    if file_code in files:
        if "downloads" not in files[file_code]:
            files[file_code]["downloads"] = []
        files[file_code]["downloads"].append({
            "user_id": user_id,
            "username": username,
            "date": datetime.now().isoformat()
        })
        save_all_files(files)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command"""
    user = update.effective_user
    args = context.args
    
    if is_owner(update):
        keyboard = [
            [KeyboardButton("/push"), KeyboardButton("/clear")],
            [KeyboardButton("/stats"), KeyboardButton("/links")],
            [KeyboardButton("/allfiles")],
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        
        await update.message.reply_text(
            f"👋 <b>Owner Dashboard</b>\n\n"
            f"Welcome back, Owner!",
            parse_mode="HTML",
            reply_markup=reply_markup,
        )
        return
    
    users = load_users()
    user_id_str = str(user.id)
    
    is_new_user = True
    for u in users:
        if str(u["user_id"]) == user_id_str:
            is_new_user = False
            break
    
    if is_new_user:
        new_user = {
            "user_id": user.id,
            "username": user.username or "",
            "first_name": user.first_name or "",
            "last_name": user.last_name or "",
            "date_joined": datetime.now().isoformat(),
        }
        users.append(new_user)
        save_users(users)
        
        total_users = len(users)
        try:
            await context.bot.send_message(
                chat_id=config.OWNER_ID,
                text=f"🆕 <b>New user started the bot!</b>\n\n"
                     f"👤 Name: {user.first_name or 'N/A'}\n"
                     f"🔗 Username: @{user.username or 'Not set'}\n"
                     f"📊 Total users: <b>{total_users}</b>",
                parse_mode="HTML",
            )
        except Exception as e:
            logger.error(f"Failed to notify owner: {e}")
    
    if args and len(args) > 0:
        file_code = args[0]
        files = get_all_files()
        
        if file_code in files:
            file_data = files[file_code]
            file_id = file_data.get("file_id")
            file_name = file_data.get("file_name", "file")
            file_type = file_data.get("type", "document")
            file_size = file_data.get("file_size", 0)
            
            caption = f"📄 <b>{file_name}</b>\n\n✅ Here is your file!\n\n📦 Size: {format_size(file_size)}"
            
            try:
                if file_type == "photo":
                    await context.bot.send_photo(chat_id=user.id, photo=file_id, caption=caption, parse_mode="HTML")
                elif file_type == "video":
                    await context.bot.send_video(chat_id=user.id, video=file_id, caption=caption, parse_mode="HTML")
                elif file_type == "audio":
                    await context.bot.send_audio(chat_id=user.id, audio=file_id, caption=caption, parse_mode="HTML")
                else:
                    await context.bot.send_document(chat_id=user.id, document=file_id, caption=caption, parse_mode="HTML")
                
                await track_download(context, file_code, user.id, user.username or user.first_name or "User")
                await notify_owner(context, user.username or user.first_name or "User", file_name, file_code)
            except Exception as e:
                logger.error(f"Error sending file: {e}")
                await update.message.reply_text("❌ Error delivering file. Please try again later.")
            return
        
        await update.message.reply_text("❌ <b>Invalid link!</b>\n\nThis link is not valid or has expired.", parse_mode="HTML")
        return
    
    await update.message.reply_text(
        "👋 <b>Welcome!</b>\n\n"
        "📋 Click on the link in the channel to get the file.",
        parse_mode="HTML",
    )


async def push_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /push command - owner only"""
    if not is_owner(update):
        await update.message.reply_text("⛔ This command is only for the owner.")
        return
    
    context.user_data[PENDING_FILE] = True
    
    keyboard = [[KeyboardButton("/cancel")]]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        "📤 <b>Upload File</b>\n\n"
        "Send me the file you want to distribute.\n"
        "I'll give you a shareable link.",
        parse_mode="HTML",
        reply_markup=reply_markup,
    )


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /cancel command"""
    if is_owner(update):
        context.user_data[PENDING_FILE] = False
        await update.message.reply_text(
            "❌ Upload cancelled.",
            reply_markup=ReplyKeyboardMarkup(
                [[KeyboardButton("/start")]], resize_keyboard=True
            ),
        )


async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /clear command - owner only"""
    if not is_owner(update):
        await update.message.reply_text("⛔ This command is only for the owner.")
        return
    
    clear_all_files()
    logger.info(f"All files cleared by owner")
    
    keyboard = [
        [KeyboardButton("/push"), KeyboardButton("/clear")],
        [KeyboardButton("/stats"), KeyboardButton("/links")],
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        "✅ <b>All Files Cleared</b>\n\nAll files have been removed.",
        parse_mode="HTML",
        reply_markup=reply_markup,
    )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /stats command - owner only"""
    if not is_owner(update):
        await update.message.reply_text("⛔ This command is only for the owner.")
        return
    
    users = load_users()
    total_users = len(users)
    
    files = get_all_files()
    total_files = len(files)
    total_downloads = sum(len(f.get("downloads", [])) for f in files.values())
    
    today = datetime.now().date()
    new_today = sum(1 for u in users if datetime.fromisoformat(u["date_joined"]).date() == today)
    
    keyboard = [
        [KeyboardButton("/push"), KeyboardButton("/clear")],
        [KeyboardButton("/stats"), KeyboardButton("/links")],
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        "📊 <b>Bot Statistics</b>\n\n"
        f"👥 Total Users: <b>{total_users}</b>\n"
        f"📁 Total Files: <b>{total_files}</b>\n"
        f"📥 Total Downloads: <b>{total_downloads}</b>\n"
        f"📅 New Today: <b>{new_today}</b>",
        parse_mode="HTML",
        reply_markup=reply_markup,
    )


async def links_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /links command - owner only"""
    if not is_owner(update):
        await update.message.reply_text("⛔ This command is only for the owner.")
        return
    
    files = get_all_files()
    
    if not files:
        await update.message.reply_text("📭 No files uploaded yet.\n\nUse /push to upload a file.", parse_mode="HTML")
        return
    
    text = "🔗 <b>Share Links</b>\n\n"
    for code, data in files.items():
        file_name = data.get("file_name", "Unknown")
        downloads = len(data.get("downloads", []))
        share_link = f"t.me/{context.bot.username}?start={code}"
        text += f"📄 <code>{file_name}</code>\n"
        text += f"📥 Downloads: {downloads}\n"
        text += f"🔗 <code>{share_link}</code>\n\n"
    
    keyboard = [
        [KeyboardButton("/push"), KeyboardButton("/clear")],
        [KeyboardButton("/stats"), KeyboardButton("/links")],
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(text, parse_mode="HTML", reply_markup=reply_markup)


async def allfiles_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /allfiles command - owner only"""
    if not is_owner(update):
        await update.message.reply_text("⛔ This command is only for the owner.")
        return
    
    files = get_all_files()
    
    if not files:
        await update.message.reply_text("📭 No files uploaded yet.\n\nUse /push to upload a file.", parse_mode="HTML")
        return
    
    text = "📁 <b>All Files</b>\n\n"
    for code, data in files.items():
        file_name = data.get("file_name", "Unknown")
        file_size = data.get("file_size", 0)
        downloads = len(data.get("downloads", []))
        text += f"📄 <code>{file_name}</code>\n"
        text += f"📦 Size: {format_size(file_size)}\n"
        text += f"📥 Downloads: {downloads}\n"
        text += f"🔑 Code: <code>{code}</code>\n\n"
    
    keyboard = [
        [KeyboardButton("/push"), KeyboardButton("/clear")],
        [KeyboardButton("/stats"), KeyboardButton("/links")],
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(text, parse_mode="HTML", reply_markup=reply_markup)


async def handle_file_upload(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle file upload from owner"""
    if not is_owner(update):
        return
    
    if not context.user_data.get(PENDING_FILE):
        return
    
    context.user_data[PENDING_FILE] = False
    
    message = update.message
    
    try:
        file_id = None
        file_name = None
        file_size = 0
        file_type = "document"
        
        if message.document:
            doc = message.document
            file_id = doc.file_id
            file_name = doc.file_name or f"file_{doc.file_id}"
            file_size = doc.file_size
            file_type = "document"
            
        elif message.photo:
            photo = message.photo[-1]
            file_id = photo.file_id
            file_name = f"photo_{photo.file_id}.jpg"
            file_size = photo.file_size
            file_type = "photo"
            
        elif message.video:
            video = message.video
            file_id = video.file_id
            ext = os.path.splitext(video.file_name or "")[1] or ".mp4"
            file_name = video.file_name or f"video_{video.file_id}{ext}"
            file_size = video.file_size
            file_type = "video"
            
        elif message.audio:
            audio = message.audio
            file_id = audio.file_id
            ext = os.path.splitext(audio.file_name or "")[1] or ".mp3"
            file_name = audio.file_name or f"audio_{audio.file_id}{ext}"
            file_size = audio.file_size
            file_type = "audio"
        
        if not file_id:
            context.user_data[PENDING_FILE] = True
            await update.message.reply_text("❌ Could not process file. Please try again.")
            return
        
        file_code = generate_code()
        
        files = get_all_files()
        files[file_code] = {
            "file_name": file_name,
            "file_id": file_id,
            "file_size": file_size,
            "type": file_type,
            "upload_date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "uploaded_by": update.effective_user.id,
            "downloads": [],
        }
        save_all_files(files)
        logger.info(f"File uploaded: {file_name} (code: {file_code})")
        
        share_link = f"t.me/{context.bot.username}?start={file_code}"
        
        keyboard = [
            [KeyboardButton("/push"), KeyboardButton("/clear")],
            [KeyboardButton("/stats"), KeyboardButton("/links")],
        ]
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        
        await update.message.reply_text(
            f"✅ <b>File Uploaded!</b>\n\n"
            f"📄 File: <code>{file_name}</code>\n"
            f"📦 Size: {format_size(file_size)}\n\n"
            f"🔗 <b>Share Link:</b>\n"
            f"<code>{share_link}</code>\n\n"
            f"Users can also use /start {file_code}",
            parse_mode="HTML",
            reply_markup=reply_markup,
        )
            
    except Exception as e:
        logger.error(f"Error handling file upload: {e}", exc_info=True)
        context.user_data[PENDING_FILE] = True
        await update.message.reply_text(f"❌ Error: {str(e)}")


def main():
    """Run the bot"""
    init_data_dirs()
    
    application = Application.builder().token(config.BOT_TOKEN).build()
    
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("push", push_command))
    application.add_handler(CommandHandler("cancel", cancel_command))
    application.add_handler(CommandHandler("clear", clear_command))
    application.add_handler(CommandHandler("stats", stats_command))
    application.add_handler(CommandHandler("links", links_command))
    application.add_handler(CommandHandler("allfiles", allfiles_command))
    
    file_filter = (
        filters.Document.ALL | 
        filters.PHOTO | 
        filters.VIDEO | 
        filters.AUDIO
    )
    
    application.add_handler(MessageHandler(file_filter, handle_file_upload))
    
    logger.info("Bot started!")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()