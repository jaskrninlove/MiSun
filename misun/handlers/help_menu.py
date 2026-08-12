from __future__ import annotations

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..utils.access import check_access


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await check_access(update, context):
        return

    await update.message.reply_text(constants.help_message(), parse_mode=ParseMode.HTML)