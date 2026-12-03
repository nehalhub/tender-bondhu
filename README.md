# Tender Bondhu (টেন্ডার বন্ধু)

A free website that lists Bangladesh government tenders in simple Bangla.

Every day it reads the public tender notices on **bppa.gov.bd**, writes a short
plain-Bangla summary of each one, and publishes the list as a website on
GitHub Pages. It is meant for small contractors and suppliers who find the
official notices hard to read.

> **This is not a government website.** It is an independent, free helper.
> Always check the official notice (each tender links to it) before you bid.

---

## What is in this folder

| Path | What it does |
|---|---|
| `collector/collect.py` | Downloads the latest tender notices from bppa.gov.bd and saves them to `site/data/tenders.json`. |
| `collector/normalize.py` | Cleans the data (Bangla district names, tender type, etc.). Run by `collect.py`. |
| `collector/summarize.py` | Asks Claude (an AI model by Anthropic) to write a short Bangla title, a 1–2 sentence summary and a "things to check" list for each **new** tender. |
| `collector/summary_cache.json` | Saved summaries, so the same tender is never sent to Claude (and never paid for) twice. Created automatically. |
| `site/` | The website itself. |
| `.github/workflows/daily.yml` | The daily automatic update. |

## How the daily update works

Every day at **6:00 AM Bangladesh time** GitHub runs the job in
`.github/workflows/daily.yml`. It:

1. Downloads the newest tenders from bppa.gov.bd (5 pages of each kind).
2. Writes Bangla summaries for tenders it has not seen before.
3. Saves the updated data back into this repository.
4. Publishes the `site/` folder to GitHub Pages.

You do not need to do anything. You can see each run under the **Actions** tab.
A green tick means it worked; a red cross means something failed (click it to
read the log).

If the Claude key is missing or Claude is unavailable, the job still publishes
the tenders – they just appear without a Bangla summary until the next run.

## One-time setup

### 1. Add the Claude API key (for the Bangla summaries)

1. Get an API key from the Anthropic Console: <https://console.anthropic.com>
   → *API Keys* → *Create Key*. Copy it (it starts with `sk-ant-`).
   Add a payment method and, to be safe, set a monthly spend limit there.
2. In your GitHub repository, go to **Settings → Secrets and variables → Actions**.
3. Click **New repository secret**.
4. Name: `ANTHROPIC_API_KEY`  ·  Secret: paste the key  ·  click **Add secret**.

Never paste the key into any file in this repository.

### 2. Turn on GitHub Pages

1. Go to **Settings → Pages**.
2. Under **Build and deployment → Source**, choose **GitHub Actions**.
3. After the next run, the website address appears on that page
   (usually `https://<your-username>.github.io/<repository-name>/`).

### 3. Allow the job to save data

Go to **Settings → Actions → General → Workflow permissions** and choose
**Read and write permissions**, then **Save**. (The job needs this to save
the updated tender list.)

## Run it by hand

On GitHub: **Actions** tab → **Daily tender update** (left side) →
**Run workflow** → **Run workflow**. It takes a few minutes.

On your own computer (optional, needs Python 3.12):

```bash
pip install -r collector/requirements.txt
python collector/collect.py --pages 5 --out site/data/tenders.json
export ANTHROPIC_API_KEY=sk-ant-...        # your key
python collector/summarize.py --limit 5    # try only 5 tenders first
```

Useful options for `summarize.py`:

- `--dry-run` – shows exactly what would be sent to Claude for one tender. Costs nothing, needs no key.
- `--limit N` – summarise at most N new tenders in this run.

## How much will Claude cost?

Model used: **Claude Sonnet 5.5** (`claude-sonnet-5-5`), Anthropic's current
mid-priced model – good Bangla quality at a moderate price.

Prices (per 1 million "tokens"; a token is a small piece of text):
input **$2.00**, output **$10.00**, re-used (cached) instructions **$0.10**.

Rough size of one tender (measured on real data, rounded up):

| Part | Tokens | Price | Cost |
|---|---|---|---|
| Fixed instructions (cached, re-used) | ~1,000 | $0.10 / M | $0.0001 |
| The tender notice itself | ~400 | $2.00 / M | $0.0008 |
| Bangla answer (Bangla uses many tokens) | ~600 | $10.00 / M | $0.0060 |
| **Total per tender** | | | **≈ $0.007** |

For **~300 new tenders a day**:

- per day: 300 × $0.007 ≈ **$2.10**
- per month: $2.10 × 30 ≈ **$63** (about ৳7,500)

Tenders already summarised cost nothing (they are cached), so only *new*
tenders count. If many days have fewer new tenders, the bill is lower.

Ways to spend less:

- Set a monthly limit in the Anthropic Console so you can never be surprised.
- Use the cheaper Claude Haiku 5.5 model (`$0.10` / `$0.50` per million,
  about **$3/month** for the same volume, with somewhat simpler Bangla): in
  GitHub go to **Settings → Secrets and variables → Actions → Variables**
  → **New repository variable**, name `SUMMARY_MODEL`, value `claude-haiku-5-5`.
  Delete the variable to go back to Sonnet. (Already-summarised tenders are
  not redone.)
- Lower `--pages` in the workflow to collect fewer tenders.

## Data and legal notes

- All tender information comes from the **public** BPPA website,
  <https://www.bppa.gov.bd>. Each tender on our site links back to its
  official notice.
- We show only **short summaries and links**. We do **not** copy or host
  tender documents (schedules, BOQ, drawings). Buy/download those from the
  official source (e-GP or the procuring office).
- Collection is **polite**: once a day, a small number of pages, with pauses
  between requests, to avoid putting load on the government server.
- Summaries are written by an AI and may contain mistakes. The official
  notice is always the final word.
- **Tender Bondhu is not a government site** and is not connected to BPPA,
  CPTU or any ministry.
