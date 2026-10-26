# LifeMate Challenge Rules

---

## Competition Rounds

The competition runs on a leaderboard with two main rounds:

- **Round 1 — Public Test:**
  - Teams develop their solutions, run inference on `public_test`, and submit the results.
  - Scores appear on the public leaderboard and serve for reference and tracking during development.

- **Final Solution Submission:**
  - The final solution is submitted as a Docker image following the organisers' separate guidelines.
  - For scoring, the organisers mount the `private_test` folder (structured identically to `public_test`) into the container at `/data`, run the inference script, and collect the output at `result/submission.jsonl`.
  - The container must run completely offline without any network access.

- **Round 2 — Private Test:**
  - After teams submit and freeze their solutions, the organisers release `private_test` and its corresponding environment.
  - Teams run their frozen solution with the provided `zaic_tools` and submit the results.
  - The organisers re-run the submitted Docker container to verify reproducibility. Final ranking is determined based on the `private_test` score.

---

## Technical Requirements

Every solution must strictly adhere to all of the following requirements:

### 1. Model Size & Context Length
- **Total system parameters:** The entire pipeline (ASR, LLM, and any auxiliary modules) must have **fewer than 6B parameters in total**.
- **LLM constraints:** The LLM component must have **fewer than 5B parameters** and a maximum context length of at most **16K (16,384) tokens**.

### 2. Data Access & Environment Restrictions
- **No direct access:** The agent must **not** read, copy, or parse any file under `<split>_environment/` (including `state.json`).
- All app reads and writes must strictly execute through the organisers' `zaic_tools`.
- Exactly **one `ToolEnv` instance** must be created per sample, and every call made on it must be included in the submission file.

### 3. Allowed Data & Resources
- Teams may use publicly available data and open-source models released **before 26 October 2026**, provided their licenses permit it.
- **Synthetic data:** May be generated using external models/services (LLMs, TTS, etc.) during offline development, but external APIs/models must not be called during inference.
- **Strictly prohibited:** Labeling `public_test` or `private_test` (either manually or using external tools/services/models) to train or tune the solution.

### 4. Runtime & Hardware Limits
- **Time limit:** Each sample must be processed within **30 seconds**. Samples that time out or fail to execute score **0**.
- **Offline execution:** The solution must run fully offline without any external network access or API calls at inference time.
- **Scoring hardware specifications:**
  - **GPU:** 1 × NVIDIA A30 (24 GB VRAM)
  - **CPU:** 16-core Intel Xeon Gold 6442Y
  - **RAM:** 64 GB

### 5. Reproducibility
- Teams must fix all random seeds across frameworks (Python `random`, NumPy, PyTorch, etc.).
- Use deterministic decoding for both ASR and LLM (e.g., greedy decoding or `temperature = 0`).
- If a re-run differs from the submitted results, the organisers will run the Docker image 5 times and use the average score as the official score.

### 6. Tie-Breaking Policy
If two or more teams achieve the same final score:
1. The organisers re-score their `tool_calls` using the F1 formula while ignoring the `state_hash` match.
2. If teams remain tied, the team with the lower average processing time per sample ranks higher.
