import inspect

try:
    from transformers import TrainingArguments
    sig = inspect.signature(TrainingArguments.__init__)
    print("Has warmup_ratio?", "warmup_ratio" in sig.parameters)
    print("Has warmup_steps?", "warmup_steps" in sig.parameters)
except Exception as e:
    print("Transformers error:", e)
