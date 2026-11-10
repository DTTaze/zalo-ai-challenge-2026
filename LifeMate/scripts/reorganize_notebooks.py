import json
import shutil
from pathlib import Path

notebooks_dir = Path("LifeMate/notebooks")

# Rename mapping for best notebooks
rename_map = {
    "00_evaluator_v2_latest_cloud.ipynb": "00_evaluator_best_cloud.ipynb",
    "01_asr_train_v2_turbo_colab.ipynb": "01_asr_train_best_turbo.ipynb",
    "02_asr_inference_v2_latest_turbo_colab.ipynb": "02_asr_inference_best_turbo.ipynb",
    "03_agent_train_v2_react_colab.ipynb": "03_agent_train_best_react_sft.ipynb",
    "04_agent_inference_v2_latest_react_colab.ipynb": "04_agent_inference_best_react_sft.ipynb",
}

for old_name, new_name in rename_map.items():
    old_p = notebooks_dir / old_name
    new_p = notebooks_dir / new_name
    if old_p.exists():
        old_p.rename(new_p)
        print(f"Renamed {old_name} -> {new_name}")

# Update markdown headers of best notebooks
nb04_path = notebooks_dir / "04_agent_inference_best_react_sft.ipynb"
with open(nb04_path, "r", encoding="utf-8") as f:
    nb04 = json.load(f)
nb04["cells"][0]["source"] = [
    "# 🏆 04 - LifeMate Agent Inference (BEST CURRENT - Public Score: 17.74000)\n",
    "\n",
    "> **Trạng thái:** Notebook suy luận tốt nhất hiện tại trên Public Leaderboard (**17.74000** điểm, Submission `SUB-004`).\n",
    "> **Môi trường tối ưu:** Google Colab GPU NVIDIA L4 (24GB) / A100 (40GB/80GB).\n",
    "\n",
    "### Kỹ thuật cốt lõi đạt điểm cao:\n",
    "- **Nạp trọng số LoRA SFT** (`checkpoint_best`) đã học trực tiếp từ 1.545 chuỗi hành vi ReAct chuẩn của `train.jsonl`.\n",
    "- **Vòng lặp tương tác đa bước (Interactive ReAct Loop)**: Tự động phân tích quan sát thực tế (Observation) từ `zaic_tools.ToolEnv` để lấy ID thực (`device_id`, `contact_id`, `event_id`, thời tiết) trước khi gọi lệnh ghi (**Read-before-Write**).\n",
    "- **Cắt tỉa lỗi Over-calling & Dừng thông minh**: Khắc phục lỗi lặp vô tận, giảm trung bình tool calls về 1.77 call/mẫu sát với ground truth (Train: 2.29).\n",
    "- **Đồng bộ tự động về Google Drive**: Nạp `asr_002_whisper_large_v3_turbo.jsonl` và tự động lưu `submission_react_v4_react_sft.jsonl`.\n"
]
with open(nb04_path, "w", encoding="utf-8") as f:
    json.dump(nb04, f, ensure_ascii=False, indent=1)
print("Updated 04_agent_inference_best_react_sft.ipynb header.")

nb03_path = notebooks_dir / "03_agent_train_best_react_sft.ipynb"
with open(nb03_path, "r", encoding="utf-8") as f:
    nb03 = json.load(f)
nb03["cells"][0]["source"] = [
    "# 🏆 03 - LifeMate Agent Training (BEST CURRENT - Tạo Model 17.74000 Điểm)\n",
    "\n",
    "> **Trạng thái:** Notebook huấn luyện SFT LoRA tốt nhất hiện tại, tạo ra trọng số cho Submission `SUB-004` (**17.74000** điểm).\n",
    "> **Môi trường tối ưu:** Google Colab GPU NVIDIA L4 (24GB) / A100 (40GB/80GB).\n",
    "\n",
    "### Cấu hình huấn luyện tối ưu cao nhất (Full BFloat16):\n",
    "- **Native BFloat16 LoRA (Không dùng lượng tử hóa 4-bit)**: Bảo toàn 100% độ chính xác số học, tên tham số và mốc thời gian ISO.\n",
    "- **Dung lượng LoRA cao (`r=32`, `alpha=64`)**: Tăng cường khả năng ghi nhớ các đồ thị phụ thuộc phức tạp (flights -> alarm, calendar -> ride, bills -> banking).\n",
    "- **Ngữ cảnh tối đa (`MAX_SEQ_LENGTH = 4096`)**: Giữ trọn vẹn 100% chuỗi ReAct (1.545 mẫu) mà không cắt cụt bất kỳ bước gọi lệnh hay observation nào.\n",
    "- **Bảo toàn Full Schema kèm Schema Shuffling**: Giữ nguyên các trường `x-ref`, `x-one-of`, `enum`, `format`, kết hợp xáo trộn vị trí công cụ để model tổng quát hóa tốt sang các Unseen Apps.\n",
    "- **Tự động lưu Checkpoint**: Xuất `checkpoint_best` trực tiếp về Google Drive tại `/content/drive/MyDrive/zaic-2026/lifemate/checkpoint_best`.\n"
]
with open(nb03_path, "w", encoding="utf-8") as f:
    json.dump(nb03, f, ensure_ascii=False, indent=1)
print("Updated 03_agent_train_best_react_sft.ipynb header.")

nb02_path = notebooks_dir / "02_asr_inference_best_turbo.ipynb"
with open(nb02_path, "r", encoding="utf-8") as f:
    nb02 = json.load(f)
nb02["cells"][0]["source"] = [
    "# 🏆 02 - LifeMate ASR Inference (BEST CURRENT - Whisper Large-v3-Turbo)\n",
    "\n",
    "> **Trạng thái:** Notebook nhận dạng giọng nói tốt nhất hiện tại, cung cấp đầu vào ASR sạch cho pipeline đạt **17.74000** điểm.\n",
    "> **Môi trường tối ưu:** Google Colab GPU NVIDIA L4 / T4.\n",
    "\n",
    "### Tính năng chính:\n",
    "- Chạy mô hình `openai/whisper-large-v3-turbo` (~800M tham số, FP16/BF16).\n",
    "- Xử lý hàng loạt theo batch (`batch_size=16`) cho toàn bộ 634 file âm thanh của `public_test`.\n",
    "- Bộ lọc hậu xử lý: Loại bỏ các ảo giác thường gặp (phụ đề YouTube, ký tự lặp, khoảng trắng thừa).\n",
    "- Xuất kết quả trực tiếp ra Google Drive: `/content/drive/MyDrive/zaic-2026/lifemate/asr_inference/asr_002_whisper_large_v3_turbo.jsonl`.\n"
]
with open(nb02_path, "w", encoding="utf-8") as f:
    json.dump(nb02, f, ensure_ascii=False, indent=1)
print("Updated 02_asr_inference_best_turbo.ipynb header.")

nb01_path = notebooks_dir / "01_asr_train_best_turbo.ipynb"
with open(nb01_path, "r", encoding="utf-8") as f:
    nb01 = json.load(f)
nb01["cells"][0]["source"] = [
    "# 🏆 01 - LifeMate ASR Training (Whisper Large-v3-Turbo LoRA Fine-Tuning)\n",
    "\n",
    "> **Trạng thái:** Notebook tinh chỉnh LoRA ASR trên 1.545 file âm thanh tiếng Việt của tập `train.jsonl`.\n",
    "> **Môi trường tối ưu:** Google Colab GPU NVIDIA L4 (24GB) / T4 (16GB).\n",
    "\n",
    "### Mục tiêu kỹ thuật:\n",
    "- Giảm thêm 20-30% WER (Word Error Rate) trên các từ đặc thù tiếng Việt, tên riêng, giọng miền và tiếng ồn môi trường.\n",
    "- Tự động lưu checkpoint ASR LoRA vào Google Drive để notebook suy luận nạp tự động.\n"
]
with open(nb01_path, "w", encoding="utf-8") as f:
    json.dump(nb01, f, ensure_ascii=False, indent=1)
print("Updated 01_asr_train_best_turbo.ipynb header.")

nb00_path = notebooks_dir / "00_evaluator_best_cloud.ipynb"
with open(nb00_path, "r", encoding="utf-8") as f:
    nb00 = json.load(f)
nb00["cells"][0]["source"] = [
    "# 🏆 00 - LifeMate Cloud Evaluator (Holdout Offline Validator)\n",
    "\n",
    "> **Trạng thái:** Công cụ thẩm định và tính điểm offline chuẩn xác 100% theo quy chế chấm thi chính thức của BTC Zalo AI Challenge 2026.\n",
    "> **Môi trường tối ưu:** Google Colab / Kaggle / Local.\n",
    "\n",
    "### Tính năng chính:\n",
    "- Tính toán chính xác Precision $P$, Recall $R$, F1 score cho Tool Calls (ngưỡng Token-F1 > 0.6).\n",
    "- Thẩm định hash trạng thái cuối (`state_hash`).\n",
    "- Đo lường tỷ lệ `read_then_write`, `sys.ask_missing_info`, `out_of_scope` để dự báo chính xác điểm số Public Leaderboard trước khi nộp.\n"
]
with open(nb00_path, "w", encoding="utf-8") as f:
    json.dump(nb00, f, ensure_ascii=False, indent=1)
print("Updated 00_evaluator_best_cloud.ipynb header.")

# Create experiments directory
exp_dir = notebooks_dir / "experiments"
exp_dir.mkdir(exist_ok=True)

# Copy best notebooks into experiments directory as starting points for new iterations
exp_map = {
    "00_evaluator_best_cloud.ipynb": "00_evaluator_experiment.ipynb",
    "01_asr_train_best_turbo.ipynb": "01_asr_train_v5_experiment.ipynb",
    "02_asr_inference_best_turbo.ipynb": "02_asr_inference_v5_experiment.ipynb",
    "03_agent_train_best_react_sft.ipynb": "03_agent_train_v5_experiment.ipynb",
    "04_agent_inference_best_react_sft.ipynb": "04_agent_inference_v5_experiment.ipynb",
}

for src_name, dst_name in exp_map.items():
    src_p = notebooks_dir / src_name
    dst_p = exp_dir / dst_name
    shutil.copy2(src_p, dst_p)
    print(f"Copied {src_name} -> experiments/{dst_name}")

print("All notebook reorganizations completed successfully!")
