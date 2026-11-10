import json

# Update nb3
nb3_path = "LifeMate/notebooks/03_agent_train_v2_react_colab.ipynb"
with open(nb3_path, "r", encoding="utf-8") as f:
    nb3 = json.load(f)

cell_9_code = """training_args = TrainingArguments(
    output_dir="/content/training_checkpoints",
    per_device_train_batch_size=cfg.BATCH_SIZE,
    gradient_accumulation_steps=cfg.GRADIENT_ACCUMULATION_STEPS,
    learning_rate=cfg.LEARNING_RATE,
    num_train_epochs=cfg.NUM_EPOCHS,
    lr_scheduler_type="cosine",
    warmup_steps=20,
    weight_decay=cfg.WEIGHT_DECAY,
    logging_steps=10,
    save_strategy="no",
    bf16=True,
    tf32=True,
    report_to="none",
    dataloader_num_workers=2
)

trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
    data_collator=data_collator
)

print("Bắt đầu huấn luyện...")
train_result = trainer.train()
print("✓ Huấn luyện hoàn tất!")
print(f"Final Train Loss: {train_result.training_loss:.4f}")
"""
nb3["cells"][18]["source"] = [l + "\n" for l in cell_9_code.split("\n")[:-1]] + [cell_9_code.split("\n")[-1]]

with open(nb3_path, "w", encoding="utf-8") as f:
    json.dump(nb3, f, ensure_ascii=False, indent=2)

print("Updated nb3 Cell 9 successfully!")

# Update nb1
nb1_path = "LifeMate/notebooks/01_asr_train_v2_turbo_colab.ipynb"
with open(nb1_path, "r", encoding="utf-8") as f:
    nb1 = json.load(f)

cell_8_code = """training_args = Seq2SeqTrainingArguments(
    output_dir="/content/whisper_checkpoints",
    per_device_train_batch_size=cfg.BATCH_SIZE,
    gradient_accumulation_steps=cfg.GRADIENT_ACCUMULATION_STEPS,
    learning_rate=cfg.LEARNING_RATE,
    num_train_epochs=cfg.NUM_EPOCHS,
    warmup_steps=20,
    logging_steps=10,
    save_strategy="no",
    fp16=True,
    report_to="none",
    predict_with_generate=False,
    dataloader_num_workers=2
)

trainer = Seq2SeqTrainer(
    args=training_args,
    model=model,
    train_dataset=train_dataset,
    data_collator=data_collator,
    tokenizer=processor.feature_extractor
)

print("Bắt đầu huấn luyện Whisper LoRA...")
train_res = trainer.train()
print("✓ Huấn luyện hoàn tất!")
print(f"Final Train Loss: {train_res.training_loss:.4f}")
"""
nb1["cells"][16]["source"] = [l + "\n" for l in cell_8_code.split("\n")[:-1]] + [cell_8_code.split("\n")[-1]]

with open(nb1_path, "w", encoding="utf-8") as f:
    json.dump(nb1, f, ensure_ascii=False, indent=2)

print("Updated nb1 Cell 8 successfully!")
