from __future__ import annotations

import html
import logging

from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    PreCheckoutQueryHandler,
    filters,
)

from . import constants
from .config import Settings, load_settings
from .handlers.addcredits import addcredits_command
from .handlers.help_menu import help_command
from .handlers.invite import invite_command
from .handlers.menu import (
    menu_help_callback,
    menu_home_callback,
    menu_invite_callback,
    menu_profile_callback,
    menu_promote_callback,
    verify_join_callback,
)
from .handlers.owner import (
    ban_command,
    broadcast_command,
    commands_list_command,
    createcoupon_command,
    ping_command,
    stats_command,
    unban_command,
)
from .handlers.profile import profile_command
from .handlers.promote import promote_command
from .handlers.redeem import redeem_command
from .handlers.report import report_callback
from .handlers.start import start_command
from .handlers.stars import (
    buycredits_command,
    buystars_callback,
    precheckout_callback,
    successful_payment_callback,
)
from .storage import Store

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("misun")


async def _on_error(update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Catches anything a handler didn't handle so the bot never dies silently.
    Tells the user something went wrong (instead of no response at all),
    and reports the traceback to the owner's logger group for visibility.
    """
    log.exception("Unhandled exception while processing update:", exc_info=context.error)

    settings: Settings | None = context.bot_data.get("settings")

    if isinstance(update, object) and hasattr(update, "effective_message") and update.effective_message:
        try:
            await update.effective_message.reply_text(
                f'{constants.pe("check")} Something went wrong on my end — please try again.',
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass

    if settings:
        try:
            await context.bot.send_message(
                chat_id=settings.logger_group_id,
                text=f'{constants.pe("check")} <b>Error:</b> <code>{html.escape(str(context.error))[:500]}</code>',
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass


async def _post_init(application: Application) -> None:
    settings: Settings = application.bot_data["settings"]

    from telegram import BotCommand, BotCommandScopeChat, BotCommandScopeDefault

    public_menu = [
        BotCommand("start", "Start MiSun"),
        BotCommand("promote", "Post a promotion"),
        BotCommand("profile", "Check your credits & stats"),
        BotCommand("invite", "Get your referral link"),
        BotCommand("redeem", "Redeem a coupon"),
        BotCommand("buycredits", "Buy credits with Telegram Stars"),
        BotCommand("help", "Show all commands"),
    ]
    owner_menu = public_menu + [
        BotCommand("createcoupon", "Create a redeemable coupon"),
        BotCommand("addcredits", "Manually add/remove a user's credits"),
        BotCommand("ban", "Ban a user"),
        BotCommand("unban", "Unban a user"),
        BotCommand("broadcast", "Announce to every user"),
        BotCommand("ping", "Check bot latency"),
        BotCommand("stats", "Show bot-wide stats"),
        BotCommand("commands", "Show owner command list"),
    ]
    try:
        await application.bot.set_my_commands(commands=public_menu, scope=BotCommandScopeDefault())
        await application.bot.set_my_commands(
            commands=owner_menu, scope=BotCommandScopeChat(chat_id=settings.owner_id)
        )
    except Exception:
        log.exception("Could not set command menu.")

    try:
        await application.bot.send_message(
            chat_id=settings.logger_group_id,
            text=constants.logger_online_message(),
            parse_mode=ParseMode.HTML,
        )
    except Exception:
        log.exception("Could not announce startup in logger group.")
    log.info("%s is online.", constants.BOT_NAME)


def build_application() -> Application:
    settings = load_settings()
    store = Store(settings.mongo_uri, settings.mongo_db_name)

    application = ApplicationBuilder().token(settings.bot_token).post_init(_post_init).build()
    application.bot_data["settings"] = settings
    application.bot_data["store"] = store

    # Public
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("promote", promote_command))
    application.add_handler(CommandHandler("profile", profile_command))
    application.add_handler(CommandHandler("invite", invite_command))
    application.add_handler(CommandHandler("redeem", redeem_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(verify_join_callback, pattern="^verify_join$"))
    application.add_handler(CallbackQueryHandler(menu_home_callback, pattern="^menu_home$"))
    application.add_handler(CallbackQueryHandler(menu_promote_callback, pattern="^menu_promote$"))
    application.add_handler(CallbackQueryHandler(menu_profile_callback, pattern="^menu_profile$"))
    application.add_handler(CallbackQueryHandler(menu_invite_callback, pattern="^menu_invite$"))
    application.add_handler(CallbackQueryHandler(menu_help_callback, pattern="^menu_help$"))
    application.add_handler(CallbackQueryHandler(report_callback, pattern="^report_"))
    application.add_handler(CommandHandler("buycredits", buycredits_command))
    application.add_handler(CallbackQueryHandler(buystars_callback, pattern="^buystars_"))
    application.add_handler(PreCheckoutQueryHandler(precheckout_callback))
    application.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment_callback))

    # Owner-only
    application.add_handler(CommandHandler("createcoupon", createcoupon_command))
    application.add_handler(CommandHandler("addcredits", addcredits_command))
    application.add_handler(CommandHandler("ban", ban_command))
    application.add_handler(CommandHandler("unban", unban_command))
    application.add_handler(CommandHandler("broadcast", broadcast_command))
    application.add_handler(CommandHandler("ping", ping_command))
    application.add_handler(CommandHandler("stats", stats_command))
    application.add_handler(CommandHandler("commands", commands_list_command))

    application.add_error_handler(_on_error)

    return application


def main() -> None:
    application = build_application()
    application.run_polling(allowed_updates=["message", "callback_query", "pre_checkout_query"])


if __name__ == "__main__":
    main()