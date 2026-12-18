"""Đóng gói source bàn giao Thành viên 5 thành một archive zip."""
from pathlib import Path
import shutil

SRC = Path(__file__).resolve().parents[1]
WEB = SRC / "web_app"
DOCS = SRC.parent / "docs"
OUT_DIR = SRC.parent / "deliverables"
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT = OUT_DIR / "TV5_WebApp_DangThiThuHuong.zip"

staging = OUT_DIR / "TV5_staging"
if staging.exists():
    shutil.rmtree(staging)
staging.mkdir()

shutil.copytree(WEB, staging / "src" / "web_app")
(staging / "src" / "ml_url").mkdir()
for name in ("predict.py", "url_features.py", "requirements.txt", "README.md"):
    src = SRC / "ml_url" / name
    if src.exists():
        shutil.copy2(src, staging / "src" / "ml_url" / name)

models_dir = staging / "src" / "models"
models_dir.mkdir()
model = SRC / "models" / "url_phishing_model.pkl"
if model.exists():
    shutil.copy2(model, models_dir / model.name)

report = DOCS / "BaoCao_TongKet_TV5_DangThiThuHuong.md"
if report.exists():
    shutil.copy2(report, staging / "BaoCao_TongKet_TV5_DangThiThuHuong.md")

if OUT.exists():
    OUT.unlink()
shutil.make_archive(str(OUT.with_suffix("")), "zip", staging)
print(OUT)
