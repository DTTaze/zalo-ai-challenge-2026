# LifeMate Dataset Documentation

The dataset is divided into three splits with the same layout:
- **`train`**: About 1,600 samples with ground truth labels.
- **`public_test`**: About 600 samples, used for the public leaderboard.
- **`private_test`**: About 600 samples, released after the final Docker solution is frozen.

---

## Folder Structure

```text
<split>/                                # train | public_test | private_test
├── audio/<id>/<id>.wav                # Spoken request of each sample
├── <split>.jsonl                       # One sample per line
├── <split>_tools_catalog.json          # Schema of every app tool
├── <split>_environment/<id>/state.json # Initial app data of each sample
├── sample_submission.jsonl             # public_test only
└── zaic_tools/                         # Execution environment library for this split
```

---

## Files Description

### 1. Audio
- Contains the user’s latest request and every earlier user turn in history.
- Language: Vietnamese with some common English words (e.g., "book", "AC").
- Format: WAV, 16 kHz, mono, 16-bit.
- Origin: ~100% recorded by real speakers across different ages, genders, and regions (North, Central, South).

### 2. `<split>.jsonl`
- Contains input data for each sample:
  - `id`: Sample identifier.
  - `audio`: Relative path to the audio file.
  - `context`: Current time, timezone, current location, `user_profile`, and `installed_apps`.
  - `history`: Earlier conversation turns.
- **Train split only:** Includes `audio_text` (transcript of every user turn) and `label`:
  - `tool_calls`: Gold tool calls.
  - `tool_results`: Results of those tool calls.
  - `final_state`: The full final state of every app modified by the gold calls.

### 3. `<split>_tools_catalog.json`
- Defines available apps and schema of every tool in the split:
  - `name`: Formatted as `app.tool`.
  - `description`: Detailed tool description.
  - `kind`: `read`, `write`, or `meta` (for `sys.ask_missing_info`).
  - `parameters`: Parameter definitions via JSON Schema.
  - `returns`: Summary of returned fields.
- **Special Schema Annotations:**
  - `x-ref`: Must be a valid ID referencing the app data (e.g., `smart_home.devices`).
  - `x-match`: `"fuzzy"` for free-text fields (evaluated with token-F1).
  - `x-one-of`: At least one of the listed parameter groups is required (e.g., `contact_id` or `phone_number`).
- *Note:* The catalog covers the entire split; the tools a specific sample can call are constrained by its `context.installed_apps`.

### 4. `state.json`
- Initial application data of a sample (devices, accounts, contacts, reminders, etc.) with history actions already applied, plus a `_meta` block (`question_id`, `current_time`, `tools`).
- Loaded by the environment. **Agents must not read this file directly.**

---

## Examples

### Sample record in `<split>.jsonl`

```json
{
  "id": "train_xxxx",
  "audio": "audio/train_xxxx/train_xxxx.wav",
  "context": {
    "current_time": "2026-11-16T17:00:00+07:00",
    "timezone": "Asia/Ho_Chi_Minh",
    "user_profile": {
      "home_address": "123 Trần Hưng Đạo, Quận 5, TP.HCM"
    },
    "installed_apps": {
      "smart_home": { "tools": [...] },
      "ride": { "tools": [...] }
    }
  },
  "history": [],
  "label": {
    "tool_calls": [...],
    "tool_results": [...],
    "final_state": {...}
  }
}
```

### Sample tool in `<split>_tools_catalog.json`

```json
{
  "schema_version": "2.7.0",
  "note": "kind của mỗi tool: read = ...; write = ...; meta = ...",
  "apps": [
    {
      "id": "smart_home",
      "name_vi": "Nhà thông minh",
      "group": "home",
      "description": "...",
      "tools": [
        {
          "name": "smart_home.light_set",
          "kind": "write",
          "description": "Bật/tắt/chỉnh sáng đèn",
          "parameters": {
            "type": "object",
            "properties": {
              "device_id": {
                "type": "string",
                "description": "ID thiết bị, lấy từ smart_home.get_status",
                "x-ref": "smart_home.devices"
              },
              "power": {
                "type": "string",
                "enum": ["on", "off"]
              },
              "brightness": {
                "type": "integer"
              },
              "color": {
                "type": "string"
              }
            },
            "required": ["device_id"]
          },
          "returns": "",
          "app": "smart_home"
        }
      ]
    }
  ]
}
```

### Sample `state.json`

```json
{
  "_meta": {
    "question_id": "train_0248",
    "current_time": "2026-11-19T18:30:00+07:00",
    "tools": [...]
  },
  "smart_home": {
    "devices": [
      {
        "id": "light_living",
        "name": "đèn phòng khách",
        "type": "light",
        "room": "phòng khách",
        "floor": 1,
        "state": {
          "power": "off",
          "brightness": 40
        }
      }
    ]
  },
  "contacts": {
    "contacts": [
      {
        "id": "c_01",
        "name": "Hương",
        "relation": "bạn",
        "phone": "09701957839"
      }
    ]
  }
}
```

---

## Execution Environment

The organizers provide the `zaic_tools` Python library, which simulates the apps locally.

- Each sample runs in its own `ToolEnv`, which must be created only once.
- The environment checks each call against the tool schema, executes it, updates app data, and returns the result for subsequent agent steps.
- If a call fails, it returns `{"ok": false, "error": "..."}`.
- Allowed tools: Only tools listed under `context.installed_apps` (plus `sys.ask_missing_info`).
- Every call (successful or failed) is logged. This call log together with the final state hash forms the submission.
- Each split comes with its own version of `zaic_tools`.

### Using `zaic_tools`

```python
import sys

# Add zaic_tools of the split to path
sys.path.insert(0, "public_test")

from zaic_tools import ToolEnv

# Create one environment per sample; root is the folder that holds the split folders
env = ToolEnv("public_test", "public_0001", root=".")

# Check arguments against the tool schema (nothing is executed)
env.validate("smart_home.light_set", {"power": "off"})
# -> {"ok": false, "error": "thiếu tham số bắt buộc: device_id"}

# Execute a call
# -> {"ok": true, ...} or {"ok": false, "error": "..."}
env.call("smart_home.get_status", {})

# Retrieve call log and final state hash for submission
tool_calls = env.get_tool_calls()
state_hash = env.get_state_hash()
```

> [!WARNING]
> **Strict Rule:** The agent/solution must not read, copy, or parse any file under `<split>_environment/` (including `state.json`); all app data is accessed exclusively through the organizers' `zaic_tools`, with exactly one `ToolEnv` per sample, and every call made on it must appear in the submission.

---

## Inference and Submission Template

Run this template from the folder containing the `<split>` directory:

```python
import json
import sys
from pathlib import Path

ROOT = Path(".")  # folder that holds public_test/
SPLIT = "public_test"
sys.path.insert(0, str(ROOT / SPLIT))  # zaic_tools of the split

from zaic_tools import ToolEnv

def infer(item):
    env = ToolEnv(SPLIT, item["id"], root=ROOT)  # exactly one environment per sample
    # Your pipeline: ASR (ROOT / SPLIT / item["audio"]) -> LLM -> env.call(tool, arguments) -> LLM -> ...
    # e.g.:
    # env.call("smart_home.get_status", {})
    # env.call("smart_home.light_set", {"device_id": "light_kitchen", "power": "off"})
    return env.get_tool_calls(), env.get_state_hash()

with open(ROOT / SPLIT / f"{SPLIT}.jsonl", encoding="utf-8") as fin, \
     open("submission.jsonl", "w", encoding="utf-8") as fout:
    for line in fin:
        item = json.loads(line)
        tool_calls, state_hash = infer(item)
        fout.write(json.dumps({
            "id": item["id"],
            "tool_calls": tool_calls,
            "state_hash": state_hash
        }, ensure_ascii=False) + "\n")
```

---

## Submission File Format

The submission file must be UTF-8 JSON Lines with exactly one line per sample in the split. Refer to `public_test/sample_submission.jsonl` for exact structure.

### Sample lines (`submission.jsonl`)

```json
{"id": "public_0039", "tool_calls": [{"name": "alarm.list", "arguments": {}}, {"name": "alarm.create", "arguments": {"time": "2026-11-11T05:30:00+07:00"}}], "state_hash": "461fcd40…"}
{"id": "public_0001", "tool_calls": [{"name": "sys.ask_missing_info", "arguments": {"tool_name": "music.add_to_playlist", "params": ["playlist_id", "track_id"]}}], "state_hash": "c83200c2…"}
{"id": "public_0002", "tool_calls": [], "state_hash": "0c9a2ec0…"}
```

---

## Dataset Download

- **Train + Public test dataset:** [Download ZIP](https://dl-challenge.zalo.ai/2026/lifemate_argfzdgert/train+public_test.zip)
- Additional instructions and notes can be found in `README.md` inside the downloaded data package.
