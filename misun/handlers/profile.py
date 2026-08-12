from __future__ import annotations

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..storage import Store
from ..utils.access import check_access


async def profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    store: Store = context.bot_data["store"]
    user = update.effective_user

    if not await check_access(update, context):
        return

    data = await store.get_user(user.id)
    if data is None:
        await update.message.reply_text(
            f'{constants.pe("check")} Send /start first to create your profile.',
            parse_mode=ParseMode.HTML,
        )
        return

    data["cooldown_minutes_left"] = await store.cooldown_minutes_left(user.id)
    await update.message.reply_text(
        constants.profile_message(user, data), parse_mode=ParseMode.HTML
    )