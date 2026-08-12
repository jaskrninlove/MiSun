from __future__ import annotations

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..config import Settings
from ..storage import Store
from .gate import is_subscribed


async def check_access(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """
    Runs ban + join-gate checks for a command handler. Sends the appropriate
    message itself if access is denied — callers should just `return` on False.
    """
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    user = update.effective_user

    if await store.is_banned(user.id):
        await update.effective_message.reply_text(
            constants.banned_message(), parse_mode=ParseMode.HTML
        )
        return False

    if not await is_subscribed(context.bot, settings.promo_channel_id, user.id):
        from ..handlers.start import send_join_gate  # local import avoids a cycle

        await send_join_gate(update, context)
        return False

    return True