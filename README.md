# Slack to Webex Migration

This tool migrates your Slack channel history (messages, bots, attachments, and files) into a Webex space. It reads Slack export JSON files from the `message_data` folder and posts them in order to a Webex room.

---

## Table of Contents

- [Prerequisites](#prerequisites)
- [Step 1: Export Data from Slack](#step-1-export-data-from-slack)
- [Step 2: Add JSON Files to message_data](#step-2-add-json-files-to-message_data)
- [Step 3: Set Up Slack Token (Optional)](#step-3-set-up-slack-token-optional)
- [Step 4: Set Up Webex Token](#step-4-set-up-webex-token)
- [Step 5: Get Webex Room ID](#step-5-get-webex-room-id)
- [Step 6: Configure and Run](#step-6-configure-and-run)
- [What Gets Migrated](#what-gets-migrated)
- [Resume and Logs](#resume-and-logs)
- [Troubleshooting](#troubleshooting)

---

## Prerequisites

- **Python 3.7 or higher**  
  Check: `python --version`
- **Dependencies:**  
  `pip install -r requirements.txt`
- A **Slack workspace** where you can export data (admin or owner for full export).
- A **Webex account** and a **Webex room** where the bot will post messages.

---

## Step 1: Export Data from Slack

Slack does not provide a simple “Export” button for regular users. You get JSON files in one of these ways:

### Option A: Slack Export (Workspace Admin)

If you are a **Slack workspace admin or owner**:

1. Go to [Slack](https://slack.com) and sign in to your workspace.
2. Click your **workspace name** (top left) → **Settings & administration** → **Workspace settings**.
3. In the left sidebar, open **Import/Export Data** (under “Settings”).
4. Choose **Export**.
5. Select the date range and what to include (e.g. **public channels**, and optionally **private channels** and **direct messages** if allowed).
6. Click **Start Export**. Slack prepares a ZIP file (can take a while for large workspaces).
7. When ready, **download the ZIP** and extract it on your computer.

**Inside the ZIP you’ll see a folder structure like:**

```
Slack_Export_YYYY-MM-DD/
├── channels/           (or similar)
│   ├── general/
│   │   ├── 2019-01-01.json
│   │   ├── 2019-01-02.json
│   │   └── ...
│   ├── random/
│   │   └── ...
```

The **JSON files** in those channel folders are what this tool expects. You will copy them into `message_data` (see Step 2).

### Option B: Slack API (Channel History)

If you cannot do a full workspace export, you can use the Slack API to export a single channel:

1. Create a Slack app at [api.slack.com/apps](https://api.slack.com/apps) with the **Bot User OAuth Token**.
2. Add the **`channels:history`** scope (and **`users:read`** if you want to resolve user names).
3. Use the Slack API method [`conversations.history`](https://api.slack.com/methods/conversations.history) to fetch messages and save the response as JSON (e.g. one file per day or per channel).
4. Save those JSON files and place them in `message_data` (see Step 2).

### Option C: Third-Party or Custom Export

Some teams use third-party backup tools or custom scripts that produce JSON files in a similar format (array of message objects with `ts`, `text`, `user` or `username`, etc.). As long as the structure matches what the script expects, you can put those JSON files in `message_data` as well.

**Important:** File URLs in exports may include tokens that expire. For best results, run the migration soon after exporting and ensure the script can reach Slack’s file URLs if you want to migrate file attachments.

---

## Step 2: Add JSON Files to message_data

1. **Locate the `message_data` folder** in this project (same folder as the migration script).
2. **Copy all Slack export JSON files** into `message_data`:
   - From a Slack export ZIP: copy the contents of each channel folder (e.g. `general/*.json`, `random/*.json`) into `message_data`.
   - You can mix files from different channels; the tool processes everything in date order by filename (if names look like `YYYY-MM-DD.json`).
3. **Keep filenames clear.** Names like `2020-06-04.json`, `2025-07-01.json` work well. The script reads every `.json` file in `message_data`.

**Example layout:**

```
testcursor/
├── message_data/
│   ├── 2019-02-06.json
│   ├── 2020-06-04.json
│   ├── 2025-07-01.json
│   └── ... (all your Slack JSON files)
├── fast_migrate_multiple_files.py
├── fast_migrate_message_data.bat
├── fast_migrate_message_data.ps1
├── env
└── README.md
```

Do **not** put the JSON files in subfolders inside `message_data`; keep them directly in `message_data`.

---

## Step 3: Set Up Slack Token (Optional)

The Slack token is **optional**. It is used only to resolve Slack user IDs to display names when the export does not already include a `username` (or `user_profile`) on each message.

- If your JSON already has **`username`** or **`user_profile`** (e.g. from bot messages or certain exports), names can show correctly **without** a token.
- If you see “Unknown User” or raw user IDs and want real names, then set up a Slack bot token.

**How to get a Slack bot token:**

1. Go to [api.slack.com/apps](https://api.slack.com/apps) and sign in.
2. Click **Create New App** → **From scratch**. Name it (e.g. “Migration Bot”) and select your workspace.
3. In the app, go to **OAuth & Permissions** (left sidebar).
4. Under **Bot Token Scopes**, click **Add an OAuth Scope** and add:
   - **`users:read`** (to resolve user IDs to names)
   - Optionally **`channels:history`** if you use the same app to fetch channel history.
5. At the top of the same page, click **Install to Workspace** (or **Reinstall to Workspace**). Approve the permissions.
6. After installation, copy the **Bot User OAuth Token**. It starts with **`xoxb-`**.

You will put this token in the `env` file as `SLACK_TOKEN` (see Step 6). If you leave `SLACK_TOKEN` empty or omit it, the tool still runs but may show “Unknown User” or user IDs for some messages.

---

## Step 4: Set Up Webex Token

The migration posts messages to Webex using a **Bot** and its access token. You need to create a bot and get a token.

1. Go to [developer.webex.com](https://developer.webex.com) and sign in with your Webex account.
2. Click **My Webex Apps** (or **Documentation** → **Getting Started**).
3. Click **Create a New App** → choose **Bot**.
4. Fill in:
   - **Bot name** (e.g. “Slack Migration Bot”).
   - **Bot username** (unique, e.g. `slack-migration-bot`).
   - **Icon** (optional).
   - **Description** (optional).
5. Click **Add Bot**. On the next screen you’ll see:
   - **Bot Access Token** — copy this and store it securely.  
     This is your **Webex token** (used as `WEBEX_TOKEN` in the `env` file).
6. **Add the bot to the room** where you want messages to appear:
   - In Webex, open that room.
   - Use the room menu (e.g. “Add people” / “Add app”) and add the bot by its name or username.

You will paste the **Bot Access Token** into the `env` file as `WEBEX_TOKEN` (Step 6).

---

## Step 5: Get Webex Room ID

The script needs the **room ID** of the Webex space where the bot will post.

**Method 1: Webex API (recommended)**

1. Ensure your bot is in the room (see Step 4).
2. Get your bot’s **access token** (same as `WEBEX_TOKEN`).
3. Call the Webex API:
   ```http
   GET https://webexapis.com/v1/rooms
   Authorization: Bearer YOUR_WEBEX_TOKEN
   ```
   You can use a tool like Postman, or run in a terminal:
   ```bash
   curl -H "Authorization: Bearer YOUR_WEBEX_TOKEN" https://webexapis.com/v1/rooms
   ```
4. In the JSON response, find the room you want. Its **`id`** is the **Webex Room ID** (long string like `Y2lzY29zcGFyazovL3VzL1JPT00v...`). Use this as `WEBEX_ROOM_ID` in the `env` file.

**Method 2: From the Webex app URL**

1. In the Webex app (desktop or web), open the room.
2. Look at the browser URL. It often looks like:
   `https://webex.com/spaces/ROOM_ID_GOES_HERE`  
   or similar. The room ID is the long segment in the path. Copy it into `env` as `WEBEX_ROOM_ID`.

**Method 3: Using a small script**

You can list rooms with a one-liner (replace `YOUR_WEBEX_TOKEN`):

```bash
curl -s -H "Authorization: Bearer YOUR_WEBEX_TOKEN" https://webexapis.com/v1/rooms | python -c "import sys,json; [print(r['title'], r['id']) for r in json.load(sys.stdin).get('items',[])]"
```

Pick the room you want and use its `id` as `WEBEX_ROOM_ID`.

---

## Step 6: Configure and Run

### Configure the `env` file

In the project folder, open the **`env`** file and set the three variables. Use your actual values; keep the file private and do not commit it to version control.

**On Windows (PowerShell), `env` can look like this:**

```powershell
# Required: Webex (needed for migration)
$env:WEBEX_TOKEN = "YOUR_WEBEX_BOT_ACCESS_TOKEN"
$env:WEBEX_ROOM_ID = "YOUR_WEBEX_ROOM_ID"

# Optional: Slack (for resolving user names; leave empty if not needed)
$env:SLACK_TOKEN = "xoxb-your-slack-bot-token"
```

Replace:

- **`YOUR_WEBEX_BOT_ACCESS_TOKEN`** — the token from Step 4 (Create a New App → Bot).
- **`YOUR_WEBEX_ROOM_ID`** — the room ID from Step 5.
- **`xoxb-your-slack-bot-token`** — the Slack bot token from Step 3, or leave as empty string if you don’t use it.

Save the file.

### Load environment and run

**Option 1: Use the batch/PowerShell launchers (easiest)**

- **Windows:** Double-click **`fast_migrate_message_data.bat`**, or in PowerShell run **`.\fast_migrate_message_data.ps1`**.  
  These scripts set the same variables as in `env` (or you can edit them to match your `env`), then run the migration for `message_data/*.json`.

**Option 2: Load `env` and run Python**

In PowerShell, from the project folder:

```powershell
. .\env
python fast_migrate_multiple_files.py
```

When prompted for a file pattern, press **Enter** to use the default **`message_data/*.json`**, or type that pattern explicitly.

The script will:

- Read all JSON files in `message_data`.
- Sort and process messages in order.
- Post them to the Webex room (with optional Slack user resolution if `SLACK_TOKEN` is set).
- Create **`fast_migration.log`** and optionally **`migration_progress.json`** and **`slack_users_mapping.json`** for resume and caching.

---

## What Gets Migrated

- **Text messages** — with sender and timestamp; uses `username` from JSON when present, or Slack API lookup if `SLACK_TOKEN` is set.
- **Bot messages** — e.g. “X has joined the channel,” integration messages; uses `username` or bot name from the export.
- **Messages with attachments** — e.g. CircleCI, Bitbucket, GitHub; the script formats pretext, text, author, and footer from the `attachments` array.
- **File attachments** — files referenced in messages are downloaded from Slack (if URLs are still valid) and uploaded to Webex.
- **Threads** — replies are posted as threaded replies in Webex when the parent message was already migrated.

Channel-join messages and empty messages may be skipped. See **`fast_migration.log`** for details.

---

## Resume and Logs

- **Resume:** If the run is interrupted, run the same command again. The script uses **`migration_progress.json`** (and optionally **`slack_users_mapping.json`**) to skip already processed messages and continue.
- **Logs:** Check **`fast_migration.log`** for progress, errors, and which messages were sent or skipped.

---

## Troubleshooting

- **“Unknown User” in Webex:**  
  Your export may not include `username`/`user_profile`. Set **`SLACK_TOKEN`** (Step 3) and ensure the token has **`users:read`** and is from the same workspace as the export. If the workspace is different, user resolution may fail; the migration still runs.

- **“user_not_found” from Slack:**  
  The Slack token’s workspace does not match the workspace that produced the export. Use a bot token from the same workspace, or run without `SLACK_TOKEN` and accept “Unknown User” where names aren’t in the JSON.

- **Webex 401 / 403:**  
  Check that **`WEBEX_TOKEN`** is the bot’s access token and that the bot has been **added to the room**. Verify **`WEBEX_ROOM_ID`** is correct (e.g. from `GET /v1/rooms`).

- **No messages in Webex:**  
  Confirm JSON files are in **`message_data`** (not in a subfolder), that **`env`** is loaded (e.g. `. .\env`) or the batch/PS1 script sets the variables, and that the file pattern is **`message_data/*.json`** (or equivalent).

- **File attachments missing:**  
  Slack export file URLs often include time-limited tokens. Re-export from Slack and run the migration soon after, or accept that some file links may no longer be downloadable.

---

## Project Files

| File or folder               | Purpose |
|-----------------------------|--------|
| `fast_migrate_multiple_files.py` | Main migration script |
| `fast_migrate_message_data.bat`  | Windows: double-click to run |
| `fast_migrate_message_data.ps1`  | PowerShell launcher |
| `env`                       | Set `WEBEX_TOKEN`, `WEBEX_ROOM_ID`, and optionally `SLACK_TOKEN` |
| `message_data/`             | Put all Slack export JSON files here |
| `README.md`                 | This file |
| `requirements.txt`          | Python dependencies |

After a run you may also see: `fast_migration.log`, `migration_progress.json`, `slack_users_mapping.json`. These can be deleted to start a completely fresh run (or kept for resume and user caching).
