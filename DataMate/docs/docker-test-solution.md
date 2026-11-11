# Docker image for BTC Test Solution

The image contains the code, tool pipeline, Qwen2.5-14B-Instruct-AWQ weights,
competition training split and verification manifest. It starts vLLM locally;
no inference endpoint or download is needed on the BTC server.

Build from `DataMate/` after running `python scripts/docker/download_model.py`.
It downloads the pinned model revision
`539535859b135b0244c91f3e59816150c8056698` into
`models/Qwen2.5-14B-Instruct-AWQ/`, resumes the three weight shards and
checks their SHA-256 hashes.

```bash
docker build --platform linux/amd64 \
  -t zaic2026_datamate_makeptitgreatagain:final .

docker run --rm --network none --entrypoint python3 \
  zaic2026_datamate_makeptitgreatagain:final \
  -c 'import src.app.pipeline, src.providers.local_vllm, vllm; print("imports OK")'

docker run --rm --gpus '"device=0,1"' --network none --shm-size=16g \
  --entrypoint bash -v /path/to/public_test:/data:ro -v /path/to/output:/result \
  zaic2026_datamate_makeptitgreatagain:final /code/predict.sh

bash scripts/docker/export_image.sh /path/to/output
```

The third command requires two supported GPUs. This machine cannot run that
inference test; Test Solution on BTC is the first GPU run. The export script
creates `zaic2026_datamate_makeptitgreatagain.tar.gz` and its `.md5`, checks
the archive and measures its uncompressed size against the 100 GB limit.

Upload the `.tar.gz` to Google Drive with access enabled for the organizers.
Enter its Google URL and the MD5 value from the `.md5` file in Portal →
DataMate → Test Solution. The user-provided BTC announcement allows one test
per day per team and says the feature closes at 23:59 GMT+7 on 15 Nov 2026.
Check the full failure log if the portal reports an error.
