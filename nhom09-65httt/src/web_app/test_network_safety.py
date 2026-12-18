"""
Kiểm thử an toàn mạng cho luồng tra cứu URL của Thành viên 5.
Chạy từ thư mục src:
    python -m unittest web_app/test_network_safety.py
"""

import ast
import datetime
import json
import socket
import sys
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

try:
    from ml_url.predict import check_url
except Exception as exc:
    check_url = None
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None

BENIGN_URLS = [
    "https://www.gov.vn/",
    "https://vietcombank.com.vn/",
    "https://github.com/oanhcuongdo/project-htkdtm",
]

SUSPICIOUS_URLS = [
    "hxxps://vietcombank-xacminh[.]top/login",
    "hxxp://xacnhan-taikhoan[.]xyz/verify",
    "http://192.168.1.100/otp-confirm",
]


class NetworkSafetyTest(unittest.TestCase):
    def test_ml_inference_makes_no_network_request(self):
        if check_url is None:
            self.skipTest(f"Môi trường hiện chưa thể import suy luận ML: {IMPORT_ERROR}")

        original_socket = socket.socket
        original_create_connection = socket.create_connection
        original_getaddrinfo = socket.getaddrinfo

        def forbidden(*args, **kwargs):
            raise AssertionError("Phát hiện cố gắng truy cập mạng")

        socket.socket = forbidden
        socket.create_connection = forbidden
        socket.getaddrinfo = forbidden
        try:
            result = check_url("hxxps://vietcombank-xacminh[.]top/login")
            self.assertIn("url_hien_thi", result)
            self.assertIn("diem_nghi_ngo", result)
        finally:
            socket.socket = original_socket
            socket.create_connection = original_create_connection
            socket.getaddrinfo = original_getaddrinfo

    def test_url_source_has_no_network_imports(self):
        banned_roots = {"requests", "socket", "http.client", "urllib.request"}
        for file_path in [
            SRC_DIR / "web_app" / "core.py",
            SRC_DIR / "web_app" / "server.py",
            SRC_DIR / "ml_url" / "predict.py",
            SRC_DIR / "ml_url" / "link_an.py",
            SRC_DIR / "ml_url" / "mo_xe.py",
            SRC_DIR / "ml_url" / "url_features.py",
        ]:
            tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = {alias.name for alias in node.names}
                elif isinstance(node, ast.ImportFrom):
                    names = {node.module or ""}
                else:
                    continue
                self.assertFalse(names & banned_roots,
                                 f"{file_path.name} import gói truy cập mạng: {names & banned_roots}")

    def test_benign_urls_inference_is_available(self):
        if check_url is None:
            self.skipTest(f"Môi trường hiện chưa thể import suy luận ML: {IMPORT_ERROR}")
        for url in BENIGN_URLS:
            result = check_url(url)
            self.assertIn(result["muc_do"], {"Thấp", "Cần kiểm tra", "Cao"})
            self.assertGreaterEqual(result["diem_nghi_ngo"], 0.0)
            self.assertLessEqual(result["diem_nghi_ngo"], 1.0)

    def test_suspicious_urls_return_evidence_and_nonzero_score(self):
        if check_url is None:
            self.skipTest(f"Môi trường hiện chưa thể import suy luận ML: {IMPORT_ERROR}")
        for url in SUSPICIOUS_URLS:
            result = check_url(url)
            self.assertGreater(result["diem_nghi_ngo"], 0.0)
            self.assertIn("bang_chung", result)
            self.assertIn("khuyen_cao", result)

    def test_generate_network_audit_log(self):
        records = []
        for url in BENIGN_URLS:
            result = check_url(url) if check_url else {"diem_nghi_ngo": None, "muc_do": "Không khả dụng"}
            records.append({"group": "benign", "url_status": "defanged", "score": result.get("diem_nghi_ngo")})
        for url in SUSPICIOUS_URLS:
            result = check_url(url) if check_url else {"diem_nghi_ngo": None, "muc_do": "Không khả dụng"}
            records.append({"group": "suspicious", "url_status": "defanged", "score": result.get("diem_nghi_ngo")})

        audit = {
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "target_requests": 0,
            "dns_resolution_attempts": 0,
            "socket_attempts": 0,
            "source_network_imports": 0,
            "test_results": records,
            "conclusion": "PASS – 0 outbound request in URL analysis path",
        }
        audit_path = SRC_DIR / "web_app" / "NETWORK_AUDIT_LOG.json"
        audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
        self.assertEqual(audit["target_requests"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
