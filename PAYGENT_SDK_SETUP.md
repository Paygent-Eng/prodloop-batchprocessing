# Paygent SDK Setup Guide

Quick reference for installing and configuring the Paygent SDK.

## Installation

### Option 1: From requirements.txt (Recommended)

```bash
# This project already includes the SDK in requirements.txt
pip install -r requirements.txt
```

### Option 2: Direct Installation

```bash
# If paygent-sdk is published to PyPI
pip install paygent-sdk

# Or install from local path (during development)
pip install -e /path/to/paygent-sdk-pyhton
```

## Getting Your API Key

### Step-by-Step

1. **Login to Paygent Dashboard**
   - URL: `https://dashboard.paygent.com` (or your company's URL)

2. **Navigate to Settings**
   - Click ⚙️ Settings → API Keys

3. **Create New Key**
   - Click "Generate API Key"
   - Name: `Prodloop Batch Processing`
   - Permissions needed:
     - ✅ Usage Tracking
     - ✅ Customer Management

4. **Copy & Save**
   - Copy the key (starts with `pk_`)
   - **Important:** Save it immediately - you won't see it again!

### Key Format

```
pk_1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcd
```

## Basic Usage

### Initialize Client

```python
from paygent_sdk import Client

# Create client
client = Client(api_key="pk_your_key_here")
```

### Send Batch Usage (Single)

```python
# For a single Gemini batch response
client.send_batch_usage(
    agent_id="prodloop_1",
    customer_id="customer_123",
    indicator="batch-prediction",
    response_json=gemini_response,  # Your Gemini API response
    customer_name="Acme Corp",  # Optional
)
```

### Send Batch Usage (Bulk)

```python
# For multiple responses from the same customer
result = client.send_batch_usage_bulk(
    agent_id="prodloop_1",
    customer_id="customer_123",
    indicator="batch-prediction",
    responses=list_of_responses,  # List of Gemini responses
    customer_name="Acme Corp",  # Optional
)

print(f"Sent: {result['sent']}, Skipped: {result['skipped']}")
```

## Configuration

### Environment Variables

```bash
# .env file
PAYGENT_API_KEY=pk_your_key_here
AGENT_ID=prodloop_1
INDICATOR=prodloop-i-1
PLAN=batch
```

### In Code

```python
import os
from dotenv import load_dotenv
from paygent_sdk import Client

# Load environment variables
load_dotenv()

# Create client
client = Client(api_key=os.environ["PAYGENT_API_KEY"])
```

## What Data Gets Sent?

### For Batch Processing

Only these fields from Gemini responses:

1. **`usageMetadata`** - Token counts and usage stats
   ```json
   {
     "promptTokenCount": 10803,
     "candidatesTokenCount": 753,
     "thoughtsTokenCount": 6702,
     "promptTokensDetails": [
       {"modality": "TEXT", "tokenCount": 2247},
       {"modality": "AUDIO", "tokenCount": 8556}
     ]
   }
   ```

2. **`modelVersion`** - Model identifier
   ```json
   {
     "modelVersion": "gemini-3-flash-preview"
   }
   ```

**Note:** Full request/response content is NOT sent to Paygent.

## Troubleshooting

### "Invalid API Key"

**Check:**
- Key format: Must start with `pk_`
- No extra spaces or quotes
- Key has required permissions (Usage Tracking, Customer Management)

**Solution:**
```python
# Verify key is loaded
import os
print(f"API Key: {os.environ.get('PAYGENT_API_KEY', 'NOT SET')}")
```

### "Customer create error 500"

**Cause:** Too many parallel create requests (bulk operations)

**Solution:** Already fixed in latest version - bulk operations now create customer once per batch, not per record.

### "ModuleNotFoundError: No module named 'paygent_sdk'"

**Cause:** SDK not installed in current environment

**Solution:**
```bash
# Activate virtual environment first
source venv/bin/activate  # macOS/Linux
# or
venv\Scripts\activate  # Windows

# Then install
pip install -r requirements.txt
```

### "No usage showing in Paygent dashboard"

**Check:**
1. API key is valid and has permissions
2. Script ran successfully (check logs)
3. Data is in Paygent (may take a few minutes to appear)
4. Correct customer_id is being used

**Verify in code:**
```python
# Enable debug logging
import logging
logging.basicConfig(level=logging.DEBUG)

# Then run your script
```

## SDK Architecture

### How It Works

```
Your App
    ↓
send_batch_usage_bulk()
    ↓
For each response:
  1. Parse usageMetadata → STS format
  2. Extract modelVersion
    ↓
create_or_get_customer() [once per bulk]
    ↓
track_sts() [once per line]
    ↓
Background thread pool
    ↓
POST /api/v2/usage
```

### Key Features

- ✅ **Fire-and-forget:** Never blocks your code
- ✅ **Background threads:** HTTP calls run asynchronously
- ✅ **Auto-retry:** Handles transient failures
- ✅ **Customer creation:** Creates customers automatically if missing
- ✅ **Type-safe:** Full typing support for better IDE experience

## Advanced Usage

### Custom Provider/Model

```python
client.send_batch_usage(
    agent_id="prodloop_1",
    customer_id="customer_123",
    indicator="batch-prediction",
    response_json=response,
    provider="custom_provider",  # Override
    model="custom-model",        # Override
    plan="premium",              # Override
)
```

### Error Handling

```python
# SDK never raises - errors are logged
try:
    result = client.send_batch_usage_bulk(
        agent_id="prodloop_1",
        customer_id="customer_123",
        indicator="batch",
        responses=responses,
    )
    
    if result['skipped'] > 0:
        print(f"Warning: {result['skipped']} records skipped")
except Exception as e:
    # This should never happen - SDK catches all errors
    print(f"Unexpected error: {e}")
```

### Custom Logging

```python
import logging

# Configure SDK logger
sdk_logger = logging.getLogger("paygent_sdk")
sdk_logger.setLevel(logging.DEBUG)

# Add custom handler
handler = logging.FileHandler("paygent.log")
handler.setFormatter(
    logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
)
sdk_logger.addHandler(handler)
```

## Testing

### Local Testing

```python
from paygent_sdk import Client

# Test with a single mock response
test_response = {
    "response": {
        "usageMetadata": {
            "promptTokenCount": 100,
            "candidatesTokenCount": 50,
            "thoughtsTokenCount": 10,
        },
        "modelVersion": "gemini-3-flash-preview",
    }
}

client = Client(api_key="pk_your_test_key")
client.send_batch_usage(
    agent_id="test_agent",
    customer_id="test_customer",
    indicator="test",
    response_json=test_response,
)
print("Test complete! Check Paygent dashboard.")
```

### Verify Installation

```python
# Check SDK version
import paygent_sdk
print(f"Paygent SDK version: {paygent_sdk.__version__}")

# Check available methods
from paygent_sdk import Client
client = Client(api_key="test")
assert hasattr(client, 'send_batch_usage')
assert hasattr(client, 'send_batch_usage_bulk')
print("✓ SDK installed correctly")
```

## Support

### Documentation
- SDK README: `/paygent-sdk-pyhton/README.md`
- API Docs: https://docs.paygent.com (or your company docs)

### Common Issues
- Check [DEPLOYMENT_GUIDE.md - Troubleshooting](DEPLOYMENT_GUIDE.md#troubleshooting)
- Review logs: SDK uses Python's `logging` module

### Getting Help
1. Check SDK logs (enable DEBUG level)
2. Verify API key permissions in Paygent dashboard
3. Contact Paygent support for API issues
4. Contact your team's tech lead for integration questions
