# DataMate Docker submission

`/code/predict.sh` reads the mounted `/data` split and writes
`/result/submission.jsonl` plus one JSON trace per question under
`/result/logs/`. It starts the packaged Qwen model with vLLM on both GPUs,
then runs the tool-based tabular QA agent. The agent ingests CSV, Excel and
SQLite, normalizes schemas in code, applies the split rulebook/calendar, calls
packaged query tools or executes generated Python, and formats answers in the
competition JSONL schema. Inference needs no network.

Model: [Qwen/Qwen2.5-14B-Instruct-AWQ](https://huggingface.co/Qwen/Qwen2.5-14B-Instruct-AWQ),
revision `539535859b135b0244c91f3e59816150c8056698`, first published
17 September 2024, Apache-2.0 license, 14.7 billion parameters (4-bit AWQ).
The complete checkpoint and tokenizer are under `/code/models/`.
There are no other inference models or adapters.

Data: the provided train split has 3,000 questions and 3,000 answers. The
business data, rulebook and calendar are in `/code/training_code/data/train/`.
No fine-tuning or generated training data were used. See
`/code/training_code/README.md` and `data_manifest.json` for verification.

Reference run on the organizer's two-GPU machine:

```bash
docker run --rm --gpus '"device=0,1"' --network none --shm-size=16g \
  --entrypoint bash -v /path/to/split:/data:ro -v /path/to/output:/result \
  zaic2026_datamate_makeptitgreatagain:final /code/predict.sh
```

Fixed defaults: model revision above; seed 42; temperature 0; four agent
workers; vLLM tensor parallelism 2; maximum model context 16,384 tokens;
maximum six tool steps and eight model calls per question. `predict.sh` waits
for the local model server before starting questions. Model server output is
written to `/result/logs/model_server.log`.
