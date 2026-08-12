from __future__ import annotations

from telegram import Bot
from telegram.error import TelegramError

_SUBSCRIBED_STATUSES = {"member", "administrator", "creator"}


async def is_subscribed(bot: Bot, channel_id: int, user_id: int) -> bool:
    """
    Checks whether user_id is currently a member of channel_id.
    Requires the bot to be an admin of that channel (it already needs to be,
    to post promotions there). Returns False on any lookup failure so we
    fail closed (gate stays up) rather than silently letting people through.
    """
    try:
        member = await bot.get_chat_member(chat_id=channel_id, user_id=user_id)
    except TelegramError:
        return False
    return member.status in _SUBSCRIBED_STATUSES