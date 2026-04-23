# Hướng dẫn chuyển sang OpenAI API (Thực)

## 1. Cài đặt dependencies

```bash
pip install -r requirements.txt
```

## 2. Lấy API Key từ OpenAI

1. Truy cập [https://platform.openai.com/api-keys](https://platform.openai.com/api-keys)
2. Tạo API key mới (nếu chưa có)
3. Copy API key

## 3. Cấu hình API Key

### Cách A: Tạo file `.env` (Khuyến nghị)

```bash
# Tạo file .env từ template
copy .env.example .env
```

Sửa file `.env` (thay `sk-your-api-key-here` bằng API key thực):
```env
OPENAI_API_KEY=sk-your-actual-api-key-here
RUNTIME_MODE=openai
```

Sau đó chạy code Python (sẽ tự động load `.env`):
```bash
# Thêm vào đầu script hoặc run trực tiếp
pip install python-dotenv
python -c "from dotenv import load_dotenv; load_dotenv()"
```

### Cách B: Đặt biến môi trường trực tiếp

**Windows (PowerShell):**
```powershell
$env:OPENAI_API_KEY = "sk-your-actual-api-key-here"
$env:RUNTIME_MODE = "openai"
python run_benchmark.py --dataset data/hotpot_mini.json --out-dir outputs/sample_run
```

**Windows (CMD):**
```cmd
set OPENAI_API_KEY=sk-your-actual-api-key-here
set RUNTIME_MODE=openai
python run_benchmark.py --dataset data/hotpot_mini.json --out-dir outputs/sample_run
```

**Linux/Mac:**
```bash
export OPENAI_API_KEY="sk-your-actual-api-key-here"
export RUNTIME_MODE="openai"
python run_benchmark.py --dataset data/hotpot_mini.json --out-dir outputs/sample_run
```

## 4. Chạy với OpenAI API

### Chạy benchmark (với OpenAI LLM)
```bash
python run_benchmark.py --dataset data/hotpot_mini.json --out-dir outputs/sample_run
```

### Chạy chấm điểm
```bash
python autograde.py --report-path outputs/sample_run/report.json
```

### Chạy cả hai lệnh liên tiếp
```bash
python run_benchmark.py --dataset data/hotpot_mini.json --out-dir outputs/sample_run && python autograde.py --report-path outputs/sample_run/report.json
```

## 5. Thay đổi Model (Tùy chọn)

Hiện tại sử dụng `gpt-4o-mini` (rẻ, nhanh). Để thay đổi:

Sửa file `src/reflexion_lab/openai_runtime.py`:
```python
MODEL = "gpt-4"  # hoặc "gpt-4-turbo", "gpt-3.5-turbo"
```

## 6. Quay lại Mock Mode (Nếu cần)

Đặt biến môi trường:
```bash
$env:RUNTIME_MODE = "mock"
# hoặc
export RUNTIME_MODE="mock"
```

Hoặc để lại mặc định (mặc định là `openai`).

## 7. Xử lý lỗi

### Lỗi: "ModuleNotFoundError: pydantic_core._pydantic_core"
- ✅ Virtual environment bị hỏng, reinstall pydantic:
  ```bash
  pip install --upgrade pydantic pydantic-core
  ```
- ✅ Hoặc tạo venv mới:
  ```bash
  python -m venv .venv_new
  .venv_new\Scripts\Activate.ps1
  pip install -r requirements.txt
  ```

### Lỗi: "OPENAI_API_KEY not found"
- ✅ Kiểm tra file `.env` đã tạo chưa
- ✅ Kiểm tra API key đúng không (không có khoảng trắng)
- ✅ Khởi động lại terminal nếu set biến môi trường

### Lỗi: "Invalid API key"
- ✅ Kiểm tra lại API key từ OpenAI dashboard
- ✅ Kiểm tra key không hết hạn

### Lỗi: "Rate limit exceeded"
- ✅ Giảm số lượng dataset hoặc chờ vài phút
- ✅ Sử dụng `gpt-4o-mini` thay vì `gpt-4` (rẻ hơn)

### Lỗi: "Timeout"
- ✅ **Đã sửa**: TIMEOUT tăng từ 30s → 120s (mặc định mới)
- ✅ **Đã thêm**: Retry logic với exponential backoff (max 3 lần)
- ✅ Nếu vẫn timeout: Kiểm tra kết nối internet
- ✅ Hoặc tăng TIMEOUT thêm trong `openai_runtime.py`:
  ```python
  TIMEOUT = 180  # hoặc 240 cho internet chậm
  ```

## 8. Chi phí

Ước tính chi phí (gpt-4o-mini):
- ~5 dataset examples: $0.01 - $0.05
- ~100 examples: $0.20 - $0.50

Kiểm tra [OpenAI Pricing](https://openai.com/pricing) để chi tiết.

## 9. Tệp được sửa đổi

- ✅ `requirements.txt` - Thêm `openai>=1.0`
- ✅ `src/reflexion_lab/openai_runtime.py` - **File mới** với OpenAI API
- ✅ `src/reflexion_lab/agents.py` - Hỗ trợ cả mock và OpenAI
- ✅ `.env.example` - **File mới** - template cấu hình

## 10. Kiểm tra xem nó có hoạt động không

```bash
python -c "from dotenv import load_dotenv; load_dotenv(); from src.reflexion_lab.openai_runtime import client; print('✅ OpenAI API connected!')"
```
