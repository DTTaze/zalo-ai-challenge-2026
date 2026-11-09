"""Isolated UTF-8 Python subprocess sandbox with Jupyter-like auto-display & per-question state persistence."""

from __future__ import annotations

import ast
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parents[2]
_SUBPROCESS_SEM = asyncio.Semaphore(6)

_RUNNER_TEMPLATE = '''\
import sys, os, json, math, re, sqlite3, unicodedata, datetime as dt
from decimal import Decimal, ROUND_HALF_UP
from collections import Counter, defaultdict
from pathlib import Path
import pickle
import inspect
import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
pd.set_option("display.max_columns", 50)
pd.set_option("display.max_rows", 80)
pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 100)

sys.path.insert(0, {project_dir_repr})
import src.data.dm_helpers as dm
sys.modules["dm"] = dm
from src.data.dm_helpers import (
    round_vnd,
    round_pct,
    parse_money_scalar,
    to_money,
    parse_qty_scalar,
    to_qty,
    parse_datetime_scalar,
    to_datetime,
    to_date_str,
)

with open({bundle_pkl_repr}, "rb") as _bf:
    _BUNDLE = pickle.load(_bf)

BUSINESS_ID = _BUNDLE["business_id"]
DATA_DIR = Path(_BUNDLE["data_dir"])
README_TEXT = _BUNDLE["readme_text"]
TABLES = _BUNDLE["tables"]
COMBINED_TABLES = _BUNDLE["combined_tables"]
SQLITE_PATHS = _BUNDLE["sqlite_paths"]
AS_OF_DATE = {as_of_date_repr}
CALENDAR_CSV = Path({calendar_csv_repr})
CALENDAR_DF = pd.read_csv(CALENDAR_CSV) if CALENDAR_CSV.exists() else pd.DataFrame()
DATE_CONTEXT = json.loads({date_ctx_json_repr})

for _tbl_dict in (TABLES, COMBINED_TABLES):
    if isinstance(_tbl_dict, dict):
        for _df in _tbl_dict.values():
            if isinstance(_df, pd.DataFrame):
                for _c in _df.columns:
                    _c_lower = str(_c).lower()
                    if any(_k in _c_lower for _k in ("ngày", "time", "date", "thời gian", "ngay")):
                        if _df[_c].dtype == object:
                            try:
                                _df[_c] = pd.to_datetime(_df[_c], format="mixed")
                            except Exception:
                                pass

_FINAL_RESULT_PATH = Path({result_json_repr})
_SESSION_STATE_PATH = Path({state_pkl_repr}) if {state_pkl_repr} else None

def _json_clean(obj):
    # Agent code may reuse `dt` for a Series; keep date serialization independent
    # of that mutable global alias.
    import datetime as _datetime_module
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, (pd.Timestamp, _datetime_module.datetime, _datetime_module.date)):
        return obj.isoformat()
    if isinstance(obj, np.ndarray):
        return [_json_clean(x) for x in obj.tolist()]
    if isinstance(obj, (list, tuple)):
        return [_json_clean(x) for x in obj]
    if isinstance(obj, dict):
        return {{str(k): _json_clean(v) for k, v in obj.items()}}
    return obj

def submit_answer(ans_type: str, answer=None, reason: str | None = None):
    payload = {{"type": ans_type, "answer": _json_clean(answer)}}
    if reason is not None:
        payload["reason"] = str(reason)
    _FINAL_RESULT_PATH.write_text(json.dumps(payload, ensure_ascii=False, default=str), encoding="utf-8")
    print("__SUBMITTED_ANSWER__:", json.dumps(payload, ensure_ascii=False, default=str))

_BASE_GLOBALS = set(globals().keys()) | {{"_BASE_GLOBALS"}}

if _SESSION_STATE_PATH is not None and _SESSION_STATE_PATH.exists():
    try:
        with open(_SESSION_STATE_PATH, "rb") as _sf:
            globals().update(pickle.load(_sf))
    except Exception:
        pass

# --- Agent Code Below ---
'''

_SAVE_FOOTER = '''
if _SESSION_STATE_PATH is not None:
    _to_save = {}
    for _k, _v in list(globals().items()):
        if _k in _BASE_GLOBALS or _k.startswith("_"):
            continue
        # Functions/classes defined in one generated script look pickleable, but
        # cannot be imported from __main__ by the next sandbox subprocess.
        if inspect.isroutine(_v) or inspect.isclass(_v) or inspect.ismodule(_v):
            continue
        try:
            pickle.dumps(_v, protocol=pickle.HIGHEST_PROTOCOL)
            _to_save[_k] = _v
        except Exception:
            pass
    try:
        with open(_SESSION_STATE_PATH, "wb") as _sf:
            pickle.dump(_to_save, _sf, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:
        pass
'''


def _inject_auto_print_last_expr(code: str) -> str:
    """If the last statement of `code` is a bare expression (notebook style), auto-print its value."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return code
    if not tree.body or not isinstance(tree.body[-1], ast.Expr):
        return code
    last_val = tree.body[-1].value
    if isinstance(last_val, ast.Call) and isinstance(last_val.func, ast.Name) and last_val.func.id in ("print", "submit_answer"):
        return code
    try:
        expr_src = ast.get_source_segment(code, tree.body[-1])
        if not expr_src:
            return code
        prefix_end = tree.body[-1].lineno - 1
        lines = code.splitlines()
        head = "\n".join(lines[:prefix_end])
        tail = f"_dm_last_ = ({expr_src})\nif _dm_last_ is not None:\n    print(_dm_last_)"
        return f"{head}\n{tail}" if head else tail
    except Exception:
        return code


def _truncate_output(text: str, max_chars: int = 2800) -> str:
    if len(text) <= max_chars:
        return text
    head_len = int(max_chars * 0.65)
    tail_len = max_chars - head_len
    omitted = len(text) - max_chars
    return f"{text[:head_len]}\n... [truncated {omitted} chars] ...\n{text[-tail_len:]}"


def _run_subprocess_sync(
    code: str,
    bundle_pkl: str,
    as_of_date: str,
    calendar_csv: str,
    date_ctx: dict[str, Any],
    timeout_sec: int,
    state_pkl: str | None = None,
) -> dict[str, Any]:
    transformed_code = _inject_auto_print_last_expr(code)
    with tempfile.TemporaryDirectory(prefix="dm_sbx_") as tmpdir:
        tmp = Path(tmpdir)
        script_path = tmp / "run_step.py"
        result_path = tmp / "submitted.json"

        preamble = _RUNNER_TEMPLATE.format(
            project_dir_repr=repr(str(PROJECT_DIR.resolve())),
            bundle_pkl_repr=repr(bundle_pkl),
            as_of_date_repr=repr(as_of_date),
            calendar_csv_repr=repr(calendar_csv),
            date_ctx_json_repr=repr(json.dumps(date_ctx, ensure_ascii=False)),
            result_json_repr=repr(str(result_path)),
            state_pkl_repr=repr(state_pkl),
        )
        script_path.write_text(preamble + "\n" + transformed_code + "\n" + _SAVE_FOOTER, encoding="utf-8")

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        env.pop("GROQ_API_KEY", None)

        try:
            proc = subprocess.run(
                [sys.executable, "-u", str(script_path)],
                cwd=tmpdir,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_sec,
            )
            submitted = None
            if result_path.exists():
                try:
                    submitted = json.loads(result_path.read_text(encoding="utf-8"))
                except Exception:
                    submitted = None
            return {
                "ok": proc.returncode == 0,
                "returncode": proc.returncode,
                "stdout": _truncate_output(proc.stdout.strip()),
                "stderr": _truncate_output(proc.stderr.strip(), max_chars=1600),
                "submitted": submitted,
            }
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "returncode": -1,
                "stdout": "",
                "stderr": f"TimeoutExpired: Python script exceeded {timeout_sec}s limit.",
                "submitted": None,
            }


async def execute_python_in_sandbox(
    code: str,
    *,
    bundle_pkl: str,
    as_of_date: str,
    calendar_csv: str,
    date_ctx: dict[str, Any],
    timeout_sec: int = 35,
    state_pkl: str | None = None,
) -> dict[str, Any]:
    """Run agent Python script asynchronously with bounded local CPU concurrency."""
    async with _SUBPROCESS_SEM:
        return await asyncio.to_thread(
            _run_subprocess_sync,
            code,
            bundle_pkl,
            as_of_date,
            calendar_csv,
            date_ctx,
            timeout_sec,
            state_pkl,
        )
