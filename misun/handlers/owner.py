from __future__ import annotations

import html
import logging
import time

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..config import Settings
from ..storage import Store

log = logging.getLogger(__name__)


def _is_owner(update: Update, settings: Settings) -> bool:
    return update.effective_user is not None and update.effective_user.id == settings.owner_id


OWNER_COMMANDS = [
    ("start", "/start", "Public welcome message"),
    ("promote", "/promote <link>", "(public) Post a promotion"),
    ("profile", "/profile", "(public) Check credits & stats"),
    ("invite", "/invite", "(public) Get referral link"),
    ("redeem", "/redeem <code>", "(public) Redeem a coupon"),
    ("buycredits", "/buycredits", "(public) Buy credits with Telegram Stars"),
    ("createcoupon", "/createcoupon <credits> <hours> [max_uses]", "Create a redeemable coupon"),
    ("addcredits", "/addcredits <user_id> <amount>", "Manually add/remove a user's credits"),
    ("ban", "/ban <user_id> [reason]", "Ban a user from using the bot"),
    ("unban", "/unban <user_id>", "Unban a user"),
    ("broadcast", "/broadcast  (or reply to a message)", "Announce to every user"),
    ("ping", "/ping", "Check bot latency"),
    ("stats", "/stats", "Show bot-wide stats"),
    ("commands", "/commands", "Show this list (owner only)"),
]


async def commands_list_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    if not _is_owner(update, settings):
        return
    lines = [f'{constants.pe("diamond")} <b>{constants.BOT_NAME} — Owner Commands</b>', ""]
    for _key, usage, desc in OWNER_COMMANDS:
        lines.append(f'{constants.pe("check")} <code>{html.escape(usage)}</code>\n   {html.escape(desc)}')
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def createcoupon_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    if not _is_owner(update, settings):
        return

    args = context.args
    if len(args) < 2:
        await update.message.reply_text(constants.coupon_usage(), parse_mode=ParseMode.HTML)
        return

    try:
        credits = int(args[0])
        valid_hours = float(args[1])
        max_redemptions = int(args[2]) if len(args) > 2 else None
    except ValueError:
        await update.message.reply_text(constants.coupon_usage(), parse_mode=ParseMode.HTML)
        return

    if credits <= 0 or valid_hours <= 0:
        await update.message.reply_text(constants.coupon_usage(), parse_mode=ParseMode.HTML)
        return

    code = await store.create_coupon(credits, valid_hours, max_redemptions)
    await update.message.reply_text(
        constants.coupon_created(code, credits, valid_hours, max_redemptions),
        parse_mode=ParseMode.HTML,
    )


async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    if not _is_owner(update, settings):
        return

    args = context.args
    if not args or not args[0].lstrip("-").isdigit():
        await update.message.reply_text(constants.ban_usage(), parse_mode=ParseMode.HTML)
        return

    target_id = int(args[0])
    reason = " ".join(args[1:]) if len(args) > 1 else None

    ok = await store.ban_user(target_id, reason)
    if ok:
        await update.message.reply_text(constants.ban_success(target_id), parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(constants.user_not_found(), parse_mode=ParseMode.HTML)


async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    if not _is_owner(update, settings):
        return

    args = context.args
    if not args or not args[0].lstrip("-").isdigit():
        await update.message.reply_text(constants.unban_usage(), parse_mode=ParseMode.HTML)
        return

    target_id = int(args[0])
    ok = await store.unban_user(target_id)
    if ok:
        await update.message.reply_text(constants.unban_success(target_id), parse_mode=ParseMode.HTML)
    else:
        await update.message.reply_text(constants.user_not_found(), parse_mode=ParseMode.HTML)


async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    if not _is_owner(update, settings):
        return

    user_ids = await store.all_user_ids()
    sent, failed = 0, 0

    source = update.message.reply_to_message
    if source is not None:
        source_markup = source.reply_markup
        for uid in user_ids:
            try:
                await context.bot.copy_message(
                    chat_id=uid,
                    from_chat_id=source.chat_id,
                    message_id=source.message_id,
                    reply_markup=source_markup,
                )
                sent += 1
            except Exception:
                failed += 1
    else:
        text = " ".join(context.args) if context.args else ""
        if not text.strip():
            await update.message.reply_text(
                f'{constants.pe("check")} Usage: reply to a message with /broadcast, '
                f"or /broadcast &lt;text&gt;",
                parse_mode=ParseMode.HTML,
            )
            return
        full_text = constants.broadcast_prefix() + text
        for uid in user_ids:
            try:
                await context.bot.send_message(chat_id=uid, text=full_text, parse_mode=ParseMode.HTML)
                sent += 1
            except Exception:
                failed += 1

    await update.message.reply_text(
        f'{constants.pe("check")} Broadcast done. Sent: {sent}, Failed: {failed}',
        parse_mode=ParseMode.HTML,
    )


async def ping_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    if not _is_owner(update, settings):
        return
    start = time.perf_counter()
    msg = await update.message.reply_text("…")
    elapsed_ms = (time.perf_counter() - start) * 1000
    await msg.edit_text(constants.ping_message(elapsed_ms), parse_mode=ParseMode.HTML)


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    if not _is_owner(update, settings):
        return
    total_users = await store.count_users()
    total_promos = await store.total_promo_count()
    total_credits = await store.total_credits_in_circulation()
    await update.message.reply_text(
        constants.stats_message(total_users, total_promos, total_credits),
        parse_mode=ParseMode.HTML,
    )