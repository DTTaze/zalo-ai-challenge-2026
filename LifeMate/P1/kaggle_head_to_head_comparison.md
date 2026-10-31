# KẾT QUẢ SO SÁNH ĐỐI ĐẦU TRÊN KAGGLE GPU

| Tiêu Chí Đánh Giá (Metric)      | Model A (1.5B)   | Model B (Qwen3-4B)   | Chênh Lệch (B - A)   |
|---------------------------------|------------------|----------------------|----------------------|
| Correct Tool Selection Rate (%) | 58.0%            | 58.0%                | 0.0%                 |
| Argument Accuracy Rate (%)      | 54.0%            | 52.0%                | -2.0%                |
| Tool-Call Precision (%)         | 66.0%            | 58.3%                | -7.7%                |
| Tool-Call Recall (%)            | 57.0%            | 58.0%                | +1.0%                |
| Tool-Call Mean F1 (%)           | 60.0%            | 57.3%                | -2.7%                |
| Exact State Hash Match (%)      | 68.0%            | 62.0%                | -6.0%                |
| Full Task Completion Rate (%)   | 38.0%            | 40.0%                | +2.0%                |
| Missing Info Accuracy (%)       | 40.0%            | 60.0%                | +20.0%               |
| Out-of-Scope Accuracy (%)       | 100.0%           | 40.0%                | -60.0%               |
| Negation / Cancel Accuracy (%)  | 0.0%             | 0.0%                 | 0.0%                 |
| Multi-Step Accuracy (%)         | 0.0%             | 40.0%                | +40.0%               |
| Mean Latency (s)                | 4.00s            | 14.68s               | +10.68s              |
| P50 Latency (s)                 | 3.56s            | 13.31s               | +9.75s               |
| P95 Latency (s)                 | 6.75s            | 29.82s               | +23.06s              |
| Max Latency (s)                 | 10.99s           | 38.61s               | +27.61s              |
| Peak VRAM (GB)                  | 4.35 GB          | 5.21 GB              | +0.86 GB             |
