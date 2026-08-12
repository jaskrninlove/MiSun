from __future__ import annotations

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..config import Settings
from ..handlers.start import send_home_menu
from ..keyboards import back_keyboard, home_menu_keyboard, join_gate_keyboard
from ..storage import Store
from ..utils.gate import is_subscribed


async def _edit_menu(query, text: str, reply_markup) -> None:
    """Edits the current message in place — works whether it's a photo
    message (caption) or a text-only fallback message (text)."""
    if query.message.photo:
        await query.edit_message_caption(caption=text, parse_mode=ParseMode.HTML, reply_markup=reply_markup)
    else:
        await query.edit_message_text(text=text, parse_mode=ParseMode.HTML, reply_markup=reply_markup)


async def _require_access(query, context: ContextTypes.DEFAULT_TYPE) -> bool:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]

    if await store.is_banned(query.from_user.id):
        await query.answer(constants.verify_fail_alert(), show_alert=True)
        await _edit_menu(query, constants.banned_message(), None)
        return False

    ok = await is_subscribed(context.bot, settings.promo_channel_id, query.from_user.id)
    if not ok:
        await query.answer(constants.verify_fail_alert(), show_alert=True)
        await _edit_menu(
            query, constants.join_gate_message(), join_gate_keyboard(settings.promo_channel_link)
        )
    return ok


async def verify_join_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    query = update.callback_query
    user = query.from_user

    if await store.is_banned(user.id):
        await query.answer(constants.verify_fail_alert(), show_alert=True)
        return

    if not await is_subscribed(context.bot, settings.promo_channel_id, user.id):
        await query.answer(constants.verify_fail_alert(), show_alert=True)
        return

    await query.answer()
    referred_by = context.user_data.pop("referred_by", None)
    # The gate message was text-only (no photo) — delete it and send the
    # real photo+caption home menu fresh, same as a normal /start.
    try:
        await query.message.delete()
    except Exception:
        pass
    await send_home_menu(update, context, referred_by=referred_by)


async def menu_home_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    query = update.callback_query
    if not await _require_access(query, context):
        return
    await query.answer()
    await _edit_menu(
        query,
        constants.start_caption(settings.bot_username),
        home_menu_keyboard(settings.promo_channel_link),
    )


async def menu_promote_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await _require_access(query, context):
        return
    await query.answer()
    await _edit_menu(query, constants.promote_info_message(), back_keyboard())


async def menu_profile_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    store: Store = context.bot_data["store"]
    query = update.callback_query
    if not await _require_access(query, context):
        return
    await query.answer()

    user = query.from_user
    data = await store.get_user(user.id)
    if data is None:
        await _edit_menu(
            query,
            f'{constants.pe("check")} Send /start first to create your profile.',
            back_keyboard(),
        )
        return
    data["cooldown_minutes_left"] = await store.cooldown_minutes_left(user.id)
    await _edit_menu(query, constants.profile_message(user, data), back_keyboard())


async def menu_invite_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    query = update.callback_query
    if not await _require_access(query, context):
        return
    await query.answer()

    user = query.from_user
    user_data = await store.get_user(user.id)
    referral_count = user_data.get("referral_count", 0) if user_data else 0
    referral_link = f"https://t.me/{settings.bot_username}?start=ref_{user.id}"
    await _edit_menu(
        query, constants.invite_message(referral_link, referral_count), back_keyboard()
    )


async def menu_help_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not await _require_access(query, context):
        return
    await query.answer()
    await _edit_menu(query, constants.help_message(), back_keyboard())