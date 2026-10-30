# TASK P1.8.6 — Implement Kaggle GPU Model Comparison From Scratch

## CONTEXT

Dự án LifeMate đã hoàn thành P1.8.7 và Final Audit.

Chưa từng triển khai notebook Google Colab Pro hoặc notebook so sánh mô hình.

Hãy tạo mới Kaggle Notebook từ đầu, không tìm hoặc yêu cầu chuyển đổi notebook Colab đã tồn tại.

Source code nằm trên Git; dataset và model weights được lưu riêng, không commit.

## OBJECTIVE

Tạo `notebooks/LifeMate_P1_Kaggle_Comparison.ipynb` để chạy Qwen2.5-1.5B-Instruct và Qwen3-4B-Instruct-2507 trên GPU Kaggle.

Tích hợp các thành phần P1 hiện có, không viết lại AgentController, ToolGateway hoặc Safety Gate.

Đọc source thực tế và tái sử dụng evaluation runner hiện có.

Không cần GPU 4B trên máy local.

Thực hiện các yêu cầu còn lại của TASK P1.8.6 — Kaggle GPU Model Comparison.

STOP sau khi tạo notebook, kiểm tra cấu trúc và hướng dẫn chạy. Nếu chưa thực thi trên Kaggle, báo NOTEBOOK_READY, không báo BENCHMARK_COMPLETED.