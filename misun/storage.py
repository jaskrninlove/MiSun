"""
MongoDB-backed persistence for MiSun.

Database: misundb (configurable via MONGO_DB_NAME)

Collections:
  users        — _id = telegram user_id
  coupons      — _id = coupon code (string)
  posted_links — _id = normalized link, used for duplicate-link detection
  promos       — _id = short random id, tracks each posted promo for reports

All credit-affecting operations use atomic find_one_and_update / update_one
calls with filter conditions baked in, so concurrent requests (e.g. two
/promote calls landing at once) can never double-spend credits or bypass
the cooldown.
"""
from __future__ import annotations

import random
import string
from datetime import datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from . import constants


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc_datetime(value) -> datetime | None:
    """
    Coerces a value read back from Mongo into a tz-aware UTC datetime.
    Defensive against any document where last_promo_at ended up as
    something other than a proper datetime (e.g. a Unix-timestamp float
    from manually-inserted test data, or a naive datetime) — never crashes,
    just normalizes or drops it.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    return None


def _gen_coupon_code(length: int = 8) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "MISUN-" + "".join(random.choices(alphabet, k=length))


class Store:
    def __init__(self, mongo_uri: str, db_name: str = "misundb"):
        self._client = AsyncIOMotorClient(mongo_uri)
        self._db = self._client[db_name]
        self.users = self._db["users"]
        self.coupons = self._db["coupons"]
        self.posted_links = self._db["posted_links"]
        self.promos = self._db["promos"]

    # ---------------------------------------------------------------- users

    async def register_if_new(
        self,
        user_id: int,
        username: str | None,
        full_name: str,
        referred_by: int | None = None,
    ) -> bool:
        """
        Registers a user on first contact with STARTER_CREDITS.
        Returns True only the very first time — safe to call on every
        /start without ever double-crediting or double-logging.
        """
        doc = {
            "username": username,
            "full_name": full_name,
            "credits": constants.STARTER_CREDITS,
            "referral_count": 0,
            "referral_credits_earned": 0,
            "referred_by": referred_by,
            "promo_count": 0,
            "last_promo_at": None,
            "joined_at": _now(),
            "banned": False,
            "ban_reason": None,
        }
        result = await self.users.update_one(
            {"_id": user_id}, {"$setOnInsert": doc}, upsert=True
        )
        return result.upserted_id is not None

    async def get_user(self, user_id: int) -> dict | None:
        return await self.users.find_one({"_id": user_id})

    async def add_credits(self, user_id: int, amount: int) -> int:
        result = await self.users.find_one_and_update(
            {"_id": user_id},
            {"$inc": {"credits": amount}},
            return_document=ReturnDocument.AFTER,
        )
        return result["credits"] if result else 0

    async def try_start_promo(self, user_id: int) -> tuple[str, int]:
        """
        Atomically checks credits + cooldown and, if both pass, deducts
        PROMO_COST and stamps last_promo_at in a single update.

        Returns (status, value):
          ("ok", new_credit_balance)
          ("insufficient", current_credits)
          ("cooldown", minutes_remaining)
          ("not_found", 0)
        """
        now = _now()
        cutoff = now - timedelta(seconds=constants.PROMO_COOLDOWN_SECONDS)

        result = await self.users.find_one_and_update(
            {
                "_id": user_id,
                "credits": {"$gte": constants.PROMO_COST},
                "$or": [{"last_promo_at": None}, {"last_promo_at": {"$lte": cutoff}}],
            },
            {
                "$inc": {"credits": -constants.PROMO_COST, "promo_count": 1},
                "$set": {"last_promo_at": now},
            },
            return_document=ReturnDocument.AFTER,
        )
        if result is not None:
            return "ok", result["credits"]

        # Didn't qualify — figure out why, for a helpful error message.
        user = await self.get_user(user_id)
        if user is None:
            return "not_found", 0
        credits = user.get("credits", 0)
        if credits < constants.PROMO_COST:
            return "insufficient", credits

        last = _as_utc_datetime(user.get("last_promo_at"))
        if last is not None:
            elapsed = (now - last).total_seconds()
            remaining = max(0, constants.PROMO_COOLDOWN_SECONDS - elapsed)
            minutes_left = max(1, int(remaining // 60) + (1 if remaining % 60 else 0))
            return "cooldown", minutes_left

        return "insufficient", credits

    async def cooldown_minutes_left(self, user_id: int) -> int:
        user = await self.get_user(user_id)
        if not user:
            return 0
        last = _as_utc_datetime(user.get("last_promo_at"))
        if last is None:
            return 0
        now = _now()
        elapsed = (now - last).total_seconds()
        remaining = constants.PROMO_COOLDOWN_SECONDS - elapsed
        if remaining <= 0:
            return 0
        return max(1, int(remaining // 60) + (1 if remaining % 60 else 0))

    async def increment_referral(self, referrer_id: int) -> tuple[int | None, int]:
        """
        Bumps the referrer's referral_count by 1. If the new count lands on
        a REFERRAL_MILESTONE multiple, also awards REFERRAL_MILESTONE_REWARD
        credits in the same call.

        Returns (new_referral_count, credits_awarded_this_time).
        new_referral_count is None if the referrer doesn't exist.
        """
        result = await self.users.find_one_and_update(
            {"_id": referrer_id},
            {"$inc": {"referral_count": 1}},
            return_document=ReturnDocument.AFTER,
        )
        if result is None:
            return None, 0

        new_count = result["referral_count"]
        if new_count % constants.REFERRAL_MILESTONE == 0:
            reward = constants.REFERRAL_MILESTONE_REWARD
            await self.users.update_one(
                {"_id": referrer_id},
                {"$inc": {"credits": reward, "referral_credits_earned": reward}},
            )
            return new_count, reward
        return new_count, 0

    async def all_user_ids(self) -> list[int]:
        cursor = self.users.find({}, {"_id": 1})
        return [doc["_id"] async for doc in cursor]

    async def count_users(self) -> int:
        return await self.users.count_documents({})

    async def total_promo_count(self) -> int:
        pipeline = [{"$group": {"_id": None, "total": {"$sum": "$promo_count"}}}]
        async for doc in self.users.aggregate(pipeline):
            return doc["total"]
        return 0

    async def total_credits_in_circulation(self) -> int:
        pipeline = [{"$group": {"_id": None, "total": {"$sum": "$credits"}}}]
        async for doc in self.users.aggregate(pipeline):
            return doc["total"]
        return 0

    # -------------------------------------------------------------- coupons

    async def create_coupon(
        self, credits: int, valid_hours: float, max_redemptions: int | None = None
    ) -> str:
        code = _gen_coupon_code()
        await self.coupons.insert_one(
            {
                "_id": code,
                "credits": credits,
                "created_at": _now(),
                "expires_at": _now() + timedelta(hours=valid_hours),
                "max_redemptions": max_redemptions,
                "redeemed_by": [],
            }
        )
        return code

    async def redeem_coupon(self, code: str, user_id: int) -> tuple[str, int, int]:
        """
        Returns (status, credits_awarded, new_balance).
        status is one of: "ok", "invalid", "already_used".
        """
        coupon = await self.coupons.find_one({"_id": code})
        if coupon is None:
            return "invalid", 0, 0

        expires_at = _as_utc_datetime(coupon.get("expires_at"))
        if expires_at is None or expires_at < _now():
            return "invalid", 0, 0

        if user_id in coupon.get("redeemed_by", []):
            return "already_used", 0, 0

        max_redemptions = coupon.get("max_redemptions")
        if max_redemptions is not None and len(coupon.get("redeemed_by", [])) >= max_redemptions:
            return "invalid", 0, 0

        result = await self.coupons.update_one(
            {"_id": code, "redeemed_by": {"$ne": user_id}},
            {"$addToSet": {"redeemed_by": user_id}},
        )
        if result.modified_count == 0:
            return "already_used", 0, 0

        credits = coupon["credits"]
        new_balance = await self.add_credits(user_id, credits)
        return "ok", credits, new_balance

    # ----------------------------------------------------------- moderation

    async def ban_user(self, user_id: int, reason: str | None) -> bool:
        result = await self.users.update_one(
            {"_id": user_id}, {"$set": {"banned": True, "ban_reason": reason}}
        )
        return result.matched_count > 0

    async def unban_user(self, user_id: int) -> bool:
        result = await self.users.update_one(
            {"_id": user_id}, {"$set": {"banned": False, "ban_reason": None}}
        )
        return result.matched_count > 0

    async def is_banned(self, user_id: int) -> bool:
        user = await self.get_user(user_id)
        return bool(user and user.get("banned", False))

    # ------------------------------------------------- duplicate-link guard

    async def try_claim_link(self, link_key: str, user_id: int) -> bool:
        """
        Atomically claims a link for posting. Returns True if this link is
        free to post (fresh, or last posted outside the dedup window) and
        records the claim; returns False if it's still within the window.

        Relies on _id uniqueness: if an existing doc doesn't satisfy the
        "old enough" filter, the upsert's implicit insert collides on _id
        and raises DuplicateKeyError — a clean, race-safe "denied" signal.
        """
        now = _now()
        cutoff = now - timedelta(seconds=constants.DUPLICATE_LINK_WINDOW_SECONDS)
        try:
            await self.posted_links.find_one_and_update(
                {
                    "_id": link_key,
                    "$or": [
                        {"last_posted_at": {"$exists": False}},
                        {"last_posted_at": {"$lte": cutoff}},
                    ],
                },
                {"$set": {"last_posted_at": now, "posted_by": user_id}},
                upsert=True,
            )
            return True
        except DuplicateKeyError:
            return False

    async def release_link_claim(self, link_key: str) -> None:
        """Called if posting fails after a claim was made, so the credit
        refund isn't paired with a link that's now stuck as 'claimed'."""
        await self.posted_links.delete_one({"_id": link_key})

    # ------------------------------------------------------------- reports

    async def create_promo(
        self, promo_id: str, promoter_id: int, channel_message_id: int, link: str | None
    ) -> None:
        await self.promos.insert_one(
            {
                "_id": promo_id,
                "promoter_id": promoter_id,
                "channel_message_id": channel_message_id,
                "link": link,
                "reported_by": [],
                "removed": False,
                "created_at": _now(),
            }
        )

    async def get_promo(self, promo_id: str) -> dict | None:
        return await self.promos.find_one({"_id": promo_id})

    async def add_report(self, promo_id: str, user_id: int) -> int | str | None:
        """
        Returns:
          int    — new report count (report recorded)
          "already_reported" — this user already reported it
          None   — promo doesn't exist or was already removed
        """
        promo = await self.promos.find_one({"_id": promo_id})
        if promo is None or promo.get("removed"):
            return None
        if user_id in promo.get("reported_by", []):
            return "already_reported"

        result = await self.promos.update_one(
            {"_id": promo_id, "reported_by": {"$ne": user_id}},
            {"$addToSet": {"reported_by": user_id}},
        )
        if result.modified_count == 0:
            return "already_reported"

        updated = await self.promos.find_one({"_id": promo_id})
        return len(updated.get("reported_by", []))

    async def mark_promo_removed(self, promo_id: str) -> None:
        await self.promos.update_one({"_id": promo_id}, {"$set": {"removed": True}})

    async def close(self) -> None:
        self._client.close()