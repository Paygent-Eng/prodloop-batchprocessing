# Prodloop Batch Processing

Automated daily billing processor for Gemini batch prediction results stored in Google Cloud Storage.

> **📚 New to this project?** Start with the [Documentation Index](DOCS_INDEX.md) to find the right guide for you!

## What It Does

1. **Runs daily at 1:00 AM** (configurable)
2. **Reads yesterday's files** from Google Cloud Storage
3. **Extracts usage data** (tokens, audio duration, etc.) from Gemini batch responses
4. **Sends to Paygent** for billing and tracking

## Quick Start

### Installation

```bash
# Clone or navigate to this directory
cd prodloop-batchprocessing

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies (including Paygent SDK)
pip install -r requirements.txt
```

### Configuration

```bash
# Copy example config
cp .env.example .env

# Edit with your settings
nano .env
```

Required settings:
- `GCS_INPUT_PATH` - Your GCS bucket path
- `PAYGENT_API_KEY` - Your Paygent API key
- `GOOGLE_APPLICATION_CREDENTIALS` - Path to GCP service account key (or leave empty for VM)

### Run Locally

```bash
# One-time run
python main.py

# Or with scheduler (runs daily at time specified in .env)
python run_scheduler.py
```

## Deployment

### 🚀 Quick Start (For Everyone)

**👉 [QUICK_START_CHECKLIST.md](QUICK_START_CHECKLIST.md)** - Interactive checklist with checkboxes
- Step-by-step tasks you can check off
- Separate checklists for VM and Cloud Run options
- Quick reference commands
- Post-deployment verification

### 📖 Complete Guide (For Beginners)

**👉 [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)** - Comprehensive tutorial
- 🔑 How to get your Paygent API key
- 📦 Installing the Paygent SDK
- ☁️ Option 1: VM with Cron (recommended for learning)
- 🚀 Option 2: Cloud Scheduler + Cloud Run (recommended for production)
- 📊 Cost comparison and which to choose
- 🐛 Troubleshooting common issues

### 🔧 SDK Reference

**👉 [PAYGENT_SDK_SETUP.md](PAYGENT_SDK_SETUP.md)** - Paygent SDK quick reference
- Installation instructions
- API key setup
- Code examples
- Advanced usage
- Testing and debugging

### 🏗️ System Architecture

**👉 [ARCHITECTURE.md](ARCHITECTURE.md)** - Technical architecture guide
- System diagrams and data flow
- Component responsibilities
- Deployment architectures (VM vs Cloud Run)
- Security architecture
- Error handling and monitoring

## How It Works

### File Processing

The system looks for files in GCS that:
- Have extension `.json` or `.jsonl`
- Contain yesterday's date in the filename (format: `YYYYMMDD`)
- Are under your configured `GCS_INPUT_PATH`

**Example matching files:**
- `customer_20260423_batch_predictions.jsonl`
- `ar_20260423_audio_audit.json`

### Customer Identification

Customer name is extracted from the filename:
- `ar_20260423_...` → customer: `ar`
- `ezo_renewal_20260423_...` → customer: `ezo_renewal`

The first part before the underscore becomes the customer ID.

### Data Sent to Paygent

For each record, only these fields are sent:
- `usageMetadata` - Token counts, audio duration, etc.
- `modelVersion` - The Gemini model used

Full request/response data stays in GCS; only billing metadata goes to Paygent.

## Configuration Options

All settings in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `GCS_INPUT_PATH` | - | GCS bucket path (e.g., `gs://my-bucket/input/`) |
| `PAYGENT_API_KEY` | - | Your Paygent API key (starts with `pk_`) |
| `GOOGLE_APPLICATION_CREDENTIALS` | - | Path to GCP key file (or empty for VM) |
| `DATE_OFFSET` | `-1` | Days from today (`-1` = yesterday) |
| `DATE_FORMAT` | `%Y%m%d` | Date format in filenames |
| `AGENT_ID` | `prodloop_1` | Paygent agent identifier |
| `INDICATOR` | `prodloop-i-1` | Paygent usage indicator |
| `PLAN` | `batch` | Paygent billing plan |
| `SCHEDULE_AT` | `01:00` | Daily run time (for `run_scheduler.py`) |

## Project Structure

```
prodloop-batchprocessing/
├── main.py                      # One-time execution entry point
├── run_scheduler.py             # Continuous scheduler (Python-based)
├── run_batch_cron.sh           # Shell wrapper for cron
├── batch_processor.py          # Core processing logic
├── gcs_reader.py               # GCS file operations
├── config.py                   # Environment configuration
├── requirements.txt            # Python dependencies
├── .env.example                # Example configuration
├── .gitignore                  # Git ignore rules
├── DEPLOYMENT_GUIDE.md         # 📖 Beginner-friendly deployment guide
├── Dockerfile                  # Docker container config
├── cloudbuild.yaml             # Cloud Build config
├── gcp-auth-json/              # Service account keys (gitignored)
│   └── service-account.json.example
└── scripts/
    ├── vm-setup.sh             # VM setup automation
    └── cloudrun-deploy.sh      # Cloud Run deployment script
```

## Monitoring

### Local/VM

```bash
# View recent logs
tail -50 logs/scheduler.log

# Watch live
tail -f logs/scheduler.log

# Check if scheduler is running
ps aux | grep run_scheduler.py
```

### Cloud Run

```bash
# View logs
gcloud logging read \
  "resource.type=cloud_run_job AND resource.labels.job_name=prodloop-batchprocessing" \
  --limit 50
```

## Troubleshooting

### No files found

Check:
- `GCS_INPUT_PATH` is correct
- Files exist for the target date
- Date string in filenames matches `DATE_FORMAT`

### Authentication errors

Check:
- `PAYGENT_API_KEY` is valid
- `GOOGLE_APPLICATION_CREDENTIALS` path is correct (or empty for VM)
- Service account has Storage Object Viewer role

### Wrong date processed

Check:
- `DATE_OFFSET` (default `-1` = yesterday)
- Timezone (for Cloud Scheduler)

See [DEPLOYMENT_GUIDE.md - Troubleshooting](DEPLOYMENT_GUIDE.md#troubleshooting) for more solutions.

## Security

- ✅ `.env` and `gcp-auth-json/` are in `.gitignore`
- ✅ Example files (`.env.example`, `*.json.example`) are safe to commit
- ✅ Never commit real API keys or service account JSON files

## Support

1. Check logs first
2. Review [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) troubleshooting section
3. Contact your cloud admin for GCP issues
4. Contact Paygent support for billing/API issues

## License

Internal Paygent project.
