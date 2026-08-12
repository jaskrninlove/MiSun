from __future__ import annotations

import logging
import uuid

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..config import Settings
from ..keyboards import append_report_row, promo_post_keyboard
from ..storage import Store
from ..utils.access import check_access
from ..utils.linkcheck import find_promo_target

log = logging.getLogger(__name__)


def _normalize_link(link: str) -> str:
    return link.lower().rstrip("/")


async def _charge_and_get_status(store: Store, update: Update, user_id: int) -> tuple[str, int] | None:
    """Runs the credit/cooldown check and replies with the right error if it fails.
    Returns (status, value) if it's safe to proceed ("ok"), else None."""
    status, value = await store.try_start_promo(user_id)

    if status == "insufficient":
        await update.message.reply_text(
            constants.promo_insufficient_credits(value), parse_mode=ParseMode.HTML
        )
        return None
    if status == "cooldown":
        await update.message.reply_text(constants.promo_cooldown(value), parse_mode=ParseMode.HTML)
        return None
    if status == "not_found":
        await update.message.reply_text(constants.promo_usage(), parse_mode=ParseMode.HTML)
        return None
    return status, value


async def promote_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    user = update.effective_user
    source = update.message.reply_to_message

    if not await check_access(update, context):
        return

    # ---- Reply-to-message mode: post that exact message as-is ------------
    if source is not None:
        # Best-effort: look for a Telegram link inside the message so we can
        # dedup-check it. If there isn't one, we simply skip the dedup check —
        # a custom promotional message doesn't have to contain a plain link.
        probe_text = source.text or source.caption or ""
        target = await find_promo_target(context.bot, probe_text) if probe_text else None
        link_key = _normalize_link(target.link) if target else None

        if link_key and not await store.try_claim_link(link_key, user.id):
            await update.message.reply_text(constants.promo_duplicate_link(), parse_mode=ParseMode.HTML)
            return

        result = await _charge_and_get_status(store, update, user.id)
        if result is None:
            if link_key:
                await store.release_link_claim(link_key)
            return
        _status, new_balance = result

        promo_id = uuid.uuid4().hex[:10]
        keyboard = append_report_row(source.reply_markup, promo_id)

        try:
            sent = await context.bot.copy_message(
                chat_id=settings.promo_channel_id,
                from_chat_id=source.chat_id,
                message_id=source.message_id,
                reply_markup=keyboard,
            )
        except Exception:
            log.exception("Failed to post reply-mode promotion — refunding credits.")
            await store.add_credits(user.id, constants.PROMO_COST)
            if link_key:
                await store.release_link_claim(link_key)
            await update.message.reply_text(
                f'{constants.pe("check")} Something went wrong posting your promotion. '
                f"Your credits have been refunded — please try again.",
                parse_mode=ParseMode.HTML,
            )
            return

        await store.create_promo(promo_id, user.id, sent.message_id, target.link if target else None)
        await update.message.reply_text(constants.promo_success(new_balance), parse_mode=ParseMode.HTML)
        return

    # ---- Link mode: /promote <link> ---------------------------------------
    if not context.args:
        await update.message.reply_text(constants.promo_usage(), parse_mode=ParseMode.HTML)
        return

    raw_text = " ".join(context.args)
    target = await find_promo_target(context.bot, raw_text)
    if target is None:
        await update.message.reply_text(constants.promo_invalid_link(), parse_mode=ParseMode.HTML)
        return

    link_key = _normalize_link(target.link)
    if not await store.try_claim_link(link_key, user.id):
        await update.message.reply_text(constants.promo_duplicate_link(), parse_mode=ParseMode.HTML)
        return

    result = await _charge_and_get_status(store, update, user.id)
    if result is None:
        await store.release_link_claim(link_key)
        return
    _status, new_balance = result

    promoter_label = f"@{user.username}" if user.username else user.full_name
    post_text = constants.promo_channel_post(target.kind, target.title, target.link, promoter_label)
    promo_id = uuid.uuid4().hex[:10]

    try:
        sent = await context.bot.send_message(
            chat_id=settings.promo_channel_id,
            text=post_text,
            parse_mode=ParseMode.HTML,
            reply_markup=promo_post_keyboard(target.link, promo_id),
        )
    except Exception:
        log.exception("Failed to post promotion — refunding credits.")
        await store.add_credits(user.id, constants.PROMO_COST)
        await store.release_link_claim(link_key)
        await update.message.reply_text(
            f'{constants.pe("check")} Something went wrong posting your promotion. '
            f"Your credits have been refunded — please try again.",
            parse_mode=ParseMode.HTML,
        )
        return

    await store.create_promo(promo_id, user.id, sent.message_id, target.link)
    await update.message.reply_text(constants.promo_success(new_balance), parse_mode=ParseMode.HTML)