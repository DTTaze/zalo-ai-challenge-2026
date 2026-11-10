# Simulation without torch
def simulate_sample(prompt_len, asst_len, max_len=3584):
    input_ids = []
    labels = []
    
    # Prompt turn
    p_ids = list(range(prompt_len))
    input_ids.extend(p_ids)
    labels.extend([-100] * prompt_len)
    
    # Asst turn
    a_ids = list(range(asst_len))
    input_ids.extend(a_ids)
    labels.extend(a_ids)
    
    if len(input_ids) > max_len:
        input_ids = input_ids[:max_len]
        labels = labels[:max_len]
        
    valid_labels_count = sum(1 for x in labels if x != -100)
    return len(input_ids), valid_labels_count

# Case 1: Prompt=2000, Asst=100, max_len=1536 (THE BUG!)
l1, v1 = simulate_sample(2000, 100, max_len=1536)
print(f"Bug case (max_len=1536): total={l1}, valid_targets={v1}")

# Case 2: Prompt=2000, Asst=100, max_len=3584 (THE FIX!)
l2, v2 = simulate_sample(2000, 100, max_len=3584)
print(f"Fixed case (max_len=3584): total={l2}, valid_targets={v2}")
