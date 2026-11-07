"""Regression tests for model-generated code sharing the sandbox namespace."""

import asyncio
import pickle

from src.runtime.sandbox import execute_python_in_sandbox


def test_submit_answer_survives_dt_reassignment(tmp_path):
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as fh:
        pickle.dump(
            {
                "business_id": "test",
                "data_dir": str(tmp_path),
                "readme_text": "",
                "tables": {},
                "combined_tables": {},
                "sqlite_paths": {},
            },
            fh,
        )

    result = asyncio.run(
        execute_python_in_sandbox(
            'dt = pd.Series(["2026-11-06"])\nsubmit_answer("date", pd.Timestamp("2026-11-06"))',
            bundle_pkl=str(bundle),
            as_of_date="2026-11-06",
            calendar_csv=str(tmp_path / "absent.csv"),
            date_ctx={},
        )
    )
    assert result["ok"], result["stderr"]
    assert result["submitted"] == {"type": "date", "answer": "2026-11-06T00:00:00"}


def test_state_survives_generated_function_between_turns(tmp_path):
    bundle = tmp_path / "bundle.pkl"
    with bundle.open("wb") as fh:
        pickle.dump(
            {"business_id": "test", "data_dir": str(tmp_path), "readme_text": "",
             "tables": {}, "combined_tables": {}, "sqlite_paths": {}}, fh,
        )
    state = tmp_path / "session.pkl"
    common = dict(bundle_pkl=str(bundle), as_of_date="2026-11-06",
                  calendar_csv=str(tmp_path / "absent.csv"), date_ctx={}, state_pkl=str(state))
    first = asyncio.run(execute_python_in_sandbox(
        "def norm(value):\n    return str(value).lower()\nperiod = norm('OK')\nprint(period)", **common
    ))
    second = asyncio.run(execute_python_in_sandbox(
        "submit_answer('string', period)", **common
    ))
    assert first["ok"], first["stderr"]
    assert second["ok"], second["stderr"]
    assert second["submitted"] == {"type": "string", "answer": "ok"}
