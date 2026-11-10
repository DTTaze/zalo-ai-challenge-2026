def test_gpu_auto_config(vram_gb, compute_cap):
    is_ampere_or_newer = compute_cap >= 8
    use_bf16 = is_ampere_or_newer
    use_fp16 = not is_ampere_or_newer
    use_tf32 = is_ampere_or_newer and vram_gb >= 20
    
    if vram_gb >= 35: # A100 40GB / 80GB
        batch_size = 4
        grad_accum = 4
        max_seq = 4096
    else: # T4 (15GB) or L4 (22GB)
        batch_size = 1
        grad_accum = 16
        max_seq = 3584
        
    return {
        "vram": vram_gb,
        "is_ampere": is_ampere_or_newer,
        "bf16": use_bf16,
        "fp16": use_fp16,
        "tf32": use_tf32,
        "bs": batch_size,
        "accum": grad_accum,
        "effective_bs": batch_size * grad_accum,
        "max_seq": max_seq
    }

print("T4 15GB:", test_gpu_auto_config(15.0, 7.5))
print("L4 22GB:", test_gpu_auto_config(22.0, 8.9))
print("A100 40GB:", test_gpu_auto_config(40.0, 8.0))
print("A100 80GB:", test_gpu_auto_config(80.0, 8.0))
