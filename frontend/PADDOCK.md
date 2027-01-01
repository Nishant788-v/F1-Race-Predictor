# The Paddock

The Paddock is a non-commercial reading list and a set of individually sourced editorial briefs. Visit [the local index](http://127.0.0.1:5173/#/paddock) or [a brief](http://127.0.0.1:5173/#/paddock/red-bull-radio). Race results, features and championship tables are independent of these stories.

## What updates

| Material | How it gets here | What visitors see |
| --- | --- | --- |
| Formula 1 headlines | [Official RSS](https://www.formula1.com/en/latest/all.xml) and the linked article’s publication metadata | Unchanged title, UTC publication time, publisher and direct external link |
| Editorial briefs | Reviewed entries in `data/paddock/editorial.json` | An original summary, takeaways, source, related entities and archive photography |
| Photos | Existing car, driver, circuit and homepage asset records | Locally hosted illustrations with their own credits. They can show a different event or season. |

The feed updates links only. The editorial selection, summaries, featured interview, new publisher permissions and editorial subject tags require review. An existing brief does not change when its source changes. An editor must update it and deploy the site. RSS entries never generate quotations, opinions, rumours or summaries.

## One-time deployment after approval

1. Merge the reviewed implementation into `main`. This includes `.github/workflows/paddock.yml`. GitHub requires scheduled workflows and the manual dispatch definition to be on the [default branch](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule). This workflow also restricts execution to main.
2. Under Actions, choose **Refresh Paddock headlines** and **Run workflow** on main. Leave **Publish** unchecked. Check the one-day review artifact. This mode does not publish.
3. After approval, allow Actions to write the dedicated `paddock-data` branch, and set the repository Actions variable `PADDOCK_ENABLED` to `true`. The variable is deliberately absent by default. Run manually with **Publish** selected for the first delivery, or wait for the next scheduled run. No personal token or paid API key is required.
4. Confirm that [the public feed](https://raw.githubusercontent.com/Nishant788-v/F1-Race-Predictor/paddock-data/headlines.json) exists. Set `VITE_PADDOCK_URL` to that exact URL for the approved build. Without it, both development and production read the bundled snapshot and make no remote feed requests. If the host sets a Content Security Policy, allow connections to `https://raw.githubusercontent.com` and `https://api.github.com`. The repository must remain publicly readable for this setup. A private deployment needs an alternative public JSON endpoint with CORS enabled. Never place credentials in the browser.
5. Inspect the next scheduled run and the page’s update label. To pause publication, unset the variable or disable the workflow. The previous file remains available.

The schedule uses minute 23 of each UTC hour. GitHub-hosted runners work while the developer’s computer is off. Runs can be delayed or dropped. GitHub can [disable scheduled runs after 60 days of inactivity](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) in a public repository. Monitor Actions and the on-page warning.

## Data path and failures

- Each job retrieves the last public snapshot when one exists. The first run seeds from bundled links. The read-only job runs offline tests, then reads up to ten feed candidates to find three eligible articles. It fetches only approved HTTPS paths, rejects redirects, pauses between articles, limits response size and bounds retries, including Retry-After. The complete read has a six-minute limit.
- The RSS currently omits dates. The updater checks the linked article’s `datePublished`, requires a timezone, normalizes to UTC and rejects future dates and conflicting calendar days. A day-only editorial source stays day-only. A content ID survives a publisher slug change. Fresh records supersede matching cached records. Up to six newest unique headlines are retained to handle partial feeds without building an article archive.
- A separate restricted write job compares files byte for byte. Identical content preserves the previous timestamp and creates no commit. A changed list goes to a data-only branch containing just `headlines.json`. It never writes to main. A failed fetch, failed validation or failed push leaves the previous remote file in place.
- With a configured endpoint, the browser starts with the packaged data or a newer validated browser cache. It checks at first use, then approximately every 15 minutes while a Paddock section is visible in an active tab. Returning to a tab also checks when due. The browser combines validated external links with the bundled briefs in newest-first order. It never downloads article bodies. A later feed update needs no site rebuild.
- **RSS updated** is the snapshot timestamp. **Checked** can be later when the public Actions API confirms a successful scheduled check without a content change. **Refresh unavailable** indicates a failed fetch, check or workflow. After three hours without a confirmed check the page warns that headlines may be out of date. API limits, offline browsing, browser storage settings and network caches can affect these indicators. An old article alone is not evidence of an outage.
- The normal development server uses the local snapshot. A test build can set `VITE_PADDOCK_URL` to a controlled feed with the same schema. Custom endpoints use the file timestamp only. The scheduled path is independent of the local machine.

## Local checks in PowerShell

From the repository root, the first command refreshes the local reading list. The second exercises only the standalone delivery file.

```powershell
python scripts/update_paddock.py
python scripts/update_paddock.py --delivery build/v0610-phase7/delivery
python -m unittest discover -s scripts -p "test_update_paddock.py"
node --test frontend/tests/paddock.test.mjs
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run dev
```

The local updater writes `news.json` and `metadata.json` under `data/paddock`. It checks the prior digest, stages replacements and rolls back failed writes. A failed source keeps its prior entries, records the failure in metadata and returns a nonzero exit code. An editorial change should use a stable slug, a verified source URL, the publisher’s date and explicit driver, constructor, circuit and season/round IDs where relevant. RSS associations use names from the project and conservative team matching. Check ambiguous names manually. The event key separates races with identical round numbers in different years.

## Publisher review

Reviewed 30–31 December 2026. Recheck permissions before changing use or monetising the site.

| Source | Decision |
| --- | --- |
| [Formula 1 RSS terms](https://www.formula1.com/en/information/legal-notices.7egvZU48hzrypubGBNcQKt) | Non-commercial use only. Direct links with unedited titles supplement original material. No intermediary reader, advertising, feed excerpts, commercial redistribution or publisher photos. |
| [FIA publications](https://api.fia.com/file/25107/download) | Copyright restrictions apply. Use individual decisions as factual references after review. No automatic copying. The tested FIA news page also denied automated access. |
| [Mercedes newsroom](https://www.mercedesamgf1.com/news/curtain-comes-down-on-2026-season-as-post-season-test-concludes-in-abu-dhabi) and [Verstappen.com](https://news.verstappen.com/en/article/6389) | Accessible dated sources for manual briefs. No syndication rights assumed. The tested McLaren newsroom requests returned 403 and were excluded. |
| [Motorsport.com RSS](https://www.motorsport.com/rss/) and [Pirelli RSS](https://press.pirelli.com/myrss/) | Subscriptions are offered. Permission to redistribute through this product was not established. No polling. |
| [Grand Prix Picks API](https://grandprixpicks.com/f1-news-api) | Offers attributed display under its plan terms. Requires a key and was not enabled. |
| Atom | Parser tested offline. No additional approved production source. |

Every brief carries its original link. See the local photo credits and `src/data/carAssets.json`, `profileAssets.json`, `venues.json` and `layouts/SiteFooter.tsx` for attribution. Do not transfer a photo licence to the accompanying reporting or vice versa.
