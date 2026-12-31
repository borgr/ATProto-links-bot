# CoLab links relay

Relays links shared in the CoLab Discord `#papers-links-n-sharing` channels to:
- **Bluesky** — posts to [@colab-links.bsky.social](https://bsky.app/profile/colab-links.bsky.social)
- **Semble** — adds cards to the *CoLab Links* collection
- **Mastodon** — posts to [@colab_links@mastodon.social](https://mastodon.social/@colab_links) (off until a token is set)
- **RSS/Atom feed + web page** — published at https://borgr.github.io/ATProto-links-bot/

## How it runs (recommended: zero-maintenance)

A **scheduled GitHub Action** (`.github/workflows/relay.yml`) is scheduled hourly,
but GitHub skips many scheduled runs, so expect a few runs a day at irregular times. Each
run scans the last 30 days of channel history and posts anything new. A committed
ledger (`backfill_done.json`) records what's already been posted, so nothing is
duplicated. There is **no server and no always-on process** — each link
is held until the next 9am New York time (`POST_HOUR` / `POST_TZ` in the workflow) and
goes out with the first run after that. A run that starts up to 5.5 hours early waits for
the hour; on days when GitHub starts none in that window, posts go out later.

If a run fails (e.g. a key expired, or Semble's API changed), GitHub emails the repo
owner. That's the only monitoring you need.

### Setup (one time)
1. Push this repo to GitHub.
2. **Settings → Secrets and variables → Actions → New repository secret**, add:
   - `DISCORD_BOT_TOKEN`
   - `ATPROTO_APP_PASSWORD`  (Bluesky app password for colab-links)
   - `SEMBLE_API_KEY`
3. **Actions tab → relay → Run workflow** to test. Then it runs on schedule.

> Scheduled workflows are paused after 60 days of no repo activity (GitHub policy);
> the ledger commits keep it active while links keep coming. Re-enable with one click.

## Run it for your own Discord server

The setup above is for this deployment. To relay your own server's channel to your own
accounts, you need a copy of the repo, four credentials, and a few edited lines.
Any target you leave without credentials is skipped, so you can start with just Bluesky.

### 1. Copy the repo and clear CoLab's state
Fork the repo, then open the **Actions** tab of your fork and enable workflows (GitHub
turns scheduled workflows off in forks). Clone your fork and empty the CoLab ledger and
feed so you start clean:

```
echo '[]' > backfill_done.json
echo '[]' > feed_items.json
rm -rf docs/*
git commit -am "Start with an empty ledger and feed" && git push
```

### 2. Make a Discord bot that can read the channel
1. https://discord.com/developers/applications → **New Application**.
2. **Bot** → **Reset Token**, copy it. This is `DISCORD_BOT_TOKEN`.
3. On the same page, under **Privileged Gateway Intents**, turn on
   **Message Content Intent**. The bot asks for it, and Discord refuses the connection
   if it is off.
4. **OAuth2 → URL Generator**: scope `bot`, permissions **View Channels** and
   **Read Message History**. Open the generated URL and add the bot to your server.
   If the channel is private, give the bot's role access to it.

### 3. Get the other credentials
| Secret | Where |
|---|---|
| `ATPROTO_APP_PASSWORD` | Log in to Bluesky as the account that will post → https://bsky.app/settings/app-passwords → **Add App Password** |
| `SEMBLE_APP_PASSWORD` | Semble logs in with Bluesky, so this is a Bluesky app password of the account that **owns the Semble collection** (it may be the same account as above) |
| `MASTODON_ACCESS_TOKEN` | Optional. See the Mastodon section below |
| `DISCORD_WEBHOOK_URL` | Optional, for failure alerts. Discord channel → **Edit Channel → Integrations → Webhooks → New Webhook → Copy Webhook URL** |

Add each one at **Settings → Secrets and variables → Actions → New repository secret**.

### 4. Find your Semble collection ID
Create the collection on https://semble.so first. Its page URL does not contain the ID
the API needs (a UUID), so ask the API. With `SEMBLE_HANDLE` and `SEMBLE_APP_PASSWORD`
in a local `.env` (`cp .env.example .env`):

```
pip install -r requirements.txt
python -c "import json, relay; print(json.dumps(relay._semble_request(relay.SEMBLE_LIST_MINE), indent=1))"
```

Copy the `id` of your collection. Several IDs, comma-separated, add each link to all of them.

### 5. Edit the workflow
In `.github/workflows/relay.yml`, change the non-secret values to yours:

| Line | Set to |
|---|---|
| `ATPROTO_HANDLE` | the posting Bluesky account, e.g. `mylab-links.bsky.social` |
| `SEMBLE_HANDLE` | the Bluesky handle that owns the Semble collection |
| `SEMBLE_COLLECTION_IDS` | the ID from step 4 |
| `MASTODON_BASE_URL` | your Mastodon instance, if you use one |
| `MASTODON_ACCOUNT` | your relay's Mastodon username; a token for any other account is refused |
| `DISCORD_CHANNEL_MATCH` | text in your channel's name. Every channel whose name contains it is relayed, e.g. `papers` matches `#papers` and `#papers-nlp` |
| `POST_HOUR`, `POST_TZ` | the hour and time zone to post at, e.g. `"9"` and `Europe/Paris`; `POST_HOUR: ""` posts on the next run |
| `PAGES_BASE_URL` | `https://<your-user>.github.io/<your-repo>` |
| `--exclude-substr "..."` | delete this argument; it skips one CoLab message |

To title the feed page, add `FEED_TITLE: My lab's paper links` under `PAGES_BASE_URL`.
`slack_relay.yml` stays dormant as long as you add no `SLACK_BOT_TOKEN` secret.

### 6. Turn on the feed page (optional)
**Settings → Pages → Deploy from a branch → `main` / `/docs`**.

### 7. First run
**Actions → relay → Run workflow**. The first run posts every link from the last
30 days that is past its posting hour. To post only links shared from now on, run this locally once instead, then
commit and push the ledger it writes:

```
python backfill.py --seed-only
git commit -am "Mark existing history as done" && git push
```

## Files
| File | Purpose |
|---|---|
| `relay.py` | Config + helpers (Bluesky, Semble, Mastodon), and an optional **always-on** live listener (real-time). Not needed if you use the scheduled Action. |
| `backfill.py` | The catch-up/import job the Action runs. Flags below. |
| `build_feed.py` | Renders `feed_items.json` into `docs/feed.xml` (Atom) + `docs/index.html`. |
| `service.sh` | Manage the optional macOS LaunchAgent (laptop always-on mode). |
| `backfill_done.json` | De-dupe ledger (committed, persists state). |
| `feed_items.json` | Content archive the feed is built from (committed, persists state). |
| `docs/` | Published site (GitHub Pages): the RSS/Atom feed + browsable HTML list. |

### `backfill.py` flags
```
--run semble|bluesky|mastodon|all   which target(s) to post to ("both"/"all" = all enabled)
--since-days N              only scan the last N days (default: all history)
--max N                     cap messages posted this run
--exclude-substr "..."      skip messages containing this text (used to skip a test post)
--seed-only                 mark current history as done WITHOUT posting (cutover helper)
```

## Mastodon

The Mastodon target is **off until you set a token** — no token means the target is
silently skipped, so nothing breaks. To turn it on:

1. Create/choose a dedicated account; this deployment uses
   [mastodon.social](https://mastodon.social), which has open sign-up. Some servers approve
   accounts by hand, and there is no **Development** menu until they do. The relay marks the
   account as a bot automatically on first run.
2. Logged in **as that account**, **Preferences → Development → New application**, scopes `read:accounts`,
   `write:statuses`, `write:media`, `write:accounts`. Copy the **access token**.
3. Add it as GitHub secret `MASTODON_ACCESS_TOKEN` (and to local `.env` for `check_keys.py`).

Behavior: 500-char posts, threads posted as `unlisted` replies (root stays public) so a long
message doesn't flood the timeline, and a **drip cap** (`MASTODON_MAX_PER_RUN`, default 8)
so a backlog trickles out over successive runs rather than all at once. Point it at any
other instance with `MASTODON_BASE_URL`, and set `MASTODON_ACCOUNT` to the account's username:
a token for any other account is refused.

## RSS/Atom feed + web page

Every run refreshes `feed_items.json` (a content archive of scanned link-messages) and
`build_feed.py` renders it into `docs/feed.xml` (Atom) and `docs/index.html`, published via
GitHub Pages at **https://borgr.github.io/ATProto-links-bot/**. No account, no cost, nothing
to expire — anyone can subscribe in a feed reader or bridge it elsewhere. The feed's
`<updated>` is the newest item's timestamp, so runs with no new links produce no commit.

## Maintenance & troubleshooting

**Health check:** `python check_keys.py` verifies the Discord, Bluesky, and Semble
credentials in your local `.env`.

**Alerts:** a failed run pings Discord (as "ATProto-links-bot CI") **and** emails the repo
owner. Alerts are **de-duplicated** — only the first failure after a success pings, so an
ongoing outage won't spam you every hour.

**Secrets live in TWO places that can drift apart:**
- **GitHub repo secrets** (Settings → Secrets and variables → Actions) — used by the
  scheduled run: `DISCORD_BOT_TOKEN`, `ATPROTO_APP_PASSWORD`, `SEMBLE_API_KEY`,
  `DISCORD_WEBHOOK_URL`.
- **Local `.env`** — used only for local runs / `check_keys.py`.
- A run can fail in CI while `.env` looks fine (or vice-versa). Check both.

**Most common failure — Semble `preflight failed (HTTP 401)`:** the `SEMBLE_API_KEY`
secret is invalid or out of sync. Fix:
1. `python check_keys.py` — is the Semble key in `.env` valid?
   - **Valid** → GitHub's secret is just stale. Re-sync it (no new key needed):
     `sed -n 's/^SEMBLE_API_KEY=//p' .env | tr -d '\n' | gh secret set SEMBLE_API_KEY -R borgr/ATProto-links-bot`
   - **Invalid** → make a fresh key at semble.so, put it in `.env` *and* the GitHub secret.
2. Re-run: `gh workflow run relay.yml -R borgr/ATProto-links-bot`. Links that failed are
   **not** marked done, so they auto-post on the next successful run (no manual backfill).

**Semble API** is undocumented alpha (`network.cosmik.*` on `api.semble.so/api`) — the most
likely thing to change. If `card.addUrl` starts rejecting the payload, re-inspect the web
app's network calls.

**Local dev:** `cp .env.example .env`, fill it, `pip install -r requirements.txt`, then
`python backfill.py` (scan only), and `python test_chunking.py && python test_semble.py`.

## Two ways to run, pick one (don't run both — they'd double-post)
- **Scheduled Action** (recommended): batched, free, no machine to babysit.
- **Always-on LaunchAgent** (`./service.sh start`): real-time, but tied to a machine
  being on/online. To switch from this to the Action cleanly, see the cutover note in
  the setup conversation: stop the service, run `python backfill.py --seed-only`, then
  enable the Action.
