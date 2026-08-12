# MiSun ✨ — Free Promotion Bot

Users promote their Telegram groups, channels, or bots for free by spending
credits. Credits come from a starter bonus, referrals, or owner-issued
coupons. Every promotion is validated (only real Telegram group/channel/bot
links are accepted) and posted straight into your public promotion channel.

## How it works

- New users get **50 starter credits**
- `/promote <link>` costs **10 credits**, one promotion per **hour**
- `/invite` gives a referral link — every **5 friends** who join earns the
  referrer **+100 credits** (10 friends = +100 total, and so on)
- `/redeem <code>` — owner-issued coupons top up credits, with an expiry
  and optional max-redemption cap
- `/profile` — credits, promos posted, invites, referral earnings, cooldown
  status

## Owner commands

| Command | Description |
|---|---|
| `/createcoupon <credits> <hours> [max_uses]` | Create a redeemable coupon |
| `/broadcast` | Reply to any message, or `/broadcast <text>` |
| `/stats` | Total users, promotions posted, credits in circulation |
| `/ping` | Latency check |
| `/commands` | Full owner command list |

## Project structure

```
misun-bot/
├── misun/
│   ├── __main__.py
│   ├── app.py
│   ├── config.py
│   ├── constants.py          # persona, economy rules, premium emoji
│   ├── keyboards.py          # styled buttons (Bot API 9.4)
│   ├── storage.py            # MongoDB — atomic credit/cooldown/referral logic
│   ├── utils/
│   │   └── linkcheck.py      # validates & classifies t.me links
│   └── handlers/
│       ├── start.py
│       ├── promote.py
│       ├── invite.py
│       ├── profile.py
│       ├── redeem.py
│       ├── help_menu.py
│       └── owner.py
├── assets/start.jpg
├── .env.example
├── Dockerfile
├── requirements.txt
└── README.md
```

## Setup

1. Create the bot via [@BotFather](https://t.me/BotFather); grab the token.
2. Get your user id from [@userinfobot](https://t.me/userinfobot).
3. Create a private **logger group** and a public **promotion channel**;
   add the bot as admin to both (the promo channel needs "Post Messages").
   Get both chat ids (forward a message from each to @userinfobot).
4. Copy `.env.example` → `.env`, fill in `BOT_TOKEN`, `BOT_USERNAME`,
   `OWNER_ID`, `LOGGER_GROUP_ID`, `PROMO_CHANNEL_ID`, `MONGO_URI`.
5. Drop a photo at `assets/start.jpg` (optional — falls back to text-only).

```bash
pip install -r requirements.txt
python -m misun
```

### Docker / Railway

```bash
docker build -t misun-bot .
docker run --env-file .env misun-bot
```

## Link validation

- `t.me/username` / `@username` links are resolved live via `get_chat` and
  classified as **Channel**, **Group**, or **Bot**.
- `t.me/+HASH` / `t.me/joinchat/HASH` private invite links are accepted on
  format alone (bots can't resolve invite links without joining) and
  labeled generically.
- Anything that isn't a Telegram link is rejected outright.

## License

MIT — see `LICENSE`.
