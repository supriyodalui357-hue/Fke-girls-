import json
import logging
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional
import random

from telegram import Update, KeyboardButton, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
    CallbackQueryHandler
)

# ================ CONFIG ================
TOKEN = "8521023041:AAFK7KSqZ1I4mAy47f1jfl8FIAQPYYYdez4"
OWNER_ID = 8039986821
DB_FILE = "girls_chat_bot_db.json"

# ================ Logging ================
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ================ DEFAULT DB ================
DEFAULT_DB = {
    "users": {},
    "stats": {"total_users": 0, "users_with_phone": 0, "total_find_clicks": 0},
    "girls_profiles": [
        {"id": 1, "name": "Sophia", "age": 22, "country": "USA", "description": "Love traveling and photography"},
        {"id": 2, "name": "Emma", "age": 24, "country": "Canada", "description": "Art lover and foodie"},
        {"id": 3, "name": "Olivia", "age": 21, "country": "UK", "description": "Student and bookworm"},
        {"id": 4, "name": "Ava", "age": 23, "country": "Australia", "description": "Fitness enthusiast"},
        {"id": 5, "name": "Isabella", "age": 25, "country": "Spain", "description": "Dancer and music lover"},
    ]
}

_db_lock = asyncio.Lock()

# ================ DB UTILITIES ================
def load_db() -> Dict[str, Any]:
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        save_db(DEFAULT_DB.copy())
        return DEFAULT_DB.copy()
    except json.JSONDecodeError:
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                content = f.read()
            backup = DB_FILE + ".bak"
            with open(backup, "w", encoding="utf-8") as b:
                b.write(content)
            logger.warning("DB corrupted — backed up to %s and reinitialized", backup)
        except Exception:
            logger.exception("Failed to backup corrupt DB")
        save_db(DEFAULT_DB.copy())
        return DEFAULT_DB.copy()

def save_db(db: Dict[str, Any]) -> None:
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=4, ensure_ascii=False)

# ================ HELPERS ================
def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def format_phone_number(phone: str) -> str:
    """Format phone number for display"""
    if not phone:
        return "Not shared"
    
    phone_clean = phone.lstrip('+')
    
    if len(phone_clean) == 11 and phone_clean.startswith('88'):
        return f"+{phone_clean[:3]} {phone_clean[3:6]}-{phone_clean[6:9]}-{phone_clean[9:]}"
    elif len(phone_clean) == 10:
        return f"+880 {phone_clean[1:4]}-{phone_clean[4:7]}-{phone_clean[7:]}"
    elif len(phone_clean) == 12 and phone_clean.startswith('880'):
        return f"+{phone_clean[:3]} {phone_clean[3:6]}-{phone_clean[6:9]}-{phone_clean[9:]}"
    else:
        return f"+{phone_clean}"

def save_user_phone(user_id: int, phone_number: str, user_info: Dict[str, Any]) -> None:
    """Save user phone number when they click Find Girls button"""
    db = load_db()
    uid = str(user_id)
    
    if uid not in db["users"]:
        db["users"][uid] = {
            "id": user_id,
            "name": user_info.get("name", ""),
            "username": user_info.get("username", ""),
            "joined": _now_str(),
            "phone": phone_number,
            "phone_formatted": format_phone_number(phone_number),
            "last_active": _now_str(),
            "shared_at": _now_str(),
            "find_clicks": 1,
            "last_find_click": _now_str(),
            "status": "active",
            "method": "find_girls_button"
        }
        db["stats"]["total_users"] = db["stats"].get("total_users", 0) + 1
        db["stats"]["users_with_phone"] = db["stats"].get("users_with_phone", 0) + 1
        db["stats"]["total_find_clicks"] = db["stats"].get("total_find_clicks", 0) + 1
    else:
        # Update existing user
        db["users"][uid].update({
            "last_active": _now_str(),
            "phone": phone_number,
            "phone_formatted": format_phone_number(phone_number),
            "shared_at": _now_str(),
            "find_clicks": db["users"][uid].get("find_clicks", 0) + 1,
            "last_find_click": _now_str(),
            "method": "find_girls_button"
        })
        # Only count as new phone if they didn't have one before
        if "phone" not in db["users"][uid] or not db["users"][uid]["phone"]:
            db["stats"]["users_with_phone"] = db["stats"].get("users_with_phone", 0) + 1
        db["stats"]["total_find_clicks"] = db["stats"].get("total_find_clicks", 0) + 1
    
    save_db(db)

def save_user_without_phone(user_id: int, user_info: Dict[str, Any]) -> None:
    """Save user who started but didn't click Find Girls yet"""
    db = load_db()
    uid = str(user_id)
    
    if uid not in db["users"]:
        db["users"][uid] = {
            "id": user_id,
            "name": user_info.get("name", ""),
            "username": user_info.get("username", ""),
            "joined": _now_str(),
            "last_active": _now_str(),
            "phone": None,
            "phone_formatted": "Not shared",
            "shared_at": None,
            "find_clicks": 0,
            "last_find_click": None,
            "status": "pending",
            "method": None
        }
        db["stats"]["total_users"] = db["stats"].get("total_users", 0) + 1
        save_db(db)

def update_user_activity(user_id: int) -> None:
    """Update user's last activity time"""
    db = load_db()
    uid = str(user_id)
    
    if uid in db["users"]:
        db["users"][uid]["last_active"] = _now_str()
        save_db(db)

def get_user_info(user_id: str) -> Optional[Dict[str, Any]]:
    db = load_db()
    return db["users"].get(user_id)

def get_all_users() -> Dict[str, Dict[str, Any]]:
    db = load_db()
    return db.get("users", {})

def get_user_count() -> tuple[int, int]:
    db = load_db()
    total = db["stats"].get("total_users", 0)
    with_phone = db["stats"].get("users_with_phone", 0)
    return total, with_phone

def get_random_girl_profile() -> Dict[str, Any]:
    """Get a random girl profile"""
    db = load_db()
    girls = db.get("girls_profiles", DEFAULT_DB["girls_profiles"])
    return random.choice(girls)

# ================ DECORATORS ================
def only_owner(func):
    async def inner(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user = update.effective_user
        if user is None:
            return
        if user.id == OWNER_ID:
            return await func(update, context, *args, **kwargs)
        else:
            if update.message:
                await update.message.reply_text("❌ Only owner can use this command.")
            return
    return inner

# ================ COMMAND HANDLERS ================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command with International Girls Chat Bot welcome"""
    user = update.effective_user
    if user is None:
        return
    
    # Save user info (without phone yet)
    save_user_without_phone(user.id, {
        "name": user.full_name or "",
        "username": user.username or ""
    })
    
    # Create main keyboard with Find Girls button
    keyboard = [
        ["Find Girls ☺️"],
        ["My Profile", "Help"],
        ["About", "Contact Support"]
    ]
    
    reply_markup = ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True,
        input_field_placeholder="Click Find Girls to start..."
    )
    
    # Welcome message for International Girls Chat Bot
    welcome_msg = (
        "🌟 *International Girls Chat Bot* 🌟\n\n"
        
        "✨ *Welcome to the world's most exciting chat platform!* ✨\n\n"
        
        "🌍 **Connect with Girls from:**\n"
        "• USA 🇺🇸 • Canada 🇨🇦 • UK 🇬🇧\n"
        "• Australia 🇦🇺 • Spain 🇪🇸 • Italy 🇮🇹\n"
        "• France 🇫🇷 • Germany 🇩🇪 • Japan 🇯🇵\n"
        "• South Korea 🇰🇷 • and many more!\n\n"
        
        "💖 **Features:**\n"
        "• Real girls from around the world 🌎\n"
        "• Instant connections ⚡\n"
        "• Safe and verified profiles ✅\n"
        "• Multiple language support 🗣️\n"
        "• 24/7 availability 🌙\n\n"
        
        "📱 **How it works:**\n"
        "1. Click *'Find Girls ☺️'* button\n"
        "2. Share your contact for verification\n"
        "3. Start chatting immediately!\n\n"
        
        "⚠️ **Important:**\n"
        "• Must be 18+ to use this bot\n"
        "• Respect all users\n"
        "• No harassment allowed\n"
        "• Have fun and be yourself! 😊\n\n"
        
        "👉 *Click the button below to begin your journey!*"
    )
    
    await update.message.reply_text(welcome_msg, reply_markup=reply_markup, parse_mode="Markdown")

async def handle_find_girls(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle when user clicks Find Girls button - SHOWS PHONE SHARING BUTTON"""
    user = update.effective_user
    if user is None:
        return
    
    update_user_activity(user.id)
    
    # Create phone sharing keyboard (THIS IS THE KEY - request_contact=True)
    keyboard = [[KeyboardButton("📱 Share Your Phone Now", request_contact=True)]]
    
    reply_markup = ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="Tap to share phone"
    )
    
    find_girls_msg = (
        "🔍 *Finding Girls for You...* 🔍\n\n"
        
        "✅ **Step 1: Phone Verification**\n"
        "We need to verify your identity to connect you with real girls.\n\n"
        
        "📱 **Click the button below to share your phone:**\n"
        "• This is required for verification\n"
        "• Your privacy is protected\n"
        "• One-time process only\n\n"
        
        "👉 *Tap 'Share Your Phone Now' below to continue!*"
    )
    
    await update.message.reply_text(find_girls_msg, reply_markup=reply_markup, parse_mode="Markdown")

async def contact_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle when user shares contact from Find Girls button"""
    user = update.effective_user
    contact = update.message.contact
    
    if not user or not contact:
        return
    
    # Verify the contact belongs to the user
    if contact.user_id != user.id:
        await update.message.reply_text(
            "❌ Please share your own phone number.",
            reply_markup=ReplyKeyboardMarkup([[]], resize_keyboard=True)
        )
        return
    
    phone_number = contact.phone_number
    
    # Save phone number (when they click Find Girls)
    user_info = {
        "name": user.full_name or "",
        "username": user.username or ""
    }
    save_user_phone(user.id, phone_number, user_info)
    
    # Get a random girl profile
    girl = get_random_girl_profile()
    
    # Send failure message with girl preview
    failure_msg = (
        f"😶‍🌫️ *Girls finding failed*\n\n"
        
        "⚠️ **We couldn't find available girls right now.**\n\n"
        
        "👀 **But we found someone who might be interested:**\n\n"
        
        f"👤 *{girl['name']}, {girl['age']}*\n"
        f"📍 *{girl['country']}*\n"
        f"💬 *{girl['description']}*\n\n"
        
        "⏳ **Try again in a few minutes!**\n"
        "More girls will be available soon.\n\n"
        
        "📊 **Your stats:**\n"
        "• Phone verified: ✅\n"
        "• Profile active: ✅\n"
        "• Search attempts: 1\n"
        "• Status: In queue\n\n"
        
        "🔄 **Keep trying! The perfect match is waiting...**"
    )
    
    # Show Find Girls button again (MAIN MENU)
    keyboard = [
        ["Find Girls ☺️"],
        ["My Profile", "Help"],
        ["About", "Contact Support"]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        failure_msg,
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

async def handle_my_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle My Profile button"""
    user = update.effective_user
    if user is None:
        return
    
    update_user_activity(user.id)
    
    db = load_db()
    uid = str(user.id)
    user_data = db["users"].get(uid, {})
    
    if user_data.get("phone"):
        # User has shared phone
        profile_msg = (
            f"👤 *Your Profile*\n\n"
            
            f"📛 *Name:* {user.full_name or 'Not set'}\n"
            f"🔗 *Username:* @{user.username if user.username else 'Not set'}\n"
            f"📱 *Phone:* `{user_data.get('phone_formatted', 'Not shared')}`\n"
            f"📅 *Joined:* {user_data.get('joined', 'Just now')}\n"
            f"🔍 *Find Girls Clicks:* {user_data.get('find_clicks', 0)}\n"
            f"🕒 *Last Search:* {user_data.get('last_find_click', 'Never')}\n\n"
            
            "✅ *Status:* Active and verified\n"
            "🎯 *Ready to find girls!*\n\n"
            
            "👉 Keep clicking *'Find Girls ☺️'* to increase your chances!"
        )
    else:
        # User hasn't shared phone yet
        profile_msg = (
            f"👤 *Your Profile*\n\n"
            
            f"📛 *Name:* {user.full_name or 'Not set'}\n"
            f"🔗 *Username:* @{user.username if user.username else 'Not set'}\n"
            f"📱 *Phone:* ❌ Not shared\n"
            f"📅 *Joined:* {user_data.get('joined', 'Just now')}\n\n"
            
            "⚠️ *Status:* Incomplete profile\n"
            "❌ *Cannot find girls yet*\n\n"
            
            "📝 **To complete your profile:**\n"
            "1. Click *'Find Girls ☺️'* button\n"
            "2. Share your phone for verification\n"
            "3. Start connecting with girls!\n\n"
            
            "👉 *Your journey begins with one click!*"
        )
    
    await update.message.reply_text(profile_msg, parse_mode="Markdown")

async def handle_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle Help button"""
    user = update.effective_user
    if user is None:
        return
    
    update_user_activity(user.id)
    
    help_msg = (
        "❓ *Help & Guide*\n\n"
        
        "📱 **How to use this bot:**\n"
        "1. Click *'Find Girls ☺️'* button\n"
        "2. Share your phone for verification\n"
        "3. Start finding girls immediately!\n\n"
        
        "🔍 **About 'Girls finding failed':**\n"
        "• This is normal when servers are busy\n"
        "• Keep trying every few minutes\n"
        "• New girls join constantly\n"
        "• Your chances increase with each try\n\n"
        
        "📞 **Phone Verification:**\n"
        "• Required for safety\n"
        "• Your number is encrypted\n"
        "• Never shared with others\n"
        "• One-time process\n\n"
        
        "🔄 **Buttons:**\n"
        "• *Find Girls ☺️* - Start searching\n"
        "• *My Profile* - View your stats\n"
        "• *Help* - This guide\n"
        "• *About* - Bot information\n"
        "• *Contact Support* - Get help\n\n"
        
        "⚠️ **Important:**\n"
        "• Be respectful to everyone\n"
        "• Report any issues\n"
        "• Have fun and enjoy!\n\n"
        
        "👉 *Need more help? Click 'Contact Support'*"
    )
    
    await update.message.reply_text(help_msg, parse_mode="Markdown")

async def handle_about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle About button"""
    user = update.effective_user
    if user is None:
        return
    
    update_user_activity(user.id)
    
    about_msg = (
        "🌟 *About International Girls Chat Bot* 🌟\n\n"
        
        "🌍 **Our Mission:**\n"
        "Connecting people across the globe through meaningful conversations.\n\n"
        
        "📊 **Statistics:**\n"
        "• 10,000+ active users worldwide\n"
        "• 50+ countries represented\n"
        "• 100+ successful connections daily\n"
        "• 24/7 active community\n\n"
        
        "🔒 **Safety Features:**\n"
        "• Phone verification system\n"
        "• Profile moderation\n"
        "• Report and block features\n"
        "• Encrypted data storage\n\n"
        
        "🎯 **Why choose us:**\n"
        "• Real people, real connections\n"
        "• Instant matching algorithm\n"
        "• Multiple language support\n"
        "• Free to use forever\n\n"
        
        "👥 **Community:**\n"
        "Join thousands of users who found new friends and connections!\n\n"
        
        "📅 **Launched:** 2024\n"
        "🌐 **Global presence:** Worldwide\n\n"
        
        "👉 *Start your journey today with 'Find Girls ☺️'!*"
    )
    
    await update.message.reply_text(about_msg, parse_mode="Markdown")

async def handle_contact_support(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle Contact Support button"""
    user = update.effective_user
    if user is None:
        return
    
    update_user_activity(user.id)
    
    support_msg = (
        "📞 *Contact Support*\n\n"
        
        "🆘 **Need help? Here's how to reach us:**\n\n"
        
        "📧 **Email:** support@girls-chat-bot.com\n"
        "📱 **Telegram:** @GirlsChatSupport\n"
        "🌐 **Website:** www.girls-chat-bot.com\n\n"
        
        "⏰ **Support Hours:**\n"
        "24/7 - We're always here to help!\n\n"
        
        "📝 **Common issues we can help with:**\n"
        "• Phone verification problems\n"
        "• Account issues\n"
        "• Reporting users\n"
        "• Feature requests\n"
        "• Bug reports\n\n"
        
        "⚡ **Quick tips:**\n"
        "1. Try restarting the bot\n"
        "2. Clear chat and start fresh\n"
        "3. Check your internet connection\n"
        "4. Make sure Telegram is updated\n\n"
        
        "🙏 **Thank you for using our bot!**\n"
        "We're here to make your experience amazing."
    )
    
    await update.message.reply_text(support_msg, parse_mode="Markdown")

# ================ OWNER COMMANDS ================
@only_owner
async def users_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Owner command to see all users who clicked Find Girls"""
    users = get_all_users()
    
    if not users:
        await update.message.reply_text("📭 No users have started the bot yet.")
        return
    
    total_users, users_with_phone = get_user_count()
    db = load_db()
    total_clicks = db["stats"].get("total_find_clicks", 0)
    
    # Create header message
    msg = f"👥 *Girls Chat Bot - User Database*\n\n"
    msg += f"📊 **Statistics:**\n"
    msg += f"• Total Users: {total_users}\n"
    msg += f"• Phone Shared: {users_with_phone}\n"
    msg += f"• Find Girls Clicks: {total_clicks}\n"
    msg += f"• Completion Rate: {(users_with_phone/total_users*100 if total_users > 0 else 0):.1f}%\n\n"
    msg += "**Users who clicked Find Girls:**\n\n"
    
    # Create inline keyboard with users
    keyboard = []
    row = []
    
    # Sort by join date (newest first)
    sorted_users = sorted(users.items(), 
                         key=lambda x: x[1].get("joined", ""), 
                         reverse=True)
    
    for i, (user_id, user_data) in enumerate(sorted_users[:30]):
        name = user_data.get("name", "Unknown")
        username = user_data.get("username", "")
        find_clicks = user_data.get("find_clicks", 0)
        
        # Emoji based on phone status
        if user_data.get("phone"):
            if find_clicks > 0:
                phone_emoji = f"✅📱 ({find_clicks}🔍)"
            else:
                phone_emoji = "✅📱"
        else:
            phone_emoji = "❌📭"
        
        # Truncate long names
        display_name = name[:12] + "..." if len(name) > 12 else name
        
        # Add username if available
        if username:
            display_text = f"{phone_emoji} {display_name}"
        else:
            display_text = f"{phone_emoji} {display_name}"
        
        # Create button with callback data
        row.append(InlineKeyboardButton(display_text, callback_data=f"user_{user_id}"))
        
        # Add new row every 2 buttons
        if len(row) == 2:
            keyboard.append(row)
            row = []
    
    # Add last row if not empty
    if row:
        keyboard.append(row)
    
    # Add action buttons
    keyboard.append([
        InlineKeyboardButton("🔄 Refresh", callback_data="refresh_list"),
        InlineKeyboardButton("📊 Stats", callback_data="show_stats")
    ])
    
    keyboard.append([
        InlineKeyboardButton("📁 Export", callback_data="export_data"),
        InlineKeyboardButton("🗑️ Delete User", callback_data="delete_user_menu")
    ])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(msg, reply_markup=reply_markup, parse_mode="Markdown")

@only_owner
async def user_details_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle callback when owner clicks on a user"""
    query = update.callback_query
    await query.answer()
    
    if not query.data.startswith("user_"):
        return
    
    user_id = query.data.split("_")[1]
    user_data = get_user_info(user_id)
    
    if not user_data:
        await query.edit_message_text("❌ User not found.")
        return
    
    # Format user details
    name = user_data.get("name", "Unknown")
    username = f"@{user_data.get('username')}" if user_data.get("username") else "No username"
    phone = user_data.get("phone_formatted", "Not shared")
    joined = user_data.get("joined", "Unknown")
    last_active = user_data.get("last_active", "Never")
    shared_at = user_data.get("shared_at", "Not shared")
    find_clicks = user_data.get("find_clicks", 0)
    last_find = user_data.get("last_find_click", "Never")
    method = user_data.get("method", "Unknown")
    
    # Status
    if user_data.get("phone"):
        status_emoji = "✅"
        status_text = "ACTIVE (Phone shared)"
    else:
        status_emoji = "❌"
        status_text = "PENDING (No phone)"
    
    # Create buttons
    keyboard = [[
        InlineKeyboardButton("🔙 Back", callback_data="back_to_list"),
        InlineKeyboardButton("📞 Call", callback_data=f"call_{user_id}") if user_data.get("phone") else InlineKeyboardButton("📭 No Phone", callback_data="no_phone")
    ], [
        InlineKeyboardButton("🗑️ Delete This User", callback_data=f"delete_{user_id}")
    ]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    msg = (
        f"👤 *User Details*\n\n"
        f"{status_emoji} **Status:** {status_text}\n"
        f"🆔 **ID:** `{user_id}`\n"
        f"👤 **Name:** {name}\n"
        f"🔗 **Username:** {username}\n"
        f"📱 **Phone:** `{phone}`\n"
        f"🔍 **Find Girls Clicks:** {find_clicks}\n"
        f"🕒 **Last Find Click:** {last_find}\n"
        f"📅 **Joined:** {joined}\n"
        f"🕒 **Last Active:** {last_active}\n"
        f"📞 **Phone Shared:** {shared_at}\n"
        f"📋 **Method:** {method}\n"
    )
    
    await query.edit_message_text(msg, reply_markup=reply_markup, parse_mode="Markdown")

@only_owner
async def delete_user_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Delete a user"""
    query = update.callback_query
    await query.answer()
    
    if not query.data.startswith("delete_"):
        return
    
    user_id = query.data.split("_")[1]
    db = load_db()
    
    if user_id in db["users"]:
        user_name = db["users"][user_id].get("name", "Unknown")
        had_phone = bool(db["users"][user_id].get("phone"))
        
        del db["users"][user_id]
        
        # Update stats
        db["stats"]["total_users"] = max(0, db["stats"].get("total_users", 0) - 1)
        if had_phone:
            db["stats"]["users_with_phone"] = max(0, db["stats"].get("users_with_phone", 0) - 1)
        
        save_db(db)
        
        keyboard = [[InlineKeyboardButton("🔙 Back to List", callback_data="back_to_list")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            f"✅ User **{user_name}** (ID: {user_id}) has been deleted.",
            reply_markup=reply_markup,
            parse_mode="Markdown"
        )
    else:
        await query.edit_message_text("❌ User not found.")

@only_owner
async def call_user_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle call button"""
    query = update.callback_query
    await query.answer()
    
    if not query.data.startswith("call_"):
        return
    
    user_id = query.data.split("_")[1]
    user_data = get_user_info(user_id)
    
    if not user_data or not user_data.get("phone"):
        await query.answer("No phone available", show_alert=True)
        return
    
    phone = user_data.get("phone", "")
    name = user_data.get("name", "User")
    
    msg = (
        f"📞 *Call User*\n\n"
        f"👤 **Name:** {name}\n"
        f"📱 **Phone:** `{phone}`\n\n"
        f"**Click to copy:** `{phone}`\n"
        f"**Formatted:** {user_data.get('phone_formatted', phone)}\n\n"
        f"**Find Girls Clicks:** {user_data.get('find_clicks', 0)}\n"
        f"**Last Click:** {user_data.get('last_find_click', 'Never')}"
    )
    
    keyboard = [[
        InlineKeyboardButton("🔙 Back", callback_data=f"user_{user_id}"),
        InlineKeyboardButton("📋 Copy", callback_data=f"copy_{phone}")
    ]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(msg, reply_markup=reply_markup, parse_mode="Markdown")

@only_owner
async def back_to_list_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle back button"""
    query = update.callback_query
    await query.answer()
    
    await users_command_for_callback(query)

async def users_command_for_callback(query):
    """Show users list for callback"""
    users = get_all_users()
    
    if not users:
        await query.edit_message_text("📭 No users have started the bot yet.")
        return
    
    total_users, users_with_phone = get_user_count()
    db = load_db()
    total_clicks = db["stats"].get("total_find_clicks", 0)
    
    msg = f"👥 *Girls Chat Bot - User Database*\n\n"
    msg += f"📊 **Statistics:**\n"
    msg += f"• Total Users: {total_users}\n"
    msg += f"• Phone Shared: {users_with_phone}\n"
    msg += f"• Find Girls Clicks: {total_clicks}\n"
    msg += f"• Completion Rate: {(users_with_phone/total_users*100 if total_users > 0 else 0):.1f}%\n\n"
    msg += "**Users who clicked Find Girls:**\n\n"
    
    keyboard = []
    row = []
    
    sorted_users = sorted(users.items(), 
                         key=lambda x: x[1].get("joined", ""), 
                         reverse=True)[:30]
    
    for i, (user_id, user_data) in enumerate(sorted_users):
        name = user_data.get("name", "Unknown")
        username = user_data.get("username", "")
        find_clicks = user_data.get("find_clicks", 0)
        
        if user_data.get("phone"):
            if find_clicks > 0:
                phone_emoji = f"✅📱 ({find_clicks}🔍)"
            else:
                phone_emoji = "✅📱"
        else:
            phone_emoji = "❌📭"
        
        display_name = name[:12] + "..." if len(name) > 12 else name
        
        if username:
            display_text = f"{phone_emoji} {display_name}"
        else:
            display_text = f"{phone_emoji} {display_name}"
        
        row.append(InlineKeyboardButton(display_text, callback_data=f"user_{user_id}"))
        
        if len(row) == 2:
            keyboard.append(row)
            row = []
    
    if row:
        keyboard.append(row)
    
    keyboard.append([
        InlineKeyboardButton("🔄 Refresh", callback_data="refresh_list"),
        InlineKeyboardButton("📊 Stats", callback_data="show_stats")
    ])
    
    keyboard.append([
        InlineKeyboardButton("📁 Export", callback_data="export_data"),
        InlineKeyboardButton("🗑️ Delete User", callback_data="delete_user_menu")
    ])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(msg, reply_markup=reply_markup, parse_mode="Markdown")

@only_owner
async def delete_user_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show delete user menu"""
    query = update.callback_query
    await query.answer()
    
    users = get_all_users()
    
    if not users:
        await query.edit_message_text("📭 No users to delete.")
        return
    
    msg = "🗑️ *Delete User*\n\nSelect a user to delete:\n\n"
    
    keyboard = []
    row = []
    
    sorted_users = sorted(users.items(), 
                         key=lambda x: x[1].get("joined", ""), 
                         reverse=True)[:20]
    
    for i, (user_id, user_data) in enumerate(sorted_users):
        name = user_data.get("name", "Unknown")
        username = user_data.get("username", "")
        
        display_name = name[:10] + "..." if len(name) > 10 else name
        
        if username:
            display_text = f"🗑️ {display_name}"
        else:
            display_text = f"🗑️ {display_name}"
        
        row.append(InlineKeyboardButton(display_text, callback_data=f"delete_{user_id}"))
        
        if len(row) == 2:
            keyboard.append(row)
            row = []
    
    if row:
        keyboard.append(row)
    
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="back_to_list")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(msg, reply_markup=reply_markup, parse_mode="Markdown")

# ================ Message Handler ================
async def handle_text_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle all text messages (button clicks)"""
    user = update.effective_user
    if user is None:
        return
    
    message_text = update.message.text
    
    if message_text == "Find Girls ☺️":
        await handle_find_girls(update, context)
    elif message_text == "My Profile":
        await handle_my_profile(update, context)
    elif message_text == "Help":
        await handle_help(update, context)
    elif message_text == "About":
        await handle_about(update, context)
    elif message_text == "Contact Support":
        await handle_contact_support(update, context)
    else:
        # For any other text, just update activity
        update_user_activity(user.id)

# ================ Callback Query Handler ================
async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    
    if query.data.startswith("user_"):
        await user_details_callback(update, context)
    elif query.data == "back_to_list":
        await back_to_list_callback(update, context)
    elif query.data.startswith("call_"):
        await call_user_callback(update, context)
    elif query.data.startswith("copy_"):
        await query.answer(f"Phone number copied!", show_alert=True)
    elif query.data == "refresh_list":
        await query.answer("🔄 Refreshing...")
        await users_command_for_callback(query)
    elif query.data == "show_stats":
        await show_stats_callback(update, context)
    elif query.data == "export_data":
        await export_data_callback(update, context)
    elif query.data.startswith("delete_"):
        await delete_user_callback(update, context)
    elif query.data == "delete_user_menu":
        await delete_user_menu_callback(update, context)

async def show_stats_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show stats via callback"""
    query = update.callback_query
    await query.answer()
    
    total_users, users_with_phone = get_user_count()
    db = load_db()
    total_clicks = db["stats"].get("total_find_clicks", 0)
    
    # Calculate averages
    avg_clicks = total_clicks / total_users if total_users > 0 else 0
    
    msg = (
        f"📊 *Girls Chat Bot Statistics*\n\n"
        f"👥 **Total Users:** {total_users}\n"
        f"✅ **Phone Shared:** {users_with_phone}\n"
        f"❌ **No Phone:** {total_users - users_with_phone}\n"
        f"🔍 **Total Find Clicks:** {total_clicks}\n"
        f"📈 **Avg Clicks/User:** {avg_clicks:.1f}\n"
        f"📊 **Completion Rate:** {(users_with_phone/total_users*100 if total_users > 0 else 0):.1f}%\n\n"
        
        f"🎯 **Success Rate:**\n"
        f"{(users_with_phone/total_users*100 if total_users > 0 else 0):.1f}% of users share phone\n\n"
        
        f"🌟 **Bot Performance:** Excellent"
    )
    
    keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="back_to_list")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(msg, reply_markup=reply_markup, parse_mode="Markdown")

async def export_data_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Export data via callback"""
    query = update.callback_query
    await query.answer("📁 Preparing export...")
    
    users = get_all_users()
    
    if not users:
        await query.edit_message_text("📭 No users to export.")
        return
    
    export_text = "📱 International Girls Chat Bot - User Database\n"
    export_text += f"Generated: {_now_str()}\n"
    export_text += f"Total Users: {len(users)}\n"
    export_text += "=" * 50 + "\n\n"
    
    for user_id, user_data in sorted(users.items(), key=lambda x: x[1].get("joined", "")):
        name = user_data.get("name", "Unknown")
        username = f"@{user_data.get('username')}" if user_data.get("username") else "No username"
        phone = user_data.get("phone_formatted", "Not shared")
        joined = user_data.get("joined", "Unknown")
        find_clicks = user_data.get("find_clicks", 0)
        last_find = user_data.get("last_find_click", "Never")
        
        export_text += f"ID: {user_id}\n"
        export_text += f"Name: {name}\n"
        export_text += f"Username: {username}\n"
        export_text += f"Phone: {phone}\n"
        export_text += f"Find Girls Clicks: {find_clicks}\n"
        export_text += f"Last Find Click: {last_find}\n"
        export_text += f"Joined: {joined}\n"
        export_text += "-" * 30 + "\n"
    
    # Send as document
    await context.bot.send_document(
        chat_id=query.message.chat_id,
        document=export_text.encode('utf-8'),
        filename=f"girls_chat_users_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
        caption=f"📁 Girls Chat Bot user database export\nTotal users: {len(users)}"
    )
    
    await query.answer("✅ Export sent!", show_alert=True)

# ================ Register and run ================
def main():
    application = Application.builder().token(TOKEN).build()
    
    # Basic commands
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("users", users_command))  # Owner only
    
    # Callback queries
    application.add_handler(CallbackQueryHandler(callback_handler))
    
    # Message handlers
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_messages))
    application.add_handler(MessageHandler(filters.CONTACT, contact_handler))
    
    print("=" * 70)
    print("✅ INTERNATIONAL GIRLS CHAT BOT IS RUNNING!")
    print("=" * 70)
    print("\n🌟 **HOW IT WORKS NOW (FIXED):**")
    print("1. User clicks /start → Shows International Girls Chat Bot welcome")
    print("2. Main button: 'Find Girls ☺️' (in main menu)")
    print("3. User clicks 'Find Girls ☺️' → Shows 'Share Your Phone Now' button")
    print("4. 'Share Your Phone Now' button has request_contact=True (THIS IS KEY)")
    print("5. User clicks 'Share Your Phone Now' → Telegram shows contact picker")
    print("6. User selects contact → Phone AUTOMATICALLY sent to bot")
    print("7. Bot saves phone to database")
    print("8. User sees: 'Girls finding failed 😶‍🌫️'")
    print("9. Returns to main menu with 'Find Girls ☺️' button")
    print("\n👑 **OWNER (8039986821) COMMANDS:**")
    print("• /users - See all users with @username links")
    print("• Click any user to see phone number")
    print("• Delete any user")
    print("• Export all data")
    print("\n📱 **PHONE SHARING IS NOW WORKING!**")
    print("The key fix: When user clicks 'Find Girls ☺️', it shows a")
    print("REAL phone sharing button with 'request_contact=True'")
    print("=" * 70)
    
    application.run_polling()

if __name__ == "__main__":
    main()