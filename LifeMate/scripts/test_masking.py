import torch

# Let's verify token masking logic for Qwen chat template
def build_qwen_chat_sample(messages, tokenizer, max_len=2048):
    input_ids = []
    labels = []
    
    for turn in messages:
        role = turn["role"]
        content = turn["content"]
        
        # Tokenize prefix
        prefix = f"<|im_start|>{role}\n"
        prefix_ids = tokenizer.encode(prefix, add_special_tokens=False)
        content_ids = tokenizer.encode(content, add_special_tokens=False)
        suffix = "<|im_end|>\n"
        suffix_ids = tokenizer.encode(suffix, add_special_tokens=False)
        
        segment_ids = prefix_ids + content_ids + suffix_ids
        input_ids.extend(segment_ids)
        
        if role == "assistant":
            # Only train on assistant's content and <|im_end|>
            labels.extend([-100] * len(prefix_ids))
            labels.extend(content_ids + suffix_ids)
        else:
            labels.extend([-100] * len(segment_ids))
            
    if len(input_ids) > max_len:
        input_ids = input_ids[:max_len]
        labels = labels[:max_len]
        
    return {
        "input_ids": torch.tensor(input_ids, dtype=torch.long),
        "labels": torch.tensor(labels, dtype=torch.long),
        "attention_mask": torch.ones(len(input_ids), dtype=torch.long)
    }

print("Masking function defined successfully.")
