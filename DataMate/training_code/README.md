# Training and verification

No fine-tuning or synthetic data generation was performed. Inference uses the
unchanged Qwen/Qwen2.5-14B-Instruct-AWQ checkpoint at revision
`539535859b135b0244c91f3e59816150c8056698`.

`data/train/` contains the competition-provided training split (3,000 questions,
3,000 reference answers, business files, rulebook and calendar). It is included
for verification; inference reads only the mounted `/data` split. No public or
private test answers were used for training.

`data_manifest.json` is generated during the Docker build by
`create_manifest.py`. It lists SHA-256 and byte size of each packaged training
file and model file, as well as the training question and answer counts.

There is no `train.sh`, adapter or training checkpoint because no training took
place. The packaged model is the complete inference checkpoint.
