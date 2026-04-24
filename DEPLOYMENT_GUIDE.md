# Deployment Guide for Prodloop Batch Processing

**For beginners:** This guide will walk you through deploying your batch processing system to Google Cloud Platform (GCP) step by step.

---

## Assumptions: GCS files, dates, and customer names

**Read this first.** The batch job only picks up files and customers that match what the code expects. If your naming is different, either rename exports in GCS or change the app (see `gcs_reader.py` and `batch_processor.py`).

### Where files live

- You set a bucket + folder in **`.env`** with `GCS_INPUT_PATH=gs://BUCKET-NAME/optional/prefix/`.
- The program lists **all blobs under that prefix** and keeps only file names that look like your target day (next section).

### File type

- **Extensions:** only **`.json`** or **`.jsonl`**.
- **`.json`:** a single object or a JSON array; the app normalizes to a list of records.
- **`.jsonl`:** one JSON object **per line** (typical for Gemini batch exports).

### Date in the file name (which day is processed)

- The “processing day” is **not** the upload time; it is a **date string inside the GCS object name**.
- The string format comes from **`.env`**: `DATE_FORMAT` (default **`%Y%m%d`**), so a typical value is **`20260423`** (24 Apr 2026 in `YYYYMMDD` form).
- **Which calendar day?** The code uses `DATE_OFFSET` (default **`-1`**):
  - **Target date** = *today* on the machine running the job (VM or your laptop) **+** `DATE_OFFSET` days.
  - So with default `-1`, when the job runs on **25 Apr 2026** it looks for **`20260424`** in blob names.
- The blob name must **contain** that `date_str` as a substring (e.g. `.../customer_20260423_batch.jsonl` for target day `20260423`).

| Setting | Default | Meaning |
|--------|---------|--------|
| `DATE_OFFSET` | `-1` | “Yesterday” relative to the day the process runs (local timezone of the host). |
| `DATE_FORMAT` | `%Y%m%d` | How the target date is turned into a string to match in file names. |

**Deploying the VM in `us-central1` does not change the “today”** used here — that comes from the **OS clock** of wherever `main.py` / `run_scheduler.py` runs. Use one timezone consistently or you may be off by a day at boundaries.

### Customer id from the file name (Paygent `customer_id`)

- Only the **base file name** matters (the part after the last `/` in the GCS key).
- The app sets **customer = the first run of characters at the start of the name** until the **first** `_` (underscore), or a `.` in that segment. Examples:
  - `ar_20260423_audio_audit.jsonl` → customer **`ar`**
  - `ezo_renewal_20260423_quality_audit.jsonl` → customer **`ezo`** (the segment *before* the first `_`)

Use names like `acme_20260423_...` if the Paygent customer should be a single id **`acme`**.

### What each line/record should contain (Gemini → Paygent)

- Each line (or each element in a JSON array) is one Gemini batch record.
- The SDK must be able to read **`usageMetadata`** (and **`modelVersion`** for billing). Other fields (full prompt, full response) are not sent to Paygent after minimization; see `batch_processor.py`.

If any of the above is wrong, you will see **“Found 0 files”** or **“No valid responses”** in the logs. Use [Troubleshooting](#troubleshooting) and confirm `GCS_INPUT_PATH`, `DATE_OFFSET`/`DATE_FORMAT`, and that file names include the right `YYYYMMDD`.

---

## Table of Contents
1. [Assumptions: GCS files, dates, and customer names](#assumptions-gcs-files-dates-and-customer-names)
2. [What This System Does](#what-this-system-does)
3. [Before You Start](#before-you-start)
4. [Getting Your Paygent API Key](#getting-your-paygent-api-key)
5. [Option 1: Compute Engine VM + Python scheduler (`schedule`)](#option-1-compute-engine-vm--python-scheduler-schedule)
6. [Option 2: Cloud Scheduler + Cloud Run Job](#option-2-cloud-scheduler--cloud-run-job)
7. [Which Option Should I Choose?](#which-option-should-i-choose)
8. [Testing Your Deployment](#testing-your-deployment)
9. [Troubleshooting](#troubleshooting)

---

## What This System Does

This system automatically:
1. **Runs once per day** at 1:00 AM
2. **Reads files** from Google Cloud Storage (files from yesterday)
3. **Processes usage data** from Gemini batch predictions
4. **Sends billing data** to Paygent for tracking

Think of it like a daily report that automatically collects information and sends it to your accounting system.

---

## Before You Start

### What You'll Need

1. **A Google Cloud Platform (GCP) account**
   - Sign up at: https://cloud.google.com/
   - You'll get $300 in free credits for 90 days

2. **A Paygent account**
   - This is where your usage billing data will be sent

3. **Your batch processing files stored in Google Cloud Storage** under `GCS_INPUT_PATH`
   - They must be `.json` or `.jsonl` and **include the target date** in the file name (see [assumptions](#assumptions-gcs-files-dates-and-customer-names) above), e.g. `acme_20260421_batch_predictions.jsonl`

4. **Basic command-line knowledge**
   - Don't worry! We'll guide you through each command

---

## Getting Your Paygent API Key

### Step 1: Log into Paygent Dashboard

1. Go to your Paygent dashboard: `https://www.withpaygent.com/login` (or your company's Paygent URL)
2. Sign in with your credentials

### Step 2: Navigate to API Keys

1. Click on **Settings** (usually a gear icon ⚙️ in the top-right corner)
2. Look for **API Keys** or **Developers** section in the menu
3. Click on **API Keys**

### Step 3: Generate a New API Key

1. Click the **"Create New API Key"** or **"Generate API Key"** button
2. Give it a name (example: "Prodloop Batch Processing")
3. Select permissions:
   - ✅ **Usage Tracking** (required)
   - ✅ **Customer Management** (required)
4. Click **Create** or **Generate**
5. **IMPORTANT:** Copy the API key immediately! It will look like:
   ```
   pk_1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcd
   ```
6. **Save it somewhere safe** - you won't be able to see it again!

### Step 4: Save Your API Key Securely

Create a text file on your computer called `paygent-api-key.txt` and paste the key there. You'll need this later.

---

## Option 1: Compute Engine VM + Python scheduler (`schedule`)

**Best for:** Learning, small projects, when you want full control

**Cost:** ~$5-15 per month (VM runs 24/7)

**Difficulty:** Medium

**We do not use Linux `crontab` for the daily time.** The app uses the Python library **`schedule`** in `run_scheduler.py`. That script runs a small loop that wakes up every second and fires your job at `SCHEDULE_AT` in `.env` (for example `01:00` for 1:00 AM).

### Your laptop vs a cloud VM (same program, two places)

| Where you run it | What it is | Typical use |
|------------------|------------|-------------|
| **Your Mac or PC (local)** | Terminal on your machine, e.g. `prodloop-batchprocessing` on your Mac | Learning, testing — like your prompt: `(venv) … prodloop-batchprocessing % python run_scheduler.py` |
| **A Compute Engine VM** | A Linux **instance** in GCP; you open **SSH** and run the **same** commands there | Production: leave the VM on 24/7 and keep the scheduler running with `nohup` so it still runs after you close the laptop |

**Rule:** `run_scheduler.py` must **keep running**. If you close the terminal without backgrounding it, the scheduler stops. On a VM, use `nohup … &` (see Step 8).

### Step 1: Create a Virtual Machine

1. **Go to Google Cloud Console**
   - Visit: https://console.cloud.google.com/

2. **Navigate to Compute Engine**
   - In the left menu, click **☰ Menu** → **Compute Engine** → **VM instances**

3. **Create a new VM**
   - Click **"CREATE INSTANCE"** button at the top
   - **Name:** `prodloop-batch-vm`
   - **Region:** Choose one close to you (e.g., `us-central1`)
   - **Machine type:** 
     - Click **"MACHINE TYPE"** dropdown
     - Select **"e2-micro"** (cheapest, good for this task)
   - **Boot disk:**
     - Click **"CHANGE"**
     - Select **"Ubuntu"** → **"Ubuntu 22.04 LTS"**
     - Disk size: **10 GB** (default is fine)
     - Click **"SELECT"**
   - **Firewall:**
     - ✅ Allow HTTP traffic (you can uncheck this, we don't need it)
     - ✅ Allow HTTPS traffic (you can uncheck this too)

4. **Set up service account permissions**
   - Scroll down to **"Identity and API access"**
   - Under **"Access scopes"**, select **"Set access for each API"**
   - Find **"Storage"** and select **"Read Only"**
   - This allows the VM to read from your GCS bucket

5. **Click "CREATE"**
   - Wait 1-2 minutes for the VM to start

### Step 2: Connect to Your VM

1. **Find your VM in the list**
   - You should see `prodloop-batch-vm` with a green checkmark

2. **Click "SSH"**
   - A new browser window will open with a terminal (black screen with text)
   - This is your command line!

### Step 3: Install Required Software

Copy and paste these commands one by one into the terminal:

```bash
# Update the system
sudo apt-get update

# Install Python and tools
sudo apt-get install -y python3 python3-pip python3-venv git

# Verify installation
python3 --version
```

You should see something like `Python 3.10.12` or similar.

### Step 4: Upload Your Code to the VM

**Option A: Using Git (if your code is on GitHub/GitLab)**

```bash
# Clone your repository
git clone YOUR_REPOSITORY_URL
cd prodloop-batchprocessing
```

**Option B: Manual Upload**

1. On your local computer, compress your `prodloop-batchprocessing` folder into a ZIP file
2. In the GCP Console, click the **gear icon** (⚙️) in the top-right of the SSH window
3. Select **"Upload file"**
4. Choose your ZIP file
5. In the terminal, run:
   ```bash
   unzip prodloop-batchprocessing.zip
   cd prodloop-batchprocessing
   ```

### Step 5: Set Up the Environment

```bash
# Create a virtual environment
python3 -m venv venv

# Activate it
source venv/bin/activate

# You should see (venv) at the start of your command line now

# Install dependencies
pip install -r requirements.txt
```

### Step 6: Configure Your Settings

1. **Create your `.env` file**

```bash
# Copy the example file
cp .env.example .env

# Edit it with nano (a simple text editor)
nano .env
```

2. **Fill in your settings:**

Use arrow keys to move around, and type to edit:

```bash
# Google Cloud
GCP_PROJECT_ID=your-project-id-here
GCP_REGION=us-central1
# Leave this empty if using VM's service account
GOOGLE_APPLICATION_CREDENTIALS=

# GCS (Your bucket path)
GCS_INPUT_PATH=gs://your-bucket-name/input-csvs/

# Paygent (paste your API key here)
PAYGENT_API_KEY=pk_your_key_from_step_above
AGENT_ID=prodloop_1
INDICATOR=prodloop-i-1
PLAN=batch

# Date processing (leave as-is)
DATE_OFFSET=-1
DATE_FORMAT=%Y%m%d

# Python scheduler — daily run time (24h clock, your computer/VM local time)
SCHEDULE_AT=01:00
```

3. **Save and exit:**
   - Press `Ctrl + O` (letter O) to save
   - Press `Enter` to confirm
   - Press `Ctrl + X` to exit

### Step 7: One-time test, then the Python scheduler (`run_scheduler.py`)

#### Part A — Run the batch job **once** (no timer)

This checks GCS, Paygent, and your `.env` without waiting for a schedule.

```bash
# Virtual environment on (you should see (venv) in the prompt)
# If not: source venv/bin/activate

python main.py
```

**What to expect (example):**

```text
2026-04-24 10:11:01,084 - gcs_reader - INFO - Found 1 files for date 20260423
2026-04-24 10:11:01,780 - paygent_sdk.client - INFO - [Paygent] Batch bulk complete: sent=15 skipped=0
```

If you see errors, see [Troubleshooting](#troubleshooting).

#### Part B — Run the **scheduler** (daily run using `schedule`)

1. In `.env`, set when the job should run, e.g. `SCHEDULE_AT=01:00` for 1:00 AM, or a few minutes ahead for a quick test (e.g. `SCHEDULE_AT=11:44`).
2. Start the scheduler (same command on **Mac**, **Windows WSL**, or a **Linux VM**):

```bash
cd prodloop-batchprocessing   # or the path where you cloned the project
source venv/bin/activate
python run_scheduler.py
```

**What to expect (real example from a local run):**

```text
(venv) user@MyMac prodloop-batchprocessing % python run_scheduler.py
2026-04-24 11:43:19,118 - __main__ - INFO - Scheduler running: daily at 11:44 (local). Process must stay running. Next: 2026-04-24 11:44:00
2026-04-24 11:44:00,978 - gcs_reader - INFO - Found 1 files for date 20260423
2026-04-24 11:44:01,649 - paygent_sdk.client - INFO - [Paygent] Batch bulk complete: sent=15 skipped=0
2026-04-24 11:44:01,650 - batch_processor - INFO - File: input-csvs/ezo_renewal_20260423_quality_audit_predictions.jsonl | Customer: ezo | Sent: 15 | Skipped: 0
2026-04-24 11:44:01,650 - batch_processor - INFO - Batch billing completed. Total files: 1, Total sent: 15
```

- The first line is from `run_scheduler.py`: it shows **which clock time** it will fire next.
- The lines after that are the **actual batch job** (same as `main.py` would print).
- Leave this terminal open, or use **Step 8** to run in the background. Press **Ctrl+C** to stop the scheduler.

#### Part C — After SSH into a **VM** (production)

The commands are the same; only the path changes, e.g. `cd ~/prodloop-batchprocessing` on the server. Use **Step 8** to run in the background so the job still runs after you disconnect.

---

### Step 8: Run the scheduler in the **background** (VM or any Linux server)

**When:** You want 1:00 AM runs **every day** without keeping a terminal open.

```bash
cd ~/prodloop-batchprocessing
source venv/bin/activate
nohup python run_scheduler.py >> logs/scheduler.log 2>&1 &
```

- Output goes to `logs/scheduler.log` (create the folder if needed: `mkdir -p logs`).
- On your **local Mac** you can use the same `nohup` line if you want it to survive closing the window (still stops if the Mac sleeps/shuts down — use a **VM** for 24/7).

---

### Step 9 (optional): Start the scheduler automatically after a **VM reboot**

If the VM restarts, `run_scheduler.py` is not running until you start it again. You can use **one** `@reboot` cron line that only launches the Python scheduler (not the old `run_batch_cron.sh`).

1. **Create a startup script** (replace `YOUR_USERNAME` with `whoami` on the VM):

```bash
nano ~/start_batch_scheduler.sh
```

Paste (adjust the `cd` path if your project lives elsewhere):

```bash
#!/bin/bash
cd /home/YOUR_USERNAME/prodloop-batchprocessing
source venv/bin/activate
mkdir -p logs
nohup python run_scheduler.py >> logs/scheduler.log 2>&1 &
```

Save: `Ctrl+O`, `Enter`, `Ctrl+X`

2. **Make it executable:**

```bash
chmod +x ~/start_batch_scheduler.sh
```

3. **Run it on every boot:**

```bash
crontab -e
```

Add this single line (again, fix the path and username):

```text
@reboot /home/YOUR_USERNAME/start_batch_scheduler.sh
```

This is **Linux cron used only for reboot** — your **daily** time still comes from `SCHEDULE_AT` inside `run_scheduler.py`, not from crontab times like `0 1 * * *`.

---

### Step 10: Monitor the scheduler

**Check if it's running:**

```bash
ps aux | grep run_scheduler.py
```

**View the logs:**

```bash
# View recent logs
tail -50 logs/scheduler.log

# Watch logs in real-time
tail -f logs/scheduler.log
```

**Stop the scheduler if needed:**

```bash
# Find the process ID
ps aux | grep run_scheduler.py

# Kill it (replace 12345 with the actual process ID)
kill 12345
```

**Restart the scheduler:**

```bash
cd ~/prodloop-batchprocessing
source venv/bin/activate
nohup python run_scheduler.py >> logs/scheduler.log 2>&1 &
```

---

## Option 2: Cloud Scheduler + Cloud Run Job

**Best for:** Production systems, automatic scaling, minimal maintenance

**Cost:** ~$0.10-0.50 per month (only pay when it runs)

**Difficulty:** Advanced

### Prerequisites

Before starting, you need:
1. [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed on your local computer
2. [Google Cloud SDK (gcloud)](https://cloud.google.com/sdk/docs/install) installed on your computer
3. Basic familiarity with Docker

### Step 1: Enable Required APIs

1. **Go to Google Cloud Console**
   - Visit: https://console.cloud.google.com/

2. **Enable APIs**
   - In the search bar at the top, type: "APIs & Services"
   - Click on **"APIs & Services" → "Enable APIs and Services"**
   - Enable these APIs (search for each and click "ENABLE"):
     - ✅ Cloud Run API
     - ✅ Cloud Scheduler API
     - ✅ Cloud Build API
     - ✅ Container Registry API

### Step 2: Install Paygent SDK Locally First

On your **local computer** (not a VM):

```bash
# Navigate to your project
cd /path/to/Paygent/prodloop-batchprocessing

# Create virtual environment
python3 -m venv venv

# Activate it
# On macOS/Linux:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# Install the Paygent SDK
pip install -r requirements.txt
```

### Step 3: Build and Push Docker Image

1. **Set your GCP project**

```bash
# Replace with your actual project ID
gcloud config set project YOUR_PROJECT_ID
```

2. **Build the Docker image**

```bash
# From the prodloop-batchprocessing folder
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/prodloop-batchprocessing
```

This will take 2-5 minutes. You'll see a lot of text scrolling by - that's normal!

### Step 4: Create Service Account

A service account is like a "robot user" that will run your job.

```bash
# Create the service account
gcloud iam service-accounts create prodloop-batch-runner \
  --display-name "Prodloop Batch Processing Service Account"

# Give it permission to read from your GCS bucket
# Replace YOUR_BUCKET_NAME with your actual bucket
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member "serviceAccount:prodloop-batch-runner@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
  --role "roles/storage.objectViewer"
```

### Step 5: Create the Cloud Run Job

```bash
gcloud run jobs create prodloop-batchprocessing \
  --image gcr.io/YOUR_PROJECT_ID/prodloop-batchprocessing \
  --region us-central1 \
  --service-account prodloop-batch-runner@YOUR_PROJECT_ID.iam.gserviceaccount.com \
  --set-env-vars "GCS_INPUT_PATH=gs://your-bucket/input-csvs/" \
  --set-env-vars "PAYGENT_API_KEY=pk_your_key_here" \
  --set-env-vars "AGENT_ID=prodloop_1" \
  --set-env-vars "INDICATOR=prodloop-i-1" \
  --set-env-vars "PLAN=batch" \
  --set-env-vars "DATE_OFFSET=-1" \
  --max-retries 1 \
  --task-timeout 10m \
  --memory 512Mi
```

**Replace:**
- `YOUR_PROJECT_ID` with your GCP project ID
- `your-bucket` with your GCS bucket name
- `pk_your_key_here` with your Paygent API key

### Step 6: Test the Job

```bash
# Run it manually to test
gcloud run jobs execute prodloop-batchprocessing --region us-central1 --wait
```

### Step 7: Create the Daily Schedule

```bash
gcloud scheduler jobs create http prodloop-batch-daily \
  --location us-central1 \
  --schedule "0 1 * * *" \
  --time-zone "America/Los_Angeles" \
  --uri "https://us-central1-run.googleapis.com/apis/run.googleapis.com/v1/namespaces/YOUR_PROJECT_ID/jobs/prodloop-batchprocessing:run" \
  --http-method POST \
  --oauth-service-account-email prodloop-batch-runner@YOUR_PROJECT_ID.iam.gserviceaccount.com
```

**Important:** Change `America/Los_Angeles` to your timezone! Common options:
- `America/New_York` (Eastern Time)
- `America/Chicago` (Central Time)
- `America/Denver` (Mountain Time)
- `America/Los_Angeles` (Pacific Time)
- `Europe/London`
- `Asia/Tokyo`

### Step 8: Test the Scheduler

```bash
# Trigger it manually
gcloud scheduler jobs run prodloop-batch-daily --location us-central1
```

### Step 9: View Logs

```bash
# View recent logs
gcloud logging read "resource.type=cloud_run_job AND resource.labels.job_name=prodloop-batchprocessing" --limit 50
```

---

## Which Option Should I Choose?

### Choose **Option 1 (VM with Cron)** if:
- ✅ You're new to cloud computing
- ✅ You want to learn and understand each step
- ✅ You're comfortable with SSH and command line
- ✅ You don't mind a VM running 24/7
- ✅ Budget isn't a major concern ($5-15/month is acceptable)

### Choose **Option 2 (Cloud Scheduler + Cloud Run)** if:
- ✅ You want the cheapest option (~$0.10/month)
- ✅ You're familiar with Docker
- ✅ You want a "serverless" solution
- ✅ You want automatic scaling and monitoring
- ✅ You prefer managed services

### Comparison Table

| Feature | VM + Cron | Cloud Scheduler + Run |
|---------|-----------|----------------------|
| **Monthly Cost** | $5-15 | $0.10-0.50 |
| **Setup Difficulty** | ⭐⭐ Medium | ⭐⭐⭐ Advanced |
| **Maintenance** | Medium (OS updates) | Low (managed) |
| **Scaling** | Manual | Automatic |
| **Logs** | File-based | Cloud Logging |
| **Monitoring** | Manual | Built-in |
| **Best for** | Learning, small scale | Production, cost-sensitive |

**My Recommendation:**
- **If you're learning:** Start with Option 1
- **For production systems:** Use Option 2

---

## Testing Your Deployment

### How to Know It's Working

1. **Check the logs** (see commands in each option above)
2. **Look for these success messages:**
   ```
   Found 1 files for date 20260423
   Batch bulk complete: sent=15 skipped=0
   Batch billing completed. Total files: 1, Total sent: 15
   ```

3. **Check Paygent Dashboard**
   - Log into your Paygent account
   - Go to **Usage** or **Billing** section
   - You should see new usage records for your customers

### Manual Testing (Before Cron/Scheduler Runs)

**For VM (Option 1):**
```bash
cd ~/prodloop-batchprocessing
source venv/bin/activate
python main.py
```

**For Cloud Run (Option 2):**
```bash
gcloud run jobs execute prodloop-batchprocessing --region us-central1 --wait
```

---

## Troubleshooting

### Problem: "No files found for date"

**Cause:** No files in GCS match yesterday's date

**Solution:**
1. Check your `GCS_INPUT_PATH` is correct
2. Verify files exist: Go to GCS Console → Your Bucket → Check for files
3. Make sure filenames contain the date in format: `YYYYMMDD` (e.g., `20260423`)

**Test with today's date:**
Edit `.env` and change:
```bash
DATE_OFFSET=0
```
Then run again.

---

### Problem: "GOOGLE_APPLICATION_CREDENTIALS file not found"

**Cause:** The path to your GCP credentials is wrong

**Solution for VM:**
Leave `GOOGLE_APPLICATION_CREDENTIALS` empty in `.env`:
```bash
GOOGLE_APPLICATION_CREDENTIALS=
```

The VM's service account will be used automatically.

---

### Problem: "Permission denied" when accessing GCS

**Cause:** Service account doesn't have read access to bucket

**Solution:**
```bash
# Give the service account read access
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member "serviceAccount:prodloop-batch-runner@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
  --role "roles/storage.objectViewer"
```

---

### Problem: "Invalid Paygent API key"

**Cause:** API key is wrong, expired, or doesn't have permissions

**Solution:**
1. Go back to [Getting Your Paygent API Key](#getting-your-paygent-api-key)
2. Generate a new key
3. Make sure it has **Usage Tracking** and **Customer Management** permissions
4. Update your `.env` file with the new key

---

### Problem: Scheduler not running

**Cause:** Process died or wasn't started

**Solution:**
1. Check if it's running:
   ```bash
   ps aux | grep run_scheduler.py
   ```

2. If not running, check the logs for errors:
   ```bash
   tail -50 ~/prodloop-batchprocessing/logs/scheduler.log
   ```

3. Restart it:
   ```bash
   cd ~/prodloop-batchprocessing
   source venv/bin/activate
   nohup python run_scheduler.py >> logs/scheduler.log 2>&1 &
   ```

4. Verify it started:
   ```bash
   ps aux | grep run_scheduler.py
   ```

### Problem: Scheduler runs but job doesn't execute at scheduled time

**Cause:** Wrong time in `.env` or timezone issue

**Solution:**
1. Check your `.env` file:
   ```bash
   grep SCHEDULE_AT ~/prodloop-batchprocessing/.env
   ```

2. Make sure time is in 24-hour format: `01:00` not `1:00 AM`

3. The time is in the **VM's local timezone**. Check VM timezone:
   ```bash
   date
   timedatectl
   ```

4. Test with a time 2 minutes from now:
   - Edit `.env`: `SCHEDULE_AT=14:35` (if it's currently 14:33)
   - Restart scheduler
   - Watch logs: `tail -f logs/scheduler.log`

---

### Problem: "ModuleNotFoundError: No module named 'paygent_sdk'"

**Cause:** Paygent SDK not installed or virtual environment not activated

**Solution:**
```bash
# Activate the virtual environment first
source venv/bin/activate

# Then reinstall dependencies
pip install -r requirements.txt
```

---

### Getting More Help

1. **Check the logs:**
   - VM: `tail -50 ~/prodloop-batchprocessing/logs/scheduler.log`
   - Cloud Run: Use the GCP Console → Cloud Run → Jobs → View Logs

2. **Restart the scheduler:**
   ```bash
   cd ~/prodloop-batchprocessing
   source venv/bin/activate
   # Stop old process if running
   pkill -f run_scheduler.py
   # Start new one
   nohup python run_scheduler.py >> logs/scheduler.log 2>&1 &
   ```

3. **Contact your team's cloud admin** if you're stuck on GCP permissions

4. **Contact Paygent support** for API key or billing issues

5. **Documentation:**
   - [Google Cloud Documentation](https://cloud.google.com/docs)
   - [Paygent Documentation](https://docs.paygent.com) (or your company's docs)

---

## Summary

Congratulations! You've deployed your batch processing system. Here's what happens now:

1. 🕐 **Every day at 1:00 AM**, the Python scheduler triggers the job
2. 📂 **Reads files** from Google Cloud Storage (yesterday's date)
3. 📊 **Processes usage data** from Gemini batch predictions
4. 💰 **Sends billing to Paygent** automatically
5. 📝 **Logs everything** so you can verify it worked

**The scheduler runs continuously** in the background, checking the time and triggering the job when it's 1:00 AM.

**Next steps:**
- Monitor the logs for the first week: `tail -f logs/scheduler.log`
- Verify data appears in Paygent dashboard
- Make sure the scheduler process stays running
- Set up the reboot script (Step 9) so it auto-starts

**Maintenance:**
- Check logs weekly: `tail -50 logs/scheduler.log`
- Verify scheduler is running: `ps aux | grep run_scheduler.py`
- Update the code when new versions are released
- Rotate API keys every 6-12 months for security

**To change the run time:**
1. Edit `.env`: Change `SCHEDULE_AT=01:00` to your desired time
2. Restart the scheduler: `pkill -f run_scheduler.py && cd ~/prodloop-batchprocessing && source venv/bin/activate && nohup python run_scheduler.py >> logs/scheduler.log 2>&1 &`

You're all set! 🎉
