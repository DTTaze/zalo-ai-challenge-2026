FROM vllm/vllm-openai:v0.10.1.1

ENTRYPOINT []
ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    PIP_NO_CACHE_DIR=1 \
    NCCL_P2P_DISABLE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/code/src
WORKDIR /code

COPY requirements.txt /code/requirements.txt
RUN pip install --no-cache-dir -r /code/requirements.txt \
    && pip install --no-cache-dir --no-deps nvidia-nccl-cu12==2.27.7

COPY models/ /code/models/
COPY training_code/ /code/training_code/
COPY README.md predict.sh /code/
COPY src/ /code/src/

RUN if [ -f /code/training_code/create_manifest.py ]; then python3 /code/training_code/create_manifest.py; fi \
    && chmod +x /code/predict.sh

CMD ["bash", "/code/predict.sh"]
