"""
Central place for MiSun's persona, economy rules, and message templates.

Premium (custom) emoji are sent using Telegram's <tg-emoji emoji-id="..."> HTML
tag, same approach as the Eri bot. Swap PREMIUM_EMOJI ids for your own
sticker-set emoji ids any time.
"""
from __future__ import annotations

BOT_NAME = "MiSun"

# --- Economy rules ------------------------------------------------------
STARTER_CREDITS = 50
PROMO_COST = 10
PROMO_COOLDOWN_SECONDS = 30 * 60       # 10 minutes between promotions
REFERRAL_MILESTONE = 5                     # every N referrals...
REFERRAL_MILESTONE_REWARD = 50             # ...gives this many credits

# --- Anti-abuse rules -----------------------------------------------------
DUPLICATE_LINK_WINDOW_SECONDS = 24 * 60 * 60   # same link can't be reposted within this window
REPORT_THRESHOLD = 3                            # reports needed to auto-remove a promo post

# --- Premium custom emoji ids (reuse/replace with your own) -------------
PREMIUM_EMOJI = {
    "sparkle_star": ("5393309541620291208", "✨"),
    "heart": ("5255850874248399164", "💗"),
    "wave": ("5424996792422921283", "👋"),
    "chat": ("5364312357684145343", "💬"),
    "check": ("5363990973871318260", "✅"),
    "clock": ("5253823297497366219", "⏰"),
    "gift": ("5283202115047545146", "🎁"),
    "fire": ("5305523588365833765", "🔥"),
    "star2": ("5305764639110353096", "⭐"),
    "bell": ("5364327252630729088", "🔔"),
    "diamond": ("5364118624594326109", "💎"),
    "smile": ("5258107286856955568", "🙂"),
    "rocket": ("5431821190513583006", "🚀"),
    "pin": ("5366073534793671550", "📌"),
    "megaphone": ("5337260982911655617", "📢"),
    "star2": ("5453969572354878595", "⭐"),
}


def pe(name: str) -> str:
    """Return the <tg-emoji> HTML snippet for a named premium emoji."""
    emoji_id, fallback = PREMIUM_EMOJI[name]
    return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'


# --- Message templates ----------------------------------------------------

def start_caption(bot_username: str) -> str:
    lines = [
        f'{pe("wave")} <b>Hey, I\'m {BOT_NAME}!</b> {pe("sparkle_star")}',
        "",
        f'{pe("megaphone")} Promote your group, channel, or bot — completely '
        f'free. Post your link here and it goes straight into our promotion '
        f'channel for everyone to see.',
        "",
        f'{pe("gift")} You start with <b>{STARTER_CREDITS} credits</b>. '
        f'Each promo costs <b>{PROMO_COST} credits</b>. Out of credits? '
        f'Invite friends or redeem a coupon to top up.',
        "",
        f'{pe("check")} Use <code>/promote &lt;link&gt;</code> to post, '
        f'<code>/profile</code> to check your balance, and '
        f'<code>/invite</code> to earn more credits.',
    ]
    return "\n".join(lines)


def help_message() -> str:
    cooldown_min = PROMO_COOLDOWN_SECONDS // 60
    return "\n".join([
        f'{pe("diamond")} <b>{BOT_NAME} — Commands</b>',
        "",
        f'{pe("megaphone")} <code>/promote &lt;link&gt;</code> — post your '
        f'group/channel/bot link ({PROMO_COST} credits, 1 promo/{cooldown_min} min)',
        f'{pe("chat")} <code>/profile</code> — check your credits &amp; stats',
        f'{pe("gift")} <code>/invite</code> — get your referral link',
        f'{pe("star2")} <code>/redeem &lt;code&gt;</code> — redeem a coupon',
        f'{pe("diamond")} <code>/buycredits</code> — buy credits with Telegram Stars',
    ])


def join_gate_message() -> str:
    return "\n".join([
        f'{pe("bell")} <b>One quick step before you start</b>',
        "",
        f'{pe("chat")} Please join our promotion channel first — it\'s '
        f'where all promotions (including yours, later) get posted.',
        "",
        f'{pe("check")} Joined already? Tap <b>Verify</b> below.',
    ])


def verify_fail_alert() -> str:
    return "You haven't joined the channel yet. Join, then tap Verify again."


def promote_info_message() -> str:
    return "\n".join([
        f'{pe("megaphone")} <b>Promote your link</b>',
        "",
        f'{pe("check")} <code>/promote &lt;link&gt;</code> — post a Telegram '
        f'group, channel, or bot link ({PROMO_COST} credits)',
        "",
        f'{pe("gift")} Or reply to your own message (with any formatting, '
        f'image, or buttons) using <code>/promote</code> and it gets posted '
        f'exactly as-is.',
        "",
        f'{pe("clock")} One promotion at a time — cooldown applies between posts.',
    ])


def promo_usage() -> str:
    return (
        f'{pe("check")} Usage: <code>/promote &lt;link&gt;</code>\n'
        f'Example: <code>/promote https://t.me/your_channel</code>\n\n'
        f'Only Telegram group, channel, or bot links are accepted.'
    )


def promo_invalid_link() -> str:
    return (
        f'{pe("check")} That doesn\'t look like a valid Telegram group, '
        f'channel, or bot link. Double-check and try again.'
    )


def banned_message() -> str:
    return (
        f'{pe("check")} You\'ve been restricted from using {BOT_NAME}. '
        f'If you think this is a mistake, contact the channel admins.'
    )


def promo_duplicate_link() -> str:
    hours = DUPLICATE_LINK_WINDOW_SECONDS // 3600
    return (
        f'{pe("check")} This exact link was already promoted recently. '
        f'Please wait — the same link can only be posted once every {hours}h.'
    )


def report_already() -> str:
    return "You've already reported this post."


def report_recorded(count: int) -> str:
    return f"Reported ({count}/{REPORT_THRESHOLD}). Thanks for helping keep the channel clean."


def report_removed_alert() -> str:
    return "Reported — this post has been removed."


def report_gone() -> str:
    return "This post is no longer active."


def report_removed_log(promoter_label: str, link: str | None, count: int) -> str:
    link_line = f'{pe("pin")} Link: {link}\n' if link else ""
    return (
        f'{pe("check")} <b>Promo auto-removed</b>\n'
        f'{pe("chat")} Posted by: {promoter_label}\n'
        f'{link_line}'
        f'{pe("bell")} Reports: <b>{count}</b>'
    )


def ban_usage() -> str:
    return f'{pe("check")} Usage: <code>/ban &lt;user_id&gt; [reason]</code>'


def ban_success(user_id: int) -> str:
    return f'{pe("check")} User <code>{user_id}</code> has been banned.'


def unban_usage() -> str:
    return f'{pe("check")} Usage: <code>/unban &lt;user_id&gt;</code>'


def unban_success(user_id: int) -> str:
    return f'{pe("check")} User <code>{user_id}</code> has been unbanned.'


def user_not_found() -> str:
    return f'{pe("check")} No such user found.'


def promo_insufficient_credits(balance: int) -> str:
    return (
        f'{pe("gift")} You need <b>{PROMO_COST} credits</b> to promote, '
        f'but you only have <b>{balance}</b>.\n'
        f'Use <code>/invite</code> to earn more, or redeem a coupon with '
        f'<code>/redeem &lt;code&gt;</code>.'
    )


def promo_cooldown(minutes_left: int) -> str:
    return (
        f'{pe("clock")} You can post one promotion every hour. '
        f'Try again in <b>{minutes_left} min</b>.'
    )


def promo_success(new_balance: int) -> str:
    return (
        f'{pe("check")} <b>Posted!</b> Your link is live in the promotion '
        f'channel. {pe("diamond")} Remaining credits: <b>{new_balance}</b>'
    )


def promo_channel_post(kind: str, title: str, link: str, promoter_label: str) -> str:
    kind_emoji = {"Channel": pe("bell"), "Group": pe("chat"), "Bot": pe("rocket")}.get(kind, pe("star2"))
    return (
        f'{kind_emoji} <b>New {kind} Promotion</b>\n\n'
        f'{pe("pin")} <b>{title}</b>\n'
        f'{pe("megaphone")} Promoted by {promoter_label}'
    )


def invite_message(referral_link: str, referral_count: int) -> str:
    remaining = REFERRAL_MILESTONE - (referral_count % REFERRAL_MILESTONE)
    if remaining == REFERRAL_MILESTONE:
        remaining = 0
    return "\n".join([
        f'{pe("gift")} <b>Invite friends, earn credits!</b>',
        "",
        f'{pe("pin")} Your link: {referral_link}',
        "",
        f'{pe("star2")} Every {REFERRAL_MILESTONE} friends who join = '
        f'<b>+{REFERRAL_MILESTONE_REWARD} credits</b>',
        f'{pe("chat")} Friends invited so far: <b>{referral_count}</b>',
    ])


def profile_message(user, data: dict) -> str:
    cooldown_left = data.get("cooldown_minutes_left", 0)
    status = (
        f'{pe("check")} Ready to promote now'
        if cooldown_left <= 0
        else f'{pe("clock")} Next promo in {cooldown_left} min'
    )
    return "\n".join([
        f'{pe("diamond")} <b>{user.full_name}\'s Profile</b>',
        "",
        f'{pe("gift")} Credits: <b>{data.get("credits", 0)}</b>',
        f'{pe("megaphone")} Promotions posted: <b>{data.get("promo_count", 0)}</b>',
        f'{pe("chat")} Friends invited: <b>{data.get("referral_count", 0)}</b>',
        f'{pe("star2")} Credits earned from invites: <b>{data.get("referral_credits_earned", 0)}</b>',
        "",
        status,
    ])


def redeem_usage() -> str:
    return f'{pe("check")} Usage: <code>/redeem &lt;code&gt;</code>'


def redeem_invalid() -> str:
    return f'{pe("check")} Invalid or expired coupon code.'


def redeem_already_used() -> str:
    return f'{pe("check")} You\'ve already redeemed this coupon.'


def redeem_success(credits: int, new_balance: int) -> str:
    return (
        f'{pe("gift")} Coupon redeemed! <b>+{credits} credits</b>\n'
        f'{pe("diamond")} New balance: <b>{new_balance}</b>'
    )


def owner_reply_only() -> str:
    return f'{pe("check")} This command is owner-only.'


def coupon_created(code: str, credits: int, valid_hours: float, max_redemptions: int | None) -> str:
    limit_text = "unlimited redemptions" if max_redemptions is None else f'max {max_redemptions} redemptions'
    return (
        f'{pe("gift")} <b>Coupon created</b>\n'
        f'{pe("pin")} Code: <code>{code}</code>\n'
        f'{pe("diamond")} Credits: <b>{credits}</b>\n'
        f'{pe("clock")} Valid for: <b>{valid_hours}h</b>\n'
        f'{pe("star2")} {limit_text}'
    )


def coupon_usage() -> str:
    return (
        f'{pe("check")} Usage: <code>/createcoupon &lt;credits&gt; '
        f'&lt;valid_hours&gt; [max_redemptions]</code>\n'
        f'Example: <code>/createcoupon 100 2</code> → 100 credits, valid 2h, unlimited use\n'
        f'Example: <code>/createcoupon 100 2 50</code> → same but capped at 50 redemptions'
    )


def logger_new_user(user) -> str:
    username = f"@{user.username}" if user.username else "(no username)"
    return (
        f'{pe("rocket")} <b>New user started {BOT_NAME}</b>\n'
        f'{pe("chat")} {username}\n'
        f'{pe("pin")} ID: <code>{user.id}</code>\n'
        f'{pe("pin")} Name: {user.full_name}'
    )


def logger_online_message() -> str:
    return f'{pe("fire")} <b>{BOT_NAME} is online</b> {pe("sparkle_star")}'


def broadcast_prefix() -> str:
    return f'{pe("megaphone")} <b>Announcement</b>\n\n'


def stats_message(total_users: int, total_promos: int, credits_in_circulation: int) -> str:
    return "\n".join([
        f'{pe("diamond")} <b>{BOT_NAME} Stats</b>',
        f'{pe("chat")} Total users: <b>{total_users}</b>',
        f'{pe("megaphone")} Total promotions posted: <b>{total_promos}</b>',
        f'{pe("gift")} Credits in circulation: <b>{credits_in_circulation}</b>',
    ])


def ping_message(ms: float) -> str:
    return f'{pe("rocket")} Pong! <b>{ms:.0f} ms</b>'