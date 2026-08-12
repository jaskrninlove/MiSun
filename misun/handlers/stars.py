"""
Buy credits with Telegram Stars.

Self-contained: package definitions, invoice creation, checkout, and
payment confirmation all live here so nothing else needs touching.
Adjust STAR_PACKAGES below to change pricing.
"""
from __future__ import annotations

import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice, Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..storage import Store
from ..utils.access import check_access

log = logging.getLogger(__name__)

# id -> (stars_cost, credits_given, display_label)
STAR_PACKAGES: dict[str, tuple[int, int, str]] = {
    "small": (50, 50, "Starter"),
    "medium": (100, 120, "Popular"),
    "large": (220, 300, "Best Value"),
}


def _packages_keyboard() -> InlineKeyboardMarkup:
    rows = []
    for pkg_id, (stars, credits, label) in STAR_PACKAGES.items():
        rows.append([
            InlineKeyboardButton(
                label,
                callback_data=f"buystars_{pkg_id}",
                icon_custom_emoji_id=constants.PREMIUM_EMOJI["star2"][0],
            )
        ])
    return InlineKeyboardMarkup(rows)


def _packages_caption() -> str:
    lines = [
        f'{constants.pe("diamond")} <b>Buy credits with Telegram Stars</b>',
        "",
        f'{constants.pe("gift")} Pick a package below — payment is instant.',
        "",
    ]
    for _pkg_id, (stars, credits, label) in STAR_PACKAGES.items():
        lines.append(f'{constants.pe("star2")} <b>{label}</b> — {credits} credits for {stars} Stars')
    return "\n".join(lines)


async def buycredits_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await check_access(update, context):
        return
    await update.message.reply_text(
        _packages_caption(),
        parse_mode=ParseMode.HTML,
        reply_markup=_packages_keyboard(),
    )


async def buystars_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    pkg_id = query.data.removeprefix("buystars_")
    package = STAR_PACKAGES.get(pkg_id)
    if package is None:
        await query.answer("That package isn't available anymore.", show_alert=True)
        return

    stars, credits, label = package
    await query.answer()

    await context.bot.send_invoice(
        chat_id=query.message.chat_id,
        title=f"{credits} MiSun Credits",
        description=f"{label} package — {credits} credits added instantly to your MiSun balance.",
        payload=f"credits:{pkg_id}:{query.from_user.id}",
        provider_token="",  # empty for Telegram Stars (currency="XTR")
        currency="XTR",
        prices=[LabeledPrice(label=f"{credits} credits", amount=stars)],
    )


async def precheckout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.pre_checkout_query
    payload_parts = query.invoice_payload.split(":")
    if len(payload_parts) != 3 or payload_parts[0] != "credits" or payload_parts[1] not in STAR_PACKAGES:
        await query.answer(ok=False, error_message="This package is no longer valid.")
        return
    await query.answer(ok=True)


async def successful_payment_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    store: Store = context.bot_data["store"]
    payment = update.message.successful_payment
    payload_parts = payment.invoice_payload.split(":")

    if len(payload_parts) != 3 or payload_parts[0] != "credits":
        log.warning("Received payment with unrecognized payload: %s", payment.invoice_payload)
        return

    pkg_id = payload_parts[1]
    package = STAR_PACKAGES.get(pkg_id)
    if package is None:
        log.warning("Received payment for unknown package id: %s", pkg_id)
        return

    _stars, credits, _label = package
    user = update.effective_user
    new_balance = await store.add_credits(user.id, credits)

    await update.message.reply_text(
        f'{constants.pe("check")} <b>Payment received!</b> '
        f'+{credits} credits added.\n'
        f'{constants.pe("diamond")} New balance: <b>{new_balance}</b>',
        parse_mode=ParseMode.HTML,
    )