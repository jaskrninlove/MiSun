from __future__ import annotations

from telegram import InlineKeyboardButton as Btn
from telegram import InlineKeyboardMarkup as Markup

from . import constants


def pbtn(
    text: str,
    *,
    url: str | None = None,
    callback_data: str | None = None,
    style: str | None = None,
    icon_key: str | None = None,
) -> Btn:
    icon_id = None
    if icon_key and icon_key in constants.PREMIUM_EMOJI:
        icon_id, _fallback = constants.PREMIUM_EMOJI[icon_key]
    return Btn(text=text, url=url, callback_data=callback_data, style=style, icon_custom_emoji_id=icon_id)


def home_menu_keyboard(promo_channel_link: str) -> Markup:
    """Matches the target layout: Promote Now / Profile+Invite / Channel / Help."""
    return Markup([
        [pbtn("Promote Now", callback_data="menu_promote", style="primary", icon_key="rocket")],
        [
            pbtn("Profile", callback_data="menu_profile", style="success", icon_key="smile"),
            pbtn("Invite & Earn", callback_data="menu_invite", style="success", icon_key="gift"),
        ],
        [pbtn("Promotion Channel", url=promo_channel_link, icon_key="megaphone")],
        [pbtn("Help", callback_data="menu_help", icon_key="bell")],
    ])


def back_keyboard() -> Markup:
    return Markup([[pbtn("Back", callback_data="menu_home", icon_key="pin")]])


def join_gate_keyboard(promo_channel_link: str) -> Markup:
    return Markup([
        [pbtn("Join Channel", url=promo_channel_link, style="primary", icon_key="megaphone")],
        [pbtn("Verify", callback_data="verify_join", style="success", icon_key="check")],
    ])


def report_button(promo_id: str) -> Btn:
    return pbtn("Report", callback_data=f"report_{promo_id}", style="danger", icon_key="check")


def promo_post_keyboard(link: str, promo_id: str) -> Markup:
    # Report button disabled — didn't look right on the channel post.
    # promo_id is still threaded through (used for dedup/report tracking
    # in storage) even though no Report row is shown here anymore.
    return Markup([[pbtn("Join Now", url=link, style="success", icon_key="rocket")]])


def append_report_row(existing_markup: Markup | None, promo_id: str) -> Markup | None:
    # Report button disabled — just pass the original keyboard through
    # untouched (reply-mode promotions keep whatever buttons they had,
    # or none, exactly as posted).
    return existing_markup