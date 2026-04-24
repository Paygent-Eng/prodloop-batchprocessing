# Quick Start Checklist

Use this checklist to deploy your batch processing system step by step.

## Before You Begin

- [ ] I have a Google Cloud Platform account
- [ ] I have a Paygent account
- [ ] I have batch prediction files in Google Cloud Storage
- [ ] I'm comfortable using the command line

**Estimated time:** 30-60 minutes

---

## Step 1: Get Your Paygent API Key

- [ ] Log into Paygent Dashboard
- [ ] Navigate to Settings → API Keys
- [ ] Click "Generate API Key"
- [ ] Name it: `Prodloop Batch Processing`
- [ ] Select permissions: Usage Tracking + Customer Management
- [ ] Copy the key (starts with `pk_`)
- [ ] Save it to a text file: `paygent-api-key.txt`

**📖 Detailed instructions:** [DEPLOYMENT_GUIDE.md - Getting Your Paygent API Key](DEPLOYMENT_GUIDE.md#getting-your-paygent-api-key)

---

## Step 2: Choose Your Deployment Option

### Option A: VM with Cron (Recommended for beginners)
- ✅ Easier to set up
- ✅ Good for learning
- 💰 Cost: ~$5-15/month

**→ Go to [Checklist for Option A](#checklist-for-option-a-vm-with-cron)**

### Option B: Cloud Scheduler + Cloud Run (Recommended for production)
- ✅ Cheapest option
- ✅ Serverless, auto-scaling
- 💰 Cost: ~$0.10/month

**→ Go to [Checklist for Option B](#checklist-for-option-b-cloud-scheduler--cloud-run)**

---

## Checklist for Option A: VM with Cron

### Create the VM

- [ ] Open Google Cloud Console
- [ ] Go to Compute Engine → VM instances
- [ ] Click "CREATE INSTANCE"
- [ ] Name: `prodloop-batch-vm`
- [ ] Machine type: `e2-micro`
- [ ] Boot disk: Ubuntu 22.04 LTS, 10 GB
- [ ] Identity: Set Storage to "Read Only"
- [ ] Click "CREATE"
- [ ] Wait for green checkmark

### Connect and Setup

- [ ] Click "SSH" on your VM
- [ ] Run: `sudo apt-get update`
- [ ] Run: `sudo apt-get install -y python3 python3-pip python3-venv git`
- [ ] Verify: `python3 --version`

### Upload Your Code

Choose one:

**Option: Via Git**
- [ ] Run: `git clone YOUR_REPO_URL`
- [ ] Run: `cd prodloop-batchprocessing`

**Option: Manual Upload**
- [ ] Zip your `prodloop-batchprocessing` folder
- [ ] In SSH window: Click ⚙️ → Upload file
- [ ] Run: `unzip prodloop-batchprocessing.zip`
- [ ] Run: `cd prodloop-batchprocessing`

### Install Dependencies

- [ ] Run: `python3 -m venv venv`
- [ ] Run: `source venv/bin/activate`
- [ ] Verify: You see `(venv)` at the start of your prompt
- [ ] Run: `pip install -r requirements.txt`
- [ ] Wait for installation to complete (~2 minutes)

### Configure Settings

- [ ] Run: `cp .env.example .env`
- [ ] Run: `nano .env`
- [ ] Set `GCP_PROJECT_ID` to your GCP project ID
- [ ] Set `GCS_INPUT_PATH` to your bucket path (e.g., `gs://my-bucket/input/`)
- [ ] Set `PAYGENT_API_KEY` to your key from Step 1
- [ ] Leave `GOOGLE_APPLICATION_CREDENTIALS` empty
- [ ] Press `Ctrl+O`, then `Enter`, then `Ctrl+X` to save

### Test It

- [ ] Run: `python main.py`
- [ ] Check output for: "Found X files" and "Batch bulk complete"
- [ ] If errors, check [Troubleshooting](DEPLOYMENT_GUIDE.md#troubleshooting)

### Set Up Daily Schedule

- [ ] Verify `.env` has `SCHEDULE_AT=01:00` (or your desired time)
- [ ] Test the scheduler first: `python run_scheduler.py`
- [ ] You should see: "Scheduler running: daily at 01:00..."
- [ ] Press `Ctrl+C` to stop
- [ ] Run in background: `nohup python run_scheduler.py >> logs/scheduler.log 2>&1 &`
- [ ] Verify it's running: `ps aux | grep run_scheduler.py`
- [ ] Check logs: `tail -f logs/scheduler.log` (press `Ctrl+C` to exit log view)

### (Optional) Auto-start on VM Reboot

- [ ] Create startup script: `nano ~/start_batch_scheduler.sh`
- [ ] Paste script content (see DEPLOYMENT_GUIDE.md Step 9)
- [ ] Replace `YOUR_USERNAME` with result of `whoami`
- [ ] Save: `Ctrl+O`, `Enter`, `Ctrl+X`
- [ ] Make executable: `chmod +x ~/start_batch_scheduler.sh`
- [ ] Add to crontab: `crontab -e`
- [ ] Add line: `@reboot /home/YOUR_USERNAME/start_batch_scheduler.sh`
- [ ] Replace `YOUR_USERNAME` and save

### Verify It Works

- [ ] Check scheduler is running: `ps aux | grep run_scheduler.py`
- [ ] View logs: `tail -50 logs/scheduler.log`
- [ ] Wait until after scheduled time (1:00 AM by default)
- [ ] Check logs again for execution: `tail -50 logs/scheduler.log`
- [ ] Look for: "Found X files" and "Batch bulk complete"
- [ ] Check Paygent dashboard for new usage records

**✅ You're done! The Python scheduler runs continuously and will trigger the job every day at your scheduled time.**

---

## Checklist for Option B: Cloud Scheduler + Cloud Run

### Prerequisites

- [ ] I have Docker Desktop installed on my computer
- [ ] I have Google Cloud SDK (`gcloud`) installed
- [ ] I'm familiar with Docker basics

**Don't have these?** → Use [Option A](#checklist-for-option-a-vm-with-cron) instead

### Enable APIs

- [ ] Go to Google Cloud Console
- [ ] Search for "APIs & Services"
- [ ] Enable these APIs:
  - [ ] Cloud Run API
  - [ ] Cloud Scheduler API
  - [ ] Cloud Build API
  - [ ] Container Registry API

### Local Setup

- [ ] Open terminal on your computer
- [ ] Navigate to: `cd /path/to/prodloop-batchprocessing`
- [ ] Run: `python3 -m venv venv`
- [ ] Activate: `source venv/bin/activate` (macOS/Linux) or `venv\Scripts\activate` (Windows)
- [ ] Run: `pip install -r requirements.txt`

### Build Docker Image

- [ ] Run: `gcloud config set project YOUR_PROJECT_ID`
- [ ] Run: `gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/prodloop-batchprocessing`
- [ ] Wait 2-5 minutes for build to complete
- [ ] Look for "SUCCESS" message

### Create Service Account

- [ ] Run:
  ```bash
  gcloud iam service-accounts create prodloop-batch-runner \
    --display-name "Prodloop Batch Processing Service Account"
  ```
- [ ] Run (replace YOUR_BUCKET_NAME):
  ```bash
  gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
    --member "serviceAccount:prodloop-batch-runner@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
    --role "roles/storage.objectViewer"
  ```

### Create Cloud Run Job

- [ ] Prepare this command (fill in YOUR values):
  ```bash
  gcloud run jobs create prodloop-batchprocessing \
    --image gcr.io/YOUR_PROJECT_ID/prodloop-batchprocessing \
    --region us-central1 \
    --service-account prodloop-batch-runner@YOUR_PROJECT_ID.iam.gserviceaccount.com \
    --set-env-vars "GCS_INPUT_PATH=gs://your-bucket/input/" \
    --set-env-vars "PAYGENT_API_KEY=pk_your_key" \
    --set-env-vars "AGENT_ID=prodloop_1" \
    --set-env-vars "INDICATOR=prodloop-i-1" \
    --set-env-vars "PLAN=batch" \
    --max-retries 1 \
    --task-timeout 10m \
    --memory 512Mi
  ```
- [ ] Replace `YOUR_PROJECT_ID`, `your-bucket`, and `pk_your_key`
- [ ] Run the command
- [ ] Wait for "Creating..."
- [ ] Look for success message

### Test the Job

- [ ] Run: `gcloud run jobs execute prodloop-batchprocessing --region us-central1 --wait`
- [ ] Check output for success
- [ ] If errors, check logs in GCP Console

### Create Daily Schedule

- [ ] Prepare this command (fill in YOUR_PROJECT_ID and timezone):
  ```bash
  gcloud scheduler jobs create http prodloop-batch-daily \
    --location us-central1 \
    --schedule "0 1 * * *" \
    --time-zone "America/Los_Angeles" \
    --uri "https://us-central1-run.googleapis.com/apis/run.googleapis.com/v1/namespaces/YOUR_PROJECT_ID/jobs/prodloop-batchprocessing:run" \
    --http-method POST \
    --oauth-service-account-email prodloop-batch-runner@YOUR_PROJECT_ID.iam.gserviceaccount.com
  ```
- [ ] Replace `YOUR_PROJECT_ID` and set your timezone
- [ ] Run the command
- [ ] Look for success message

### Test the Schedule

- [ ] Run: `gcloud scheduler jobs run prodloop-batch-daily --location us-central1`
- [ ] Check Cloud Run logs in GCP Console
- [ ] Verify job executed successfully
- [ ] Check Paygent dashboard for usage records

**✅ You're done! The system will run every day at 1:00 AM.**

---

## Post-Deployment Checklist

### Verify Everything Works

- [ ] Check logs for the first week
- [ ] Verify data appears in Paygent dashboard
- [ ] Monitor for any error messages
- [ ] Ensure correct customers are being billed

### Documentation

- [ ] Save your configuration (API keys, project IDs) in a secure location
- [ ] Document any custom changes you made
- [ ] Share access with team members who need it

### Security

- [ ] Never commit `.env` file to git
- [ ] Never commit service account JSON files
- [ ] Rotate API keys every 6-12 months
- [ ] Limit GCP permissions to minimum required

### Maintenance

- [ ] Set calendar reminder to check logs weekly
- [ ] Set calendar reminder to rotate API keys in 6 months
- [ ] Subscribe to Paygent updates (if available)
- [ ] Keep the code repository up to date

---

## Quick Reference Commands

### VM (Option A)

```bash
# View logs
tail -50 ~/prodloop-batchprocessing/logs/scheduler.log

# Watch logs live
tail -f ~/prodloop-batchprocessing/logs/scheduler.log

# Check if scheduler is running
ps aux | grep run_scheduler.py

# Stop scheduler
pkill -f run_scheduler.py

# Start scheduler
cd ~/prodloop-batchprocessing
source venv/bin/activate
nohup python run_scheduler.py >> logs/scheduler.log 2>&1 &

# Run job manually (one-time)
cd ~/prodloop-batchprocessing
source venv/bin/activate
python main.py
```

### Cloud Run (Option B)

```bash
# View logs
gcloud logging read \
  "resource.type=cloud_run_job AND resource.labels.job_name=prodloop-batchprocessing" \
  --limit 50

# Run manually
gcloud run jobs execute prodloop-batchprocessing --region us-central1 --wait

# View job details
gcloud run jobs describe prodloop-batchprocessing --region us-central1

# View scheduler details
gcloud scheduler jobs describe prodloop-batch-daily --location us-central1
```

---

## Need Help?

### Common Issues

**"No files found"**
- Check `GCS_INPUT_PATH` in `.env`
- Verify files exist in GCS with correct date format
- Try `DATE_OFFSET=0` to test with today's files

**"Permission denied"**
- Check service account has Storage Object Viewer role
- Verify API key has correct permissions

**"Invalid API key"**
- Regenerate key in Paygent dashboard
- Make sure key has Usage Tracking + Customer Management permissions
- Check for typos or extra spaces

**"Scheduler not running" (VM Option A)**
- Check: `ps aux | grep run_scheduler.py`
- View logs: `tail -50 logs/scheduler.log`
- Restart: `pkill -f run_scheduler.py && cd ~/prodloop-batchprocessing && source venv/bin/activate && nohup python run_scheduler.py >> logs/scheduler.log 2>&1 &`

### Resources

- 📖 [Full Deployment Guide](DEPLOYMENT_GUIDE.md)
- 🔧 [Paygent SDK Setup](PAYGENT_SDK_SETUP.md)
- 📝 [README](README.md)
- 🐛 [Troubleshooting](DEPLOYMENT_GUIDE.md#troubleshooting)

### Getting Support

1. Check the logs first
2. Review the troubleshooting section
3. Contact your cloud admin for GCP issues
4. Contact Paygent support for API/billing issues

---

## Success Criteria

You'll know it's working when:

✅ **VM (Option A):** Scheduler process is running: `ps aux | grep run_scheduler.py`
✅ **VM (Option A):** Logs show scheduler status: "Scheduler running: daily at 01:00..."
✅ Logs show "Found X files for date YYYYMMDD"
✅ Logs show "Batch bulk complete: sent=X skipped=0"
✅ No error messages in logs
✅ New usage records appear in Paygent dashboard
✅ Correct customers are being billed
✅ Job executes automatically at scheduled time

**Congratulations! Your batch processing system is live! 🎉**
