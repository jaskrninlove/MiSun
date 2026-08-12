from __future__ import annotations

import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..config import Settings
from ..storage import Store

log = logging.getLogger(__name__)


async def report_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    query = update.callback_query
    promo_id = query.data.removeprefix("report_")
    user = query.from_user

    result = await store.add_report(promo_id, user.id)

    if result is None:
        await query.answer(constants.report_gone(), show_alert=True)
        return
    if result == "already_reported":
        await query.answer(constants.report_already(), show_alert=True)
        return

    count = result
    if count < constants.REPORT_THRESHOLD:
        await query.answer(constants.report_recorded(count), show_alert=False)
        return

    # Threshold hit — remove the post and notify the owner.
    promo = await store.get_promo(promo_id)
    await store.mark_promo_removed(promo_id)

    try:
        await context.bot.delete_message(
            chat_id=settings.promo_channel_id, message_id=promo["channel_message_id"]
        )
    except Exception:
        log.exception("Failed to delete reported promo message.")

    await query.answer(constants.report_removed_alert(), show_alert=True)

    try:
        promoter = await context.bot.get_chat(promo["promoter_id"])
        promoter_label = f"@{promoter.username}" if promoter.username else str(promo["promoter_id"])
    except Exception:
        promoter_label = str(promo["promoter_id"])

    try:
        await context.bot.send_message(
            chat_id=settings.logger_group_id,
            text=constants.report_removed_log(promoter_label, promo.get("link"), count),
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        log.exception("Failed to log promo removal.")