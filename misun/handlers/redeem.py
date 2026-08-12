from __future__ import annotations

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..storage import Store
from ..utils.access import check_access


async def redeem_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    store: Store = context.bot_data["store"]
    user = update.effective_user

    if not await check_access(update, context):
        return

    if not context.args:
        await update.message.reply_text(constants.redeem_usage(), parse_mode=ParseMode.HTML)
        return

    code = context.args[0].strip().upper()
    status, credits, new_balance = await store.redeem_coupon(code, user.id)

    if status == "invalid":
        await update.message.reply_text(constants.redeem_invalid(), parse_mode=ParseMode.HTML)
    elif status == "already_used":
        await update.message.reply_text(constants.redeem_already_used(), parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(
            constants.redeem_success(credits, new_balance), parse_mode=ParseMode.HTML
        )