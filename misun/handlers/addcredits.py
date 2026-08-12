from __future__ import annotations

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .. import constants
from ..config import Settings
from ..storage import Store


def _is_owner(update: Update, settings: Settings) -> bool:
    return update.effective_user is not None and update.effective_user.id == settings.owner_id


async def addcredits_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/addcredits <user_id> <amount> — owner-only manual credit adjustment
    (support/refund tool — doesn't require creating a coupon)."""
    settings: Settings = context.bot_data["settings"]
    store: Store = context.bot_data["store"]
    if not _is_owner(update, settings):
        return

    args = context.args
    if len(args) < 2 or not args[0].lstrip("-").isdigit():
        await update.message.reply_text(
            f'{constants.pe("check")} Usage: <code>/addcredits &lt;user_id&gt; &lt;amount&gt;</code>\n'
            f'Amount can be negative to deduct credits.',
            parse_mode=ParseMode.HTML,
        )
        return

    target_id = int(args[0])
    try:
        amount = int(args[1])
    except ValueError:
        await update.message.reply_text(
            f'{constants.pe("check")} Amount must be a whole number.', parse_mode=ParseMode.HTML
        )
        return

    user = await store.get_user(target_id)
    if user is None:
        await update.message.reply_text(constants.user_not_found(), parse_mode=ParseMode.HTML)
        return

    new_balance = await store.add_credits(target_id, amount)
    sign = "+" if amount >= 0 else ""
    await update.message.reply_text(
        f'{constants.pe("gift")} {sign}{amount} credits applied to <code>{target_id}</code>. '
        f'New balance: <b>{new_balance}</b>',
        parse_mode=ParseMode.HTML,
    )

    try:
        await context.bot.send_message(
            chat_id=target_id,
            text=(
                f'{constants.pe("gift")} An admin adjusted your credits: '
                f'<b>{sign}{amount}</b>. New balance: <b>{new_balance}</b>'
            ),
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        pass