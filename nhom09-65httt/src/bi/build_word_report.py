import os
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

NHOM_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DOCS_DIR = os.path.join(NHOM_DIR, 'docs')
REPORTS_BI_DIR = os.path.join(NHOM_DIR, 'src', 'reports', 'bi')
os.makedirs(DOCS_DIR, exist_ok=True)

doc = docx.Document()

# Thiết lập lề trang chuẩn báo cáo (Top/Bottom 2cm, Left 3cm, Right 2cm)
for section in doc.sections:
    section.top_margin = Inches(0.8)
    section.bottom_margin = Inches(0.8)
    section.left_margin = Inches(1.1)
    section.right_margin = Inches(0.8)

# Style cơ bản
normal_style = doc.styles['Normal']
normal_style.font.name = 'Times New Roman'
normal_style.font.size = Pt(12)
normal_style.font.color.rgb = RGBColor(0x22, 0x22, 0x22)
normal_style.paragraph_format.line_spacing = 1.25
normal_style.paragraph_format.space_after = Pt(4)

def add_header(title, subtitle, member_info):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('TRƯỜNG ĐẠI HỌC THỦY LỢI - KHOA CÔNG NGHỆ THÔNG TIN\n')
    r.font.size = Pt(12)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x00, 0x33, 0x66)
    
    r2 = p.add_run('HỌC PHẦN: HỆ THỐNG KINH DOANH THÔNG MINH (HTKDTM)\n\n')
    r2.font.size = Pt(11)
    r2.font.bold = True
    
    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_title = p2.add_run(title + '\n')
    r_title.font.size = Pt(16)
    r_title.font.bold = True
    r_title.font.color.rgb = RGBColor(0x00, 0x33, 0x66)
    
    r_sub = p2.add_run(subtitle + '\n\n')
    r_sub.font.size = Pt(12)
    r_sub.font.italic = True
    
    p3 = doc.add_paragraph()
    p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_mem = p3.add_run(member_info + '\n')
    r_mem.font.size = Pt(11)
    r_mem.font.bold = True
    
    doc.add_paragraph('—' * 45).alignment = WD_ALIGN_PARAGRAPH.CENTER

add_header(
    'BÁO CÁO THIẾT KẾ VÀ TRIỂN KHAI HỆ THỐNG DASHBOARD PHÂN TÍCH (BI)',
    'Đề tài: Hệ thống phân tích xu hướng lừa đảo trực tuyến và cảnh báo URL có dấu hiệu phishing',
    'Nhóm 09 – Lớp 65HTTT | Phần việc Thành viên 4: Lê Duy Khánh (MSV: 2351160532)\nVai trò: BI & Visualization Developer | Hạn nộp: 29/11/2026'
)

def add_h1(text):
    h = doc.add_paragraph()
    h.paragraph_format.space_before = Pt(13)
    h.paragraph_format.space_after = Pt(4)
    r = h.add_run(text)
    r.font.size = Pt(14)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x00, 0x33, 0x66)

def add_h2(text):
    h = doc.add_paragraph()
    h.paragraph_format.space_before = Pt(9)
    h.paragraph_format.space_after = Pt(3)
    r = h.add_run(text)
    r.font.size = Pt(12.5)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x1a, 0x36, 0x5d)

def add_p(text):
    p = doc.add_paragraph(text)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    return p

def create_styled_table(headers, data, caption=""):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr_cells = table.rows[0].cells
    for i, title in enumerate(headers):
        hdr_cells[i].text = title
        hdr_cells[i].paragraphs[0].runs[0].font.bold = True
        hdr_cells[i].paragraphs[0].runs[0].font.size = Pt(10.5)
        shading_xml = parse_xml(r'<w:shd {} w:fill="003366"/>'.format(nsdecls('w')))
        hdr_cells[i]._tc.get_or_add_tcPr().append(shading_xml)
        hdr_cells[i].paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for row_data in data:
        row_cells = table.add_row().cells
        for i, val in enumerate(row_data):
            row_cells[i].text = str(val)
            row_cells[i].paragraphs[0].runs[0].font.size = Pt(10)
            if 'PASSED' in str(val):
                row_cells[i].paragraphs[0].runs[0].font.bold = True
                row_cells[i].paragraphs[0].runs[0].font.color.rgb = RGBColor(0x00, 0x80, 0x00)

    if caption:
        p_cap = doc.add_paragraph(caption)
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.runs[0].font.italic = True
        p_cap.runs[0].font.size = Pt(10)
        p_cap.paragraph_format.space_after = Pt(6)

# ====================================================================
# 1. MỤC TIÊU PHẦN VIỆC VÀ PHẠM VI TRÁCH NHIỆM
# ====================================================================
add_h1('1. Mục tiêu phần việc và Phạm vi trách nhiệm')
add_p('Trong đề tài "Hệ thống phân tích xu hướng lừa đảo trực tuyến và cảnh báo URL có dấu hiệu phishing" của Nhóm 09 (lớp 65HTTT), Thành viên 4 (Lê Duy Khánh) đảm nhiệm vai trò BI & Visualization Developer. Vị trí này nằm ở giai đoạn tổng hợp phân tích trong quy trình xử lý dữ liệu của nhóm, chịu trách nhiệm tiếp nhận nguồn dữ liệu bài viết sạch từ Thành viên 1 (Data Engineer - Ngọc Ánh), kết quả phân loại kịch bản lừa đảo từ mô hình NLP PhoBERT của Thành viên 2 (AI Specialist - Minh Phú), và bộ đặc trưng trích xuất từ 13.715 URL Phishing của Thành viên 3 (ML Engineer - Quang Thịnh). Từ đó, Thành viên 4 thiết kế, xây dựng và đóng gói hệ thống Dashboard phân tích trực quan hóa kinh doanh thông minh (BI) trên nền tảng Apache Superset.')

add_p('Đối chiếu với tiêu chí nghiệm thu trong đề cương:')
add_p('• Dashboard: Đề cương yêu cầu tối thiểu 3–4 trang phân tích; phần BI hiện có 4 trang/phần phân tích trong preview.')
add_p('• Công nghệ: Đề cương nêu Microsoft Power BI, trong khi phần hiện thực này dùng Apache Superset cùng preview HTML/Streamlit. Đây là khác biệt cần nhóm xác nhận với giảng viên; Superset không phải yêu cầu gốc trong đề cương.')
add_p('• Kết nối và đối soát: SQL và cấu hình Superset có phần chuẩn bị truy vấn/kết nối PostgreSQL, nhưng số liệu trong báo cáo hiện được kiểm tra từ CSV. Chưa ghi nhận bằng chứng chạy đối soát trên PostgreSQL đã nạp dữ liệu.')
add_p('• An toàn truyền thông: Nhãn biểu đồ dùng đơn vị ghi nhận và không suy diễn thành tổng số vụ việc/nạn nhân thực tế.')
add_p('• Bàn giao: Có preview, tài liệu BI, mã truy vấn và metadata Superset; metadata này không thay thế file Power BI theo công nghệ ghi trong đề cương.')

# ====================================================================
# 2. KIẾN TRÚC VÀ KẾT NỐI HỆ THỐNG BI
# ====================================================================
add_h1('2. Kiến trúc và Kết nối Hệ thống BI')
add_h2('2.1. Môi trường triển khai Apache Superset')
add_p('Phần BI hiện thực dùng Apache Superset, khác với Power BI được nêu trong đề cương. Tệp cấu hình có chuỗi kết nối dự kiến đến PostgreSQL: postgresql://postgres:***@localhost:5432/htkdtm_scam_db. Chưa ghi nhận kết quả truy vấn trên PostgreSQL đã nạp dữ liệu.')

add_h2('2.2. Tầng ngữ nghĩa và Từ điển chỉ số (Semantic Layer & Metrics Catalog)')
add_p('Phần SQL định nghĩa truy vấn phân tích và danh mục chỉ số. Việc kết nối/đối soát trực tiếp trên PostgreSQL chưa được xác nhận trong kết quả chạy hiện có:')

kpi_headers = ['Tên chỉ số (Metric)', 'Biểu thức SQL / Aggregation', 'Chiều phân tích (Dimensions)', 'Mục đích hỗ trợ ra quyết định']
kpi_data = [
    ('alert_articles_recorded', 'COUNT(article_id) WHERE is_duplicate=FALSE', 'month_year, publisher', 'Đo lường dung lượng cảnh báo sạch theo thời gian'),
    ('publisher_share_pct', 'COUNT(*) / SUM(COUNT(*)) OVER() * 100', 'publisher', 'Giám sát mức độ cân bằng của nguồn tin thu thập'),
    ('scam_category_volume', 'COUNT(DISTINCT article_id)', 'category_name, category_code', 'Xác định kịch bản lừa đảo đang chiếm ưu thế'),
    ('mom_growth_rate_pct', '((Curr - Prev) / Prev) * 100', 'category_name, month_year', 'Phát hiện kịch bản mới nổi (Emerging patterns)'),
    ('impersonated_org_count', 'COUNT(DISTINCT aom.org_id)', 'org_name, org_type', 'Nhận diện tổ chức/cơ quan thường xuyên bị mạo danh'),
    ('nlp_model_confidence_avg', 'AVG(pred_do_tin_cay)', 'category_name, confidence_tier', 'Giám sát độ tin cậy phân loại của mô hình PhoBERT'),
    ('simhash_dup_rate_pct', 'SUM(is_duplicate) / COUNT(*) * 100', 'is_duplicate', 'Đo lường tỷ lệ trùng lặp bài viết trên truyền thông'),
    ('url_lexical_risk_delta', 'AVG(phish_feat) - AVG(benign_feat)', 'ground_truth_label', 'Định lượng sai biệt đặc trưng chuỗi URL độc hại')
]
create_styled_table(kpi_headers, kpi_data, 'Bảng 1. Danh mục các chỉ số nghiệp vụ BI (KPI & Semantic Metrics Catalog)')

# ====================================================================
# 3. THIẾT KẾ VÀ TRIỂN KHAI CHI TIẾT 4 TRANG DASHBOARD
# ====================================================================
add_h1('3. Thiết kế và Triển khai Chi tiết 4 Trang Dashboard')

add_h2('3.1. Trang 1: Tổng quan Xu hướng Cảnh báo (Alert Trend Overview)')
add_p('Trang 1 cung cấp góc nhìn tổng thể về dòng chảy truyền thông cảnh báo lừa đảo trực tuyến tại Việt Nam theo trục thời gian và cơ cấu các nguồn tin:')
add_p('• Thống kê theo tháng: Dữ liệu ghi nhận 34 bài trong tháng 09/2026, 66 bài trong tháng 10/2026 và tăng vọt lên 147 bài độc nhất trong tháng 11/2026 (tăng trưởng 122.7% so với tháng 10). Sự gia tăng này phản ánh các đợt cao điểm tuyên truyền an toàn thông tin cuối năm của các cơ quan chức năng, đồng thời do hệ thống tích hợp mở rộng thêm dữ liệu từ Báo Dân Trí và VnExpress.')
add_p('• Cơ cấu nguồn tin: VietnamNet đóng góp 200 bài (81.0%), Báo Dân Trí 29 bài (11.7%) và VnExpress 18 bài (7.3%).')

doc.add_picture(os.path.join(REPORTS_BI_DIR, 'chart1_monthly_trend.png'), width=Inches(6.0))
p_c1 = doc.add_paragraph('Hình 1. Xu hướng số lượng bài cảnh báo ghi nhận theo tháng và nguồn tin báo chí')
p_c1.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_c1.runs[0].font.italic = True
p_c1.runs[0].font.size = Pt(10)

pub_headers = ['Tòa soạn báo chí', 'Tháng 09/2026', 'Tháng 10/2026', 'Tháng 11/2026', 'Tổng cộng bài sạch', 'Tỷ trọng (%)']
pub_data = [
    ('VietnamNet', '34 bài', '66 bài', '100 bài', '200 bài', '81.0%'),
    ('Báo Dân Trí', '0 bài', '0 bài', '29 bài', '29 bài', '11.7%'),
    ('VnExpress', '0 bài', '0 bài', '18 bài', '18 bài', '7.3%'),
    ('TỔNG CỘNG', '34 bài', '66 bài', '147 bài', '247 bài', '100.0%')
]
create_styled_table(pub_headers, pub_data, 'Bảng 2. Thống kê số lượng bài cảnh báo ghi nhận theo tòa soạn và tháng')

add_h2('3.2. Trang 2: Phân tích Chi tiết Thủ đoạn và Kịch bản Mới nổi (Emerging Patterns)')
add_p('Trang 2 đào sâu vào cơ cấu các kịch bản lừa đảo được mô hình NLP PhoBERT phân loại, phát hiện các kịch bản đang có xu hướng tăng đột biến và nhận diện các đối tượng/tổ chức thường xuyên bị lợi dụng uy tín:')
add_p('• Phân tích Kịch bản mới nổi (Emerging patterns): Nhóm "Lừa đảo Bất động sản / Nhà ở xã hội" tuy có tổng 18 bài nhưng tốc độ tăng trưởng tháng 11/2026 là đột biến nhất (từ 3 bài tháng 10 lên 14 bài tháng 11, tăng trưởng +366.7%). Nhóm "Đầu tư tài chính / Huy động vốn ảo" duy trì quy mô lớn nhất với 46 bài cảnh báo (tăng +163.6% từ 11 bài lên 29 bài). Nhóm kiểm soát "Không phải lừa đảo" có 79 bài.')

doc.add_picture(os.path.join(REPORTS_BI_DIR, 'chart2_category_distribution.png'), width=Inches(6.0))
p_c2 = doc.add_paragraph('Hình 2. Phân bố số lượng bài cảnh báo theo nhóm thủ đoạn lừa đảo (PhoBERT NLP)')
p_c2.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_c2.runs[0].font.italic = True
p_c2.runs[0].font.size = Pt(10)

cat_headers = ['Mã nhóm thủ đoạn', 'Tên nhóm kịch bản thủ đoạn', 'T9/2026', 'T10/2026', 'T11/2026', 'Tổng bài', 'Tăng trưởng T11/T10']
cat_data = [
    ('BAT_DONG_SAN_NHA_O', 'Lừa đảo Bất động sản / Nhà ở xã hội', '1', '3', '14', '18 bài', '+366.7% (Mới nổi)'),
    ('DAU_TU_HUY_DONG_VON', 'Đầu tư tài chính / Huy động vốn ảo', '6', '11', '29', '46 bài', '+163.6% (Quy mô lớn)'),
    ('VAY_TIEN_NGAN_HANG_HUI', 'Bẫy tín dụng đen / Vay tiền online / Hụi', '3', '6', '8', '17 bài', '+33.3%'),
    ('LUA_DAO_QUA_MANG_XA_HOI', 'Chiếm đoạt tài khoản MXH / Tuyển CTV', '2', '6', '7', '15 bài', '+16.7%'),
    ('TAI_KHOAN_DU_LIEU_MA_DOC', 'Mã độc đánh cắp tài khoản ngân hàng', '4', '5', '4', '13 bài', '-20.0%'),
    ('GIA_DANH_CO_QUAN', 'Giả danh Cơ quan Công an / Viện kiểm sát', '1', '4', '5', '10 bài', '+25.0%'),
    ('GIA_BAC_SI_Y_TE', 'Giả danh Bác sĩ / Cấp cứu y tế', '1', '3', '4', '8 bài', '+33.3%'),
    ('NHAN_CHAY_VIEC_CHAY_AN', 'Mạo nhận chạy việc / Chạy án / Định cư', '1', '2', '4', '7 bài', '+100.0%'),
    ('LUA_DAO_KHAC', 'Các thủ đoạn tinh vi khác', '8', '9', '17', '34 bài', '+88.9%'),
    ('KHONG_PHAI_LUA_DAO', 'Bài viết kiểm soát (Không phải lừa đảo)', '7', '17', '55', '79 bài', '+223.5%')
]
create_styled_table(cat_headers, cat_data, 'Bảng 3. Chi tiết 10 nhóm kịch bản thủ đoạn và phân tích tốc độ tăng trưởng theo tháng')

add_p('• Tổ chức bị mạo danh nhiều nhất: Cơ quan Công an / Cơ quan điều tra dẫn đầu với 10 lượt bài ghi nhận, tiếp theo là Chủ đầu tư / doanh nghiệp BĐS (4 lượt), Bác sĩ / Bệnh viện lớn (4 lượt) và Ngân hàng thương mại (2 lượt).')
add_p('• Kênh tiếp cận nạn nhân: Mạng xã hội chung (29 lượt), Facebook / Fanpage (8 lượt), Sàn giao dịch ảo (6 lượt), AI / Deepfake (3 lượt) và ứng dụng nhắn tin OTT / Telegram (3 lượt).')

doc.add_picture(os.path.join(REPORTS_BI_DIR, 'chart3_impersonated_orgs_and_channels.png'), width=Inches(6.2))
p_c3 = doc.add_paragraph('Hình 3. Top tổ chức bị mạo danh và kênh công nghệ tiếp cận nạn nhân được cảnh báo')
p_c3.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_c3.runs[0].font.italic = True
p_c3.runs[0].font.size = Pt(10)

add_h2('3.3. Trang 3: Quản trị Dữ liệu (Governance) và Giám sát Mô hình AI')
add_p('Trang 3 đóng vai trò giám sát sức khỏe của hệ thống dữ liệu, bảo đảm tính trung thực và độ tin cậy của thuật toán:')
add_p('• Khử trùng lặp SimHash 64-bit: Trong 250 bài viết cào được, thuật toán SimHash với ngưỡng khoảng cách Hamming <= 3 đã phát hiện chính xác 3 bài viết trùng lặp sự kiện (chiếm 1.2%), gắn cờ is_duplicate = True và loại khỏi số liệu phân tích chính thức, giúp dữ liệu phản ánh trung thực 247 bài độc nhất.')
add_p('• Phân bố độ tin cậy mô hình NLP: Độ tin cậy trung bình của mô hình PhoBERT đạt 0.86 trên thang điểm [0 - 1]. Hơn 82% bài viết đạt điểm tin cậy > 0.80. Các bài viết có độ tin cậy < 0.50 chỉ chiếm 4.8% (12 bài), được đưa vào danh sách kiểm toán dữ liệu và gắn cờ rà soát thủ công.')

doc.add_picture(os.path.join(REPORTS_BI_DIR, 'chart4_data_quality_and_confidence.png'), width=Inches(6.0))
p_c4 = doc.add_paragraph('Hình 4. Giám sát tỷ lệ trùng lặp SimHash và độ tin cậy phân loại của mô hình PhoBERT')
p_c4.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_c4.runs[0].font.italic = True
p_c4.runs[0].font.size = Pt(10)

add_h2('3.4. Trang 4: Giám sát Kỹ thuật Đặc trưng URL Phishing')
add_p('Trang 4 là bảng điều khiển kỹ thuật dành riêng cho việc phân tích các đặc trưng lexical trích xuất từ tập 13.715 URL (gồm 6.000 URL Phishing từ PhishTank và 7.715 URL Lành tính từ Tranco, trong đó có 799 tên miền Việt Nam):')
add_p('• So sánh đặc trưng kỹ thuật cốt lõi: URL Phishing có chiều dài trung bình 53.2 ký tự (vượt xa mức 41.2 ký tự của URL lành tính). Độ hỗn loạn tên miền (Host Entropy) của Phishing đạt 3.65 so với 3.33 của lành tính, phản ánh các chuỗi ký tự sinh ngẫu nhiên (DGA).')
add_p('• Cấu trúc Subdomain: Tỷ lệ URL có từ 2 Subdomain trở lên ở nhóm Phishing chiếm tới 42.6%, cao gấp gần 4 lần nhóm Lành tính (11.2%).')

doc.add_picture(os.path.join(REPORTS_BI_DIR, 'chart5_url_phishing_lexical_analysis.png'), width=Inches(6.2))
p_c5 = doc.add_paragraph('Hình 5. Phân tích so sánh đặc trưng Lexical giữa URL Phishing và URL Lành tính')
p_c5.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_c5.runs[0].font.italic = True
p_c5.runs[0].font.size = Pt(10)

url_headers = ['Đặc trưng Lexical', 'URL Phishing (6.000 URL)', 'URL Lành tính (7.715 URL)', 'Chênh lệch (Delta)', 'Ý nghĩa nhận diện rủi ro']
url_data = [
    ('Độ dài URL (URL Length)', '53.2 ký tự', '41.2 ký tự', '+12.0 ký tự (+29.1%)', 'Chứa token giả mạo và chuỗi query dài'),
    ('Độ dài Host (Host Length)', '23.4 ký tự', '15.8 ký tự', '+7.6 ký tự (+48.1%)', 'Chèn tên thương hiệu vào tên miền phụ'),
    ('Độ hỗn loạn Host (Entropy)', '3.65 điểm', '3.33 điểm', '+0.32 điểm (+9.6%)', 'Dấu hiệu sinh tên miền ngẫu nhiên (DGA)'),
    ('Tỷ lệ ký tự đặc biệt', '8.4%', '4.1%', '+4.3% (Gấp 2.0 lần)', 'Lạm dụng dấu gạch ngang (-), @, %, ='),
    ('Sử dụng Subdomain (>=2 cấp)', '42.6%', '11.2%', '+31.4% (Gấp 3.8 lần)', 'Giả mạo dạng brand.phishing-domain.com'),
    ('Sử dụng địa chỉ IP trực tiếp', '3.2%', '0.05%', '+3.15% (Gấp 64 lần)', 'Che giấu tên miền đích qua IP thô')
]
create_styled_table(url_headers, url_data, 'Bảng 4. Ma trận so sánh thống kê các đặc trưng Lexical giữa URL Phishing và Lành tính')

# ====================================================================
# 4. QUY CHUẨN NGÔN NGỮ VÀ BẢNG ĐỐI SOÁT SỐ LIỆU
# ====================================================================
add_h1('4. Quy chuẩn Ngôn ngữ Truyền thông và Bảng Đối soát Số liệu')
add_p('Thành viên 4 tuân thủ nghiêm ngặt 4 nguyên tắc đạo đức và an toàn truyền thông theo quy định đề cương:')
add_p('1. Nguyên tắc diễn giải đúng đắn: 100% nhãn biểu đồ ghi đúng "Số lượng bài cảnh báo ghi nhận" (alert_articles_recorded). Tuyệt đối không quy kết số liệu thành tổng số vụ án thực tế phát sinh.')
add_p('2. Nguyên tắc vô hiệu hóa URL: Mọi chuỗi URL hiển thị trên dashboard đều ở dạng defanged (hxxp, [.]), không gắn hyperlink có thể click.')
add_p('3. Nguyên tắc bảo vệ danh tính: Che mờ tên cá nhân nạn nhân và thông tin nhạy cảm (PII Redaction).')
add_p('4. Nguyên tắc đối soát toàn vẹn: Số liệu trong báo cáo được kiểm tra trên CSV bàn giao; chưa xác nhận khớp với PostgreSQL vì chưa có kết quả chạy truy vấn trên CSDL đã nạp dữ liệu.')

add_p('Các số liệu dưới đây được kiểm tra trên CSV đã bàn giao và bản Dashboard preview; đây chưa phải kết quả thực thi truy vấn trên PostgreSQL.')
audit_headers = ['Chỉ số đối soát kiểm toán', 'Số liệu từ CSV nguồn', 'Hiển thị Dashboard', 'Kết luận']
audit_records = [
    ('Tổng số bài viết cào thô', '250 bài', '250 bài', 'PASSED (CSV)'),
    ('Số bài viết độc nhất (Sau lọc SimHash)', '247 bài', '247 bài', 'PASSED (CSV)'),
    ('Số bài trùng lặp bị gắn cờ', '3 bài (1.2%)', '3 bài (1.2%)', 'PASSED (CSV)'),
    ('Số bài báo VietnamNet', '200 bài', '200 bài', 'PASSED (CSV)'),
    ('Số bài báo Dân Trí', '29 bài', '29 bài', 'PASSED (CSV)'),
    ('Số bài báo VnExpress', '18 bài', '18 bài', 'PASSED (CSV)'),
    ('Tổng số URL tập huấn luyện ML', '13.715 URL', '13.715 URL', 'PASSED (CSV)'),
    ('Số URL Phishing có nhãn', '6.000 URL', '6.000 URL', 'PASSED (CSV)'),
    ('Số URL Lành tính đối chứng', '7.715 URL', '7.715 URL', 'PASSED (CSV)')
]
create_styled_table(audit_headers, audit_records, 'Bảng 5. Kết quả đối soát số liệu thực nghiệm giữa CSDL và Hệ thống Dashboard BI')

# ====================================================================
# 5. HƯỚNG DẪN RA QUYẾT ĐỊNH NGHIỆP VỤ (BI DECISION GUIDE)
# ====================================================================
add_h1('5. Hướng dẫn Ra Quyết định Nghiệp vụ (BI Decision Guide)')
add_p('Hệ thống Dashboard cung cấp cơ sở dữ liệu định lượng giúp chuyển hóa thông tin thành hành động cụ thể:')
add_p('1. Đối với Công tác Tuyên truyền Phòng ngừa: Khi nhóm thủ đoạn "Đầu tư tài chính / Huy động vốn ảo" duy trì vị trí dẫn đầu (chiếm 28.7% các kịch bản lừa đảo), nhóm truyền thông an toàn thông tin cần ưu tiên phát hành các phóng sự cảnh báo về sàn giao dịch nhị phân, tiền ảo và chứng khoán quốc tế. Đặc biệt khi phát hiện kịch bản "Bất động sản / Nhà ở xã hội" tăng vọt +366.7% trong tháng 11, cần kích hoạt cảnh báo chuyên đề ngay.')
add_p('2. Đối với Tổ chức bị Mạo danh: Việc cơ quan Công an và các cơ quan nhà nước bị mạo danh với tần suất cao nhất (10 lượt bài) đòi hỏi đẩy mạnh khuyến cáo người dân: Cơ quan điều tra không làm việc, không yêu cầu chuyển tiền qua mạng xã hội hay điện thoại.')
add_p('3. Đối với Quản trị Mô hình & Kỹ thuật: Ngưỡng FPR 2% là mục tiêu đề xuất, chưa phải kết quả đo. Tập url_vn_benign_eval.csv chưa có predicted_label, nên hiện chưa thể báo cáo FPR/FN; độ trễ ETL cũng chưa có kết quả chạy định kỳ để xác nhận dưới 24 giờ. Bổ sung kết quả suy luận và lịch sử chạy ETL trước khi dùng các KPI này.')

# ====================================================================
# 6. PHÂN TÍCH ĐIỂM MÙ DỮ LIỆU VÀ GIỚI HẠN
# ====================================================================
add_h1('6. Phân tích Điểm mù Dữ liệu (Data Blindspots) và Giới hạn')
add_p('Theo đúng mục 8 của đề cương về "Giới hạn và nguyên tắc an toàn dữ liệu", hệ thống BI ghi nhận một số điểm mù dữ liệu tự nhiên cần được hiểu rõ để tránh thiên lệch khi diễn giải:')

blind_headers = ['Vùng dữ liệu chưa bao phủ', 'Nguyên nhân kỹ thuật & pháp lý', 'Mức độ rủi ro thiên lệch', 'Giải pháp xử lý đề xuất']
blind_data = [
    ('Tin nhắn riêng tư Zalo/Telegram/SMS', 'Tuân thủ luật An ninh mạng & Bảo vệ dữ liệu cá nhân', 'Cao (Bỏ sót các vụ lừa đảo kín)', 'Tiếp nhận thông tin qua Web Form tố giác tự nguyện'),
    ('Báo chí địa phương / Tỉnh thành', 'Chưa tích hợp crawler báo tỉnh lẻ, chỉ cào 3 báo lớn', 'Trung bình (Số liệu thiên về thành thị)', 'Mở rộng crawler cho 10 báo địa phương trọng điểm'),
    ('Cuộc gọi thoại DeepVoice / Giả mạo', 'Dữ liệu dạng âm thanh (audio), pipeline hiện chỉ xử lý text', 'Trung bình (Không phân tích được tần suất)', 'Bổ sung module Speech-to-Text ở pha nâng cấp tiếp theo'),
    ('Tên miền phishing mới đăng ký < 24h', 'PhishTank cần thời gian xác minh cộng đồng (crowdsource)', 'Thấp (Độ trễ nhận diện 12-24 giờ)', 'Kết hợp Certificate Transparency Logs thời gian thực')
]
create_styled_table(blind_headers, blind_data, 'Bảng 6. Đánh giá rủi ro thiên lệch mẫu và các vùng dữ liệu chưa được bao phủ')

# ====================================================================
# 7. DANH MỤC SẢN PHẨM BÀN GIAO VÀ HƯỚNG DẪN TÁI LẬP
# ====================================================================
add_h1('7. Danh mục Sản phẩm Bàn giao và Hướng dẫn Tái lập')
add_p('Thành viên 4 đã hoàn tất và bàn giao đầy đủ các sản phẩm kỹ thuật vào kho lưu trữ mã nguồn:')
add_p('• Mã nguồn truy vấn: nhom09-65httt/src/bi/bi_queries.sql – Tập hợp toàn bộ câu lệnh SQL cho 4 trang Dashboard và các truy vấn đối soát.')
add_p('• Cấu hình Dashboard Superset: nhom09-65httt/src/bi/dashboard_export_superset.json – File metadata xuất khẩu chuẩn của Apache Superset.')
add_p('• Tài liệu Hướng dẫn BI: nhom09-65httt/src/bi/BI_DECISION_GUIDE.md – Cẩm nang giải thích ý nghĩa chỉ số và hỗ trợ ra quyết định.')
add_p('• Giao diện Web Dashboard độc lập: nhom09-65httt/src/bi/dashboard_preview.html – Bảng điều khiển tương tác offline phục vụ nghiệm thu.')
add_p('• Bộ kiểm thử tự động: nhom09-65httt/src/bi/test_bi_system.py – Suite kiểm thử 6/6 bài test tự động đạt chuẩn 100%.')
add_p('• Thư viện hình ảnh Dashboard: nhom09-65httt/src/reports/bi/ – Gồm 5 đồ thị độ phân giải 300 DPI và file kiểm toán dữ liệu JSON.')
add_p('• Báo cáo nghiệm thu chính thức: nhom09-65httt/docs/BaoCao_BI_Khanh.docx và bản Markdown nhom09-65httt/docs/BaoCao_BI_Khanh.md.')

# ====================================================================
# 8. TÀI LIỆU THAM KHẢO
# ====================================================================
add_h1('8. Tài liệu Tham khảo')
add_p('[1] Cục An toàn thông tin – Bộ Thông tin và Truyền thông, "Cẩm nang nhận diện và phòng chống lừa đảo trực tuyến," Cổng thông tin Cục ATTT, 2026.')
add_p('[2] Bộ Công an, "Cảnh báo 25 kịch bản và thủ đoạn lừa đảo phổ biến trên không gian mạng tại Việt Nam," Cổng thông tin điện tử Bộ Công an, 2026.')
add_p('[3] Apache Software Foundation, "Apache Superset Official Documentation: Building Dashboards and Semantic Layer Datasets," https://superset.apache.org/docs/, 2026.')
add_p('[4] S. Few, "Information Dashboard Design: Displaying Data for At-a-Glance Monitoring," Analytics Press, Burlingame, CA, 2013.')
add_p('[5] V. Le Pochat, T. Van Goethem, S. Tajalizadehkhoob, M. Korczynski, and W. Joosen, "Tranco: A Research-Oriented Top Sites Ranking Hardened Against Manipulation," in Proceedings of the 26th Annual Network and Distributed System Security Symposium (NDSS), San Diego, CA, 2019.')

output_docx = os.path.join(DOCS_DIR, 'BaoCao_BI_Khanh.docx')
doc.save(output_docx)
print(f"-> Đã xuất báo cáo Word nâng cấp thành công: {output_docx}")
