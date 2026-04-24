# System Architecture

Visual guide to how the batch processing system works.

## High-Level Flow

```
┌─────────────────┐
│  Google Cloud   │
│    Storage      │
│                 │
│  Files with     │
│  yesterday's    │
│  date (JSONL)   │
└────────┬────────┘
         │
         │ 1. List & Read
         │
         ▼
┌─────────────────────────────────────┐
│  Prodloop Batch Processor           │
│                                     │
│  ┌──────────────────────────────┐  │
│  │ 1. gcs_reader.py             │  │
│  │    - Lists files for date    │  │
│  │    - Downloads JSONL         │  │
│  └────────┬─────────────────────┘  │
│           │                         │
│           ▼                         │
│  ┌──────────────────────────────┐  │
│  │ 2. batch_processor.py        │  │
│  │    - Extracts customer name  │  │
│  │    - Parses each line        │  │
│  │    - Minimizes to 2 fields   │  │
│  └────────┬─────────────────────┘  │
│           │                         │
│           ▼                         │
│  ┌──────────────────────────────┐  │
│  │ 3. Paygent SDK               │  │
│  │    - Creates customer        │  │
│  │    - Sends usage metadata    │  │
│  └────────┬─────────────────────┘  │
└───────────┼─────────────────────────┘
            │
            │ 2. POST /api/v2/usage
            │
            ▼
   ┌─────────────────┐
   │  Paygent API    │
   │                 │
   │  - Receives     │
   │    usage        │
   │  - Calculates   │
   │    billing      │
   └─────────────────┘
```

## File Processing Pipeline

```
Input File: ar_20260421_audio_audit_predictions.jsonl

┌────────────────────────────────────────────────┐
│ Line 1: {"request": {...}, "response": {...}}  │
├────────────────────────────────────────────────┤
│ Line 2: {"request": {...}, "response": {...}}  │
├────────────────────────────────────────────────┤
│ Line 15: {"request": {...}, "response": {...}} │
└──────────────────┬─────────────────────────────┘
                   │
                   │ Read all lines
                   ▼
          ┌────────────────┐
          │ Extract         │
          │ Customer ID     │
          │ from filename   │
          └────────┬───────┘
                   │
                   │ "ar_20260421..." → customer_id = "ar"
                   │
                   ▼
          ┌────────────────┐
          │ For each line: │
          │ Minimize data  │
          └────────┬───────┘
                   │
                   ├─► Keep: usageMetadata
                   └─► Keep: modelVersion
                   
                   Remove: request (entire object)
                   Remove: response.candidates
                   Remove: response.finishReason
                   Remove: ... (everything else)
                   
                   ▼
          ┌────────────────┐
          │ Minimized:     │
          │ {              │
          │   "usage...":  │
          │   {...},       │
          │   "model...":  │
          │   "gemini..."  │
          │ }              │
          └────────┬───────┘
                   │
                   │ Send to Paygent
                   ▼
          ┌────────────────┐
          │ Paygent SDK    │
          │ processes      │
          │ billing        │
          └────────────────┘
```

## Deployment Architectures

### Option 1: VM with Cron

```
┌─────────────────────────────────────────────┐
│  Google Compute Engine VM                   │
│  (Running 24/7)                             │
│                                             │
│  ┌────────────────────────────────────┐    │
│  │  Cron Daemon                       │    │
│  │  (Always monitoring time)          │    │
│  │                                    │    │
│  │  Schedule: 0 1 * * *               │    │
│  │  (Every day at 1:00 AM)            │    │
│  └──────────────┬─────────────────────┘    │
│                 │                           │
│                 │ Triggers at 1:00 AM       │
│                 ▼                           │
│  ┌────────────────────────────────────┐    │
│  │  run_batch_cron.sh                 │    │
│  │  - Changes to project directory    │    │
│  │  - Activates virtual environment   │    │
│  │  - Runs: python main.py            │    │
│  │  - Logs to: logs/cron.log          │    │
│  └──────────────┬─────────────────────┘    │
│                 │                           │
│                 │ Executes once, then exits │
│                 ▼                           │
│  ┌────────────────────────────────────┐    │
│  │  Batch Processing                  │    │
│  │  (Runs for ~10 seconds)            │    │
│  │  - Reads GCS                       │    │
│  │  - Processes files                 │    │
│  │  - Sends to Paygent                │    │
│  │  - Exits                           │    │
│  └────────────────────────────────────┘    │
│                                             │
└─────────────────────────────────────────────┘

Cost: VM runs 24/7 = ~$5-15/month
```

### Option 2: Cloud Scheduler + Cloud Run Job

```
┌──────────────────────────────────────────┐
│  Cloud Scheduler                         │
│  (Managed by Google, always running)     │
│                                          │
│  Schedule: 0 1 * * *                     │
│  Timezone: America/Los_Angeles           │
└──────────────┬───────────────────────────┘
               │
               │ At 1:00 AM, sends HTTP POST
               │
               ▼
┌──────────────────────────────────────────┐
│  Cloud Run Job API                       │
│  (Google's trigger endpoint)             │
└──────────────┬───────────────────────────┘
               │
               │ Starts container
               │
               ▼
┌──────────────────────────────────────────┐
│  Container Instance                      │
│  (Created on-demand, exists for ~10s)    │
│                                          │
│  ┌────────────────────────────────┐     │
│  │  Docker Container              │     │
│  │  - Runs: python main.py        │     │
│  │  - Processes files             │     │
│  │  - Exits                       │     │
│  └────────────────────────────────┘     │
│                                          │
│  Container is destroyed after exit       │
└──────────────────────────────────────────┘

Cost: Only charged for ~10 seconds of compute
      = ~$0.0001 per run × 30 days = $0.003/month
      + $0.10/month for Scheduler
      = ~$0.10/month total
```

## Data Flow Detail

### What Data Looks Like at Each Stage

#### 1. Original File in GCS

```jsonl
{"request": {"model": "gemini-3-flash", "contents": [...]}, "response": {"candidates": [...], "usageMetadata": {...}, "modelVersion": "gemini-3-flash-preview"}}
{"request": {...}, "response": {...}}
```

**Size:** ~10-50 KB per line (lots of data)

#### 2. After Parsing (in memory)

```python
{
    "request": {...},  # Full request object
    "response": {
        "candidates": [...],  # Full response
        "usageMetadata": {
            "promptTokenCount": 10803,
            "candidatesTokenCount": 753,
            "thoughtsTokenCount": 6702,
            "promptTokensDetails": [...]
        },
        "modelVersion": "gemini-3-flash-preview"
    }
}
```

**Size:** Still ~10-50 KB

#### 3. After Minimization (before SDK)

```python
{
    "usageMetadata": {
        "promptTokenCount": 10803,
        "candidatesTokenCount": 753,
        "thoughtsTokenCount": 6702,
        "promptTokensDetails": [...]
    },
    "modelVersion": "gemini-3-flash-preview"
}
```

**Size:** ~1-2 KB (90% smaller!)

#### 4. What Paygent Receives

```json
{
    "agentId": "prodloop_1",
    "customerId": "ar",
    "indicator": "prodloop-i-1",
    "rawUsage": {
        "provider": "google",
        "model": "gemini-3-flash-preview",
        "plan": "batch",
        "usageMetadata": {
            "schemaVersion": "1",
            "input": {
                "text": {"tokens": 2247},
                "audio": {"tokens": 8556}
            },
            "output": {
                "text": {"tokens": 7455}
            }
        }
    }
}
```

**Result:** Paygent can calculate billing based on token counts

## Security Architecture

```
┌──────────────────────────────┐
│  Your Local Machine          │
│                              │
│  - Code (no secrets)         │
│  - .env.example (safe)       │
│  - Dockerfile (safe)         │
└──────────────┬───────────────┘
               │
               │ Git push (no secrets)
               │
               ▼
┌──────────────────────────────┐
│  Git Repository              │
│  (GitHub/GitLab)             │
│                              │
│  .gitignore prevents:        │
│  - .env                      │
│  - gcp-auth-json/*.json      │
│  - logs/                     │
└──────────────┬───────────────┘
               │
               │ Deploy
               │
               ▼
┌──────────────────────────────┐
│  Production Environment      │
│  (VM or Cloud Run)           │
│                              │
│  Secrets stored:             │
│  - .env file (VM)            │
│  - Environment vars (Run)    │
│  - Service account (IAM)     │
│                              │
│  ✅ Never in git             │
│  ✅ Not in Docker image      │
│  ✅ Encrypted at rest        │
└──────────────────────────────┘
```

## Component Responsibilities

### gcs_reader.py

**Job:** Interface with Google Cloud Storage

- Lists files matching date pattern
- Downloads file contents
- Handles GCS authentication
- Returns list of parsed JSON objects

**Input:** Date string (e.g., "20260423")  
**Output:** List of dictionaries

### batch_processor.py

**Job:** Process files and orchestrate billing

- Extracts customer ID from filename
- Minimizes each record to allowed fields
- Groups by customer
- Calls Paygent SDK

**Input:** List of dictionaries  
**Output:** Count of sent/skipped records

### config.py

**Job:** Centralized configuration

- Loads environment variables
- Provides default values
- Resolves relative paths
- Calculates target date

**Input:** `.env` file  
**Output:** Configuration constants

### main.py

**Job:** Single execution entry point

- Loads environment
- Calls `run_batch_processing()`
- Handles errors
- Exits

**Input:** None  
**Output:** Exit code (0 = success)

### run_scheduler.py

**Job:** Continuous Python scheduler

- Loads environment
- Schedules daily run
- Keeps process alive
- Calls `run_batch_processing()` at scheduled time

**Input:** None (runs forever)  
**Output:** Logs to stdout

### run_batch_cron.sh

**Job:** Shell wrapper for cron

- Changes to project directory
- Activates virtual environment
- Executes main.py
- Redirects output to log file

**Input:** Called by cron  
**Output:** logs/cron.log

## Error Handling Flow

```
┌────────────────┐
│  File Reading  │
└───────┬────────┘
        │
        ├─ Error? → Log warning → Skip file → Continue
        │
        ▼
┌────────────────┐
│  Parsing       │
└───────┬────────┘
        │
        ├─ Invalid JSON? → Log error → Skip line → Continue
        │
        ▼
┌────────────────┐
│  Minimization  │
└───────┬────────┘
        │
        ├─ Missing fields? → Log warning → Skip record → Continue
        │
        ▼
┌────────────────┐
│  SDK Call      │
└───────┬────────┘
        │
        ├─ Network error? → SDK retries → Logs → Continues
        ├─ API error? → Logged by SDK → Continues
        │
        ▼
┌────────────────┐
│  Complete      │
│  Returns count │
└────────────────┘

Key: System never crashes, always logs, always continues
```

## Monitoring Points

### What to Monitor

```
1. Cron/Scheduler
   ├─ Is it running?
   ├─ Is it triggering at the right time?
   └─ Check: crontab -l OR Cloud Scheduler console

2. File Discovery
   ├─ Are files being found?
   ├─ Is the date calculation correct?
   └─ Check: "Found X files for date" in logs

3. Processing
   ├─ Are records being parsed?
   ├─ How many sent vs skipped?
   └─ Check: "Batch bulk complete: sent=X skipped=Y"

4. Paygent Integration
   ├─ Are usage records appearing?
   ├─ Are customers being created?
   └─ Check: Paygent dashboard

5. Errors
   ├─ Any ERROR level logs?
   ├─ Any repeated failures?
   └─ Check: logs for "ERROR" keyword
```

## Scaling Considerations

### Current Design

- **Single customer per file:** Sequential processing
- **All files processed:** One batch per day
- **No parallelization:** One file at a time

### If You Need to Scale

**More files:** System handles any number of files (processes sequentially)

**Larger files:** 
- Current: Loads entire file into memory
- Solution: Stream processing (read line by line)

**More frequent runs:**
- Current: Once per day
- Solution: Change cron schedule or add multiple schedules

**Multiple regions:**
- Current: Single deployment
- Solution: Deploy to multiple regions with different `GCS_INPUT_PATH`

**Real-time processing:**
- Current: Batch (daily)
- Solution: Use Cloud Functions with GCS triggers instead of cron

---

## Summary

The system is designed to be:

- ✅ **Simple:** Minimal moving parts
- ✅ **Reliable:** Error handling at every step
- ✅ **Secure:** No secrets in code or git
- ✅ **Cost-effective:** Only runs when needed
- ✅ **Maintainable:** Clear separation of concerns
- ✅ **Scalable:** Can handle growing data volumes

**Key Design Principle:** "Do one thing well, every day at 1 AM"
