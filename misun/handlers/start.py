from __future__ import annotations

import logging

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..config import Settings
from ..keyboards import home_menu_keyboard, join_gate_keyboard
from ..storage import Store
from ..utils.gate import is_subscribed

log = logging.getLogger(__name__)


def _parse_referral(args: list[str] | None, user_id: int) -> int | None:
    if args and args[0].startswith("ref_"):
        try:
            candidate = int(args[0].removeprefix("ref_"))
            if candidate != user_id:
                return candidate
        except ValueError:
            pass
    return None


async def send_join_gate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    await update.effective_message.reply_text(
        constants.join_gate_message(),
        parse_mode=ParseMode.HTML,
        reply_markup=join_gate_keyboard(settings.promo_channel_link),
    )


async def send_home_menu(
    update: Update, context: ContextTypes.DEFAULT_TYPE, referred_by: int | None = None
) -> None:
    """Sends the photo + caption + home menu — the actual /start experience."""
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    user = update.effective_user

    is_new = await store.register_if_new(user.id, user.username, user.full_name, referred_by)

    if is_new and referred_by:
        new_count, reward = await store.increment_referral(referred_by)
        if new_count is not None and reward:
            try:
                await context.bot.send_message(
                    chat_id=referred_by,
                    text=(
                        f'{constants.pe("gift")} <b>Referral milestone!</b> '
                        f'You\'ve invited {new_count} friends — '
                        f'<b>+{reward} credits</b> added.'
                    ),
                    parse_mode=ParseMode.HTML,
                )
            except Exception:
                log.debug("Could not notify referrer %s", referred_by)

    caption = constants.start_caption(settings.bot_username)
    keyboard = home_menu_keyboard(settings.promo_channel_link)

    try:
        with open(settings.start_image, "rb") as photo:
            await update.effective_message.reply_photo(
                photo=photo, caption=caption, parse_mode=ParseMode.HTML, reply_markup=keyboard
            )
    except FileNotFoundError:
        log.warning("Start image not found at %s — sending text only.", settings.start_image)
        await update.effective_message.reply_text(
            caption, parse_mode=ParseMode.HTML, reply_markup=keyboard
        )

    if is_new:
        try:
            await context.bot.send_message(
                chat_id=settings.logger_group_id,
                text=constants.logger_new_user(user),
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            log.exception("Failed to log new user to logger group.")


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    user = update.effective_user

    if await store.is_banned(user.id):
        await update.effective_message.reply_text(
            constants.banned_message(), parse_mode=ParseMode.HTML
        )
        return

    referred_by = _parse_referral(context.args, user.id)
    if referred_by:
        # Persist across the join-gate — the referral payload is only
        # present on this /start call, not on the later Verify tap.
        context.user_data["referred_by"] = referred_by

    if not await is_subscribed(context.bot, settings.promo_channel_id, user.id):
        await send_join_gate(update, context)
        return

    await send_home_menu(update, context, referred_by=context.user_data.pop("referred_by", None))