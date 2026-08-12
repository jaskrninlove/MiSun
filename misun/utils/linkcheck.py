"""
Detects and validates Telegram group/channel/bot links so MiSun only ever
promotes real Telegram entities — never random external URLs.

Two kinds of links are handled differently:

  1. Public username links — t.me/username, telegram.me/username, @username.
     These are resolved with bot.get_chat() so we can confirm the entity
     actually exists and classify it as Channel / Group / Bot.

  2. Private invite links — t.me/+HASH or t.me/joinchat/HASH.
     Bots cannot resolve these without joining first, so we accept them on
     format alone (we know it's a Telegram invite link, just not which
     type) and label them generically as "Group/Channel".
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from telegram import Bot
from telegram.error import TelegramError

_USERNAME_LINK_RE = re.compile(
    r"(?:https?://)?(?:t(?:elegram)?\.me|telegram\.me)/([A-Za-z0-9_]{4,})(?:\?.*)?$",
    re.IGNORECASE,
)
_INVITE_LINK_RE = re.compile(
    r"(?:https?://)?t\.me/(?:\+|joinchat/)([A-Za-z0-9_-]+)",
    re.IGNORECASE,
)
_BARE_USERNAME_RE = re.compile(r"^@([A-Za-z0-9_]{4,})$")


@dataclass
class PromoTarget:
    kind: str          # "Channel" | "Group" | "Bot"
    title: str
    link: str


async def find_promo_target(bot: Bot, text: str) -> PromoTarget | None:
    """
    Scans free text for the first valid Telegram group/channel/bot link and
    returns a validated PromoTarget, or None if nothing valid is found.
    """
    text = text.strip()

    invite_match = _INVITE_LINK_RE.search(text)
    if invite_match:
        link = invite_match.group(0)
        if not link.startswith("http"):
            link = "https://" + link
        # Can't resolve a private invite link without joining — accept on
        # format alone and label generically.
        return PromoTarget(kind="Group", title="Private invite link", link=link)

    username_match = _USERNAME_LINK_RE.search(text) or _BARE_USERNAME_RE.search(text)
    if not username_match:
        return None

    username = username_match.group(1)
    link = f"https://t.me/{username}"

    try:
        chat = await bot.get_chat(f"@{username}")
    except TelegramError:
        return None

    if chat.type == "channel":
        kind = "Channel"
    elif chat.type in ("group", "supergroup"):
        kind = "Group"
    elif chat.type == "private":
        # A public @username that resolves to a private chat via get_chat
        # is (in practice) always a bot — regular users can't be resolved
        # this way unless they've started a conversation with the bot.
        kind = "Bot"
    else:
        return None

    title = getattr(chat, "title", None) or getattr(chat, "first_name", None) or username
    return PromoTarget(kind=kind, title=title, link=link)
