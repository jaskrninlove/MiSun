from __future__ import annotations

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..config import Settings
from ..storage import Store
from ..utils.access import check_access


async def invite_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    user = update.effective_user

    if not await check_access(update, context):
        return

    user_data = await store.get_user(user.id)
    referral_count = user_data.get("referral_count", 0) if user_data else 0
    referral_link = f"https://t.me/{settings.bot_username}?start=ref_{user.id}"
    await update.message.reply_text(
        constants.invite_message(referral_link, referral_count), parse_mode=ParseMode.HTML
    )