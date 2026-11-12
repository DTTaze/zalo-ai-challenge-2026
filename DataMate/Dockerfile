FROM vllm/vllm-openai:v0.10.1.1

ENTRYPOINT []
ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    PIP_NO_CACHE_DIR=1 \
    NCCL_P2P_DISABLE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /code

COPY requirements.txt /code/requirements.txt
RUN pip install --no-cache-dir -r /code/requirements.txt \
    && pip install --no-cache-dir --no-deps nvidia-nccl-cu12==2.27.7

COPY models/Qwen2.5-14B-Instruct-AWQ/ /code/models/Qwen2.5-14B-Instruct-AWQ/
COPY datasets/train/ /code/training_code/data/train/
COPY training_code/ /code/training_code/
COPY docker/README.md /code/README.md
COPY predict.sh run.py /code/
COPY src/ /code/src/

RUN python3 /code/training_code/create_manifest.py \
    && chmod +x /code/predict.sh

CMD ["bash", "/code/predict.sh"]
