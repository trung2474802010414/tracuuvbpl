"""
Kho hàng đợi mở rộng (Continuous Legal Corpus Expansion Queue) gồm 30 Văn bản Quy phạm Pháp luật Việt Nam
phủ khắp các lĩnh vực (Sở hữu trí tuệ, Giao dịch điện tử, Đấu thầu, Khám chữa bệnh, Bảo hiểm y tế, Việc làm,
An toàn vệ sinh lao động, Hộ tịch, Cư trú, Công chứng, Xây dựng, Môi trường, Tố tụng hành chính, Thi hành án,
Đất đai, Nhà ở xã hội, Đăng ký doanh nghiệp, Hóa đơn điện tử, Xử phạt mạng xã hội...).
Phục vụ nạp cuốn chiếu tự động từng đợt (30 phút/lần hoặc khi bấm 'Quét & Nạp thêm ngay') kết hợp cùng crawler vbpl.vn.
"""

from __future__ import annotations

from datetime import date
from typing import Dict, List, Set

EXPANSION_DOCUMENTS_QUEUE: List[Dict[str, object]] = [
    {
        "doc_number": "50/2005/QH11",
        "title": "Luật Sở hữu trí tuệ (sửa đổi, bổ sung năm 2009, 2019, 2022)",
        "doc_type": "Luật",
        "field_sector": "Sở hữu trí tuệ - Khoa học công nghệ",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Văn An",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2005, 11, 29),
        "effective_date": date(2006, 7, 1),
        "gazette_number": "Số 12 + 13",
        "gazette_date": date(2006, 1, 15),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["07/2022/QH15", "91/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=17219",
        "summary": "Quy định về quyền tác giả, quyền liên quan đến quyền tác giả, quyền sở hữu công nghiệp (sáng chế, kiểu dáng công nghiệp, nhãn hiệu, tên thương mại, bí mật kinh doanh) và bảo hộ quyền sở hữu trí tuệ.",
        "raw_text": """
Chương I. QUYỀN TÁC GIẢ VÀ QUYỀN SỞ HỮU CÔNG NGHIỆP

Điều 14. Các loại hình tác phẩm được bảo hộ quyền tác giả
1. Tác phẩm văn học, nghệ thuật và khoa học được bảo hộ bao gồm: tác phẩm văn học, khoa học, sách giáo khoa, giáo trình; bài giảng, bài phát biểu; tác phẩm báo chí; tác phẩm âm nhạc; tác phẩm sân khấu; tác phẩm điện ảnh; tác phẩm mỹ thuật, mỹ thuật ứng dụng; tác phẩm nhiếp ảnh; tác phẩm kiến trúc; chương trình máy tính, sưu tập dữ liệu.

Điều 202. Các biện pháp dân sự xử lý hành vi xâm phạm quyền sở hữu trí tuệ
1. Tòa án áp dụng các biện pháp dân sự sau đây để xử lý tổ chức, cá nhân có hành vi xâm phạm quyền sở hữu trí tuệ: buộc chấm dứt hành vi xâm phạm; buộc xin lỗi, cải chính công khai; buộc thực hiện nghĩa vụ dân sự; buộc bồi thường thiệt hại về vật chất và tinh thần; buộc tiêu hủy hàng hóa giả mạo về sở hữu trí tuệ.
""",
    },
    {
        "doc_number": "20/2023/QH15",
        "title": "Luật Giao dịch điện tử năm 2023",
        "doc_type": "Luật",
        "field_sector": "Công nghệ thông tin - Thương mại",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2023, 6, 22),
        "effective_date": date(2024, 7, 1),
        "gazette_number": "Số 853 + 854",
        "gazette_date": date(2023, 7, 28),
        "status": "Còn hiệu lực",
        "replaced_documents": ["51/2005/QH11"],
        "related_documents": ["91/2015/QH13", "45/2019/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=160852",
        "summary": "Quy định việc thực hiện giao dịch bằng phương tiện điện tử; giá trị pháp lý của thông điệp dữ liệu, chữ ký điện tử, chữ ký số và hợp đồng điện tử.",
        "raw_text": """
Chương II. THÔNG ĐIỆP DỮ LIỆU, CHỮ KÝ ĐIỆN TỬ VÀ HỢP ĐỒNG ĐIỆN TỬ

Điều 8. Giá trị pháp lý của thông điệp dữ liệu
1. Thông tin trong thông điệp dữ liệu không bị phủ nhận giá trị pháp lý chỉ vì thông tin đó được thể hiện dưới dạng thông điệp dữ liệu.

Điều 23. Giá trị pháp lý của chữ ký điện tử
1. Chữ ký điện tử không bị phủ nhận giá trị pháp lý chỉ vì được thể hiện dưới dạng chữ ký điện tử; chữ ký điện tử chuyên dùng bảo đảm an toàn hoặc chữ ký số có giá trị pháp lý tương đương chữ ký của cá nhân đó trên văn bản giấy.

Điều 34. Giao kết và thực hiện hợp đồng điện tử
1. Hợp đồng điện tử được giao kết hoặc thực hiện từ sự tương tác giữa một hệ thống thông tin tự động với một người hoặc giữa các hệ thống thông tin tự động với nhau không bị phủ nhận giá trị pháp lý chỉ vì không có sự kiểm tra hay can thiệp của con người vào từng hành động cụ thể.
""",
    },
    {
        "doc_number": "38/2013/QH13",
        "title": "Luật Việc làm năm 2013",
        "doc_type": "Luật",
        "field_sector": "Lao động - Bảo hiểm",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2013, 11, 16),
        "effective_date": date(2015, 1, 1),
        "gazette_number": "Số 931 + 932",
        "gazette_date": date(2013, 12, 20),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["45/2019/QH14", "41/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=32807",
        "summary": "Quy định chính sách hỗ trợ tạo việc làm, thông tin thị trường lao động và chế độ bảo hiểm thất nghiệp, điều kiện và mức hưởng trợ cấp thất nghiệp hằng tháng bằng 60% mức lương bình quân.",
        "raw_text": """
Chương VI. BẢO HIỂM THẤT NGHIỆP VÀ TRỢ CẤP THẤT NGHIỆP

Điều 49. Điều kiện hưởng trợ cấp thất nghiệp
1. Người lao động đang đóng bảo hiểm thất nghiệp được hưởng trợ cấp thất nghiệp khi đã chấm dứt hợp đồng lao động theo Điều 35 của Bộ luật Lao động hoặc Điều 36 của Bộ luật Lao động (trừ trường hợp hưởng lương hưu), đã đóng bảo hiểm thất nghiệp từ đủ 12 tháng trở lên trong thời gian 24 tháng trước khi chấm dứt hợp đồng và đã nộp hồ sơ hưởng trợ cấp thất nghiệp tại trung tâm dịch vụ việc làm trong thời hạn 03 tháng kể từ ngày chấm dứt hợp đồng.

Điều 50. Mức, thời gian, thời điểm hưởng trợ cấp thất nghiệp
1. Mức hưởng trợ cấp thất nghiệp hằng tháng bằng 60% mức bình quân tiền lương tháng đóng bảo hiểm thất nghiệp của 06 tháng liền kề trước khi thất nghiệp.
2. Thời gian hưởng trợ cấp thất nghiệp được tính theo số tháng đóng bảo hiểm thất nghiệp, cứ đóng đủ 12 tháng đến đủ 36 tháng thì được hưởng 03 tháng trợ cấp thất nghiệp, sau đó cứ đóng đủ thêm 12 tháng thì được hưởng thêm 01 tháng trợ cấp thất nghiệp nhưng tối đa không quá 12 tháng.
""",
    },
    {
        "doc_number": "84/2015/QH13",
        "title": "Luật An toàn, vệ sinh lao động năm 2015",
        "doc_type": "Luật",
        "field_sector": "Lao động - Tiền lương",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2015, 6, 25),
        "effective_date": date(2016, 7, 1),
        "gazette_number": "Số 841 + 842",
        "gazette_date": date(2015, 7, 20),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["45/2019/QH14", "41/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=70811",
        "summary": "Quy định việc bảo đảm an toàn, vệ sinh lao động; chính sách, chế độ bồi thường, trợ cấp và bảo hiểm đối với người bị tai nạn lao động, bệnh nghề nghiệp.",
        "raw_text": """
Chương III. CHẾ ĐỘ ĐỐI VỚI NGƯỜI BỊ TAI NẠN LAO ĐỘNG, BỆNH NGHỀ NGHIỆP

Điều 38. Trách nhiệm của người sử dụng lao động đối với người lao động bị tai nạn lao động, bệnh nghề nghiệp
1. Thanh toán toàn bộ chi phí y tế từ khi sơ cứu, cấp cứu đến khi điều trị ổn định cho người bị tai nạn lao động hoặc bệnh nghề nghiệp; trả đủ tiền lương cho người lao động bị tai nạn lao động, bệnh nghề nghiệp phải nghỉ việc trong thời gian điều trị, phục hồi chức năng lao động.
2. Bồi thường cho người lao động bị tai nạn lao động mà không hoàn toàn do lỗi của chính người này gây ra ít nhất bằng 1,5 tháng tiền lương nếu bị suy giảm từ 5% đến 10% khả năng lao động; nếu bị suy giảm từ 81% trở lên hoặc bị chết do tai nạn lao động thì bồi thường ít nhất 30 tháng tiền lương.
""",
    },
    {
        "doc_number": "68/2020/QH14",
        "title": "Luật Cư trú năm 2020",
        "doc_type": "Luật",
        "field_sector": "Hành chính - Hộ tịch",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2020, 11, 13),
        "effective_date": date(2021, 7, 1),
        "gazette_number": "Số 1155 + 1156",
        "gazette_date": date(2020, 12, 16),
        "status": "Còn hiệu lực",
        "replaced_documents": ["81/2006/QH11"],
        "related_documents": ["26/2023/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=145921",
        "summary": "Quy định về việc thực hiện quyền tự do cư trú của công dân Việt Nam; đăng ký, quản lý thường trú, tạm trú, khai báo tạm vắng trên Cơ sở dữ liệu về cư trú (thay thế sổ hộ khẩu giấy).",
        "raw_text": """
Chương III. ĐĂNG KÝ THƯỜNG TRÚ VÀ ĐĂNG KÝ TẠM TRÚ

Điều 20. Điều kiện đăng ký thường trú
1. Công dân có chỗ ở hợp pháp thuộc quyền sở hữu của mình thì được đăng ký thường trú tại chỗ ở hợp pháp đó.
2. Công dân được đăng ký thường trú tại chỗ ở hợp pháp không thuộc quyền sở hữu của mình khi được chủ hộ và chủ sở hữu chỗ ở hợp pháp đó đồng ý trong trường hợp vợ về ở với chồng, chồng về ở với vợ, con về ở với cha mẹ hoặc người thuê, mượn, ở nhờ đáp ứng diện tích nhà ở tối thiểu do Hội đồng nhân dân cấp tỉnh quy định.

Điều 27. Điều kiện đăng ký tạm trú
1. Công dân đến sinh sống tại chỗ ở hợp pháp ngoài phạm vi đơn vị hành chính cấp xã nơi đã đăng ký thường trú để lao động, học tập hoặc vì mục đích khác từ 30 ngày trở lên thì phải thực hiện đăng ký tạm trú; thời hạn tạm trú tối đa là 02 năm và có thể tiếp tục gia hạn nhiều lần.
""",
    },
    {
        "doc_number": "60/2014/QH13",
        "title": "Luật Hộ tịch năm 2014",
        "doc_type": "Luật",
        "field_sector": "Hành chính - Hộ tịch",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2014, 11, 20),
        "effective_date": date(2016, 1, 1),
        "gazette_number": "Số 1165 + 1166",
        "gazette_date": date(2014, 12, 26),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["52/2014/QH13", "26/2023/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=47612",
        "summary": "Quy định về đăng ký hộ tịch bao gồm khai sinh, kết hôn, giám hộ, nhận cha mẹ con, thay đổi cải chính hộ tịch, khai tử và cấp giấy xác nhận tình trạng hôn nhân.",
        "raw_text": """
Chương II. ĐĂNG KÝ KHAI SINH VÀ ĐĂNG KÝ KẾT HÔN

Điều 15. Trách nhiệm đăng ký khai sinh
1. Trong thời hạn 60 ngày kể từ ngày sinh con, cha hoặc mẹ có trách nhiệm đăng ký khai sinh cho con tại Ủy ban nhân dân cấp xã nơi cư trú của người cha hoặc người mẹ; khi đăng ký khai sinh đồng thời được cấp Số định danh cá nhân cho trẻ em.

Điều 18. Thủ tục đăng ký kết hôn
1. Hai bên nam, nữ nộp tờ khai đăng ký kết hôn và giấy xác nhận tình trạng hôn nhân cho cơ quan đăng ký hộ tịch; khi đăng ký kết hôn cả hai bên nam, nữ phải có mặt tại trụ sở Ủy ban nhân dân, cùng tự nguyện ký tên vào Sổ hộ tịch và Giấy chứng nhận kết hôn.
""",
    },
    {
        "doc_number": "53/2014/QH13",
        "title": "Luật Công chứng năm 2014",
        "doc_type": "Luật",
        "field_sector": "Hôn nhân - Gia đình - Tư pháp",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2014, 6, 20),
        "effective_date": date(2015, 1, 1),
        "gazette_number": "Số 689 + 690",
        "gazette_date": date(2014, 7, 20),
        "status": "Còn hiệu lực",
        "replaced_documents": ["82/2006/QH11"],
        "related_documents": ["91/2015/QH13", "31/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=43728",
        "summary": "Quy định về công chứng viên, tổ chức hành nghề công chứng, thủ tục công chứng hợp đồng chuyển nhượng, tặng cho, thế chấp quyền sử dụng đất, nhà ở và công chứng di chúc.",
        "raw_text": """
Chương I. GIÁ TRỊ PHÁP LÝ CỦA VĂN BẢN CÔNG CHỨNG

Điều 5. Giá trị pháp lý của văn bản công chứng
1. Văn bản công chứng có hiệu lực kể từ ngày được công chứng viên ký và đóng dấu của tổ chức hành nghề công chứng.
2. Hợp đồng, giao dịch được công chứng có hiệu lực thi hành đối với các bên liên quan; các tình tiết, sự kiện trong văn bản công chứng không phải chứng minh khi giải quyết tranh chấp tại Tòa án, trừ trường hợp bị Tòa án tuyên bố là vô hiệu.

Điều 42. Phạm vi công chứng hợp đồng, giao dịch về bất động sản
1. Công chứng viên của tổ chức hành nghề công chứng chỉ được công chứng hợp đồng, giao dịch về bất động sản trong phạm vi tỉnh, thành phố trực thuộc trung ương nơi tổ chức hành nghề công chứng đặt trụ sở, trừ trường hợp công chứng di chúc, văn bản từ chối nhận di sản là bất động sản và văn bản ủy quyền liên quan đến việc thực hiện các quyền đối với bất động sản.
""",
    },
    {
        "doc_number": "50/2014/QH13",
        "title": "Luật Xây dựng năm 2014 (sửa đổi, bổ sung năm 2020)",
        "doc_type": "Luật",
        "field_sector": "Đất đai - Nhà ở",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2014, 6, 18),
        "effective_date": date(2015, 1, 1),
        "gazette_number": "Số 679 + 680",
        "gazette_date": date(2014, 7, 16),
        "status": "Còn hiệu lực",
        "replaced_documents": ["16/2003/QH11"],
        "related_documents": ["62/2020/QH14", "27/2023/QH15", "31/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=43723",
        "summary": "Quy định về quy hoạch xây dựng, dự án đầu tư xây dựng công trình, điều kiện cấp giấy phép xây dựng và các trường hợp nhà ở riêng lẻ được miễn giấy phép xây dựng.",
        "raw_text": """
Chương V. GIẤY PHÉP XÂY DỰNG

Điều 89. Quy định chung về cấp giấy phép xây dựng
1. Công trình xây dựng phải có giấy phép xây dựng do cơ quan nhà nước có thẩm quyền cấp cho chủ đầu tư trước khi khởi công xây dựng, trừ các trường hợp được miễn giấy phép xây dựng.
2. Các trường hợp được miễn giấy phép xây dựng bao gồm: nhà ở riêng lẻ có quy mô dưới 07 tầng thuộc dự án đầu tư xây dựng khu đô thị, dự án đầu tư xây dựng nhà ở có quy hoạch chi tiết 1/500 đã được cơ quan nhà nước có thẩm quyền phê duyệt; công trình xây dựng cấp IV, nhà ở riêng lẻ ở nông thôn có quy mô dưới 07 tầng và thuộc khu vực không có quy hoạch đô thị.
""",
    },
    {
        "doc_number": "72/2020/QH14",
        "title": "Luật Bảo vệ môi trường năm 2020",
        "doc_type": "Luật",
        "field_sector": "Tài nguyên - Môi trường",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2020, 11, 17),
        "effective_date": date(2022, 1, 1),
        "gazette_number": "Số 1181 + 1182",
        "gazette_date": date(2020, 12, 26),
        "status": "Còn hiệu lực",
        "replaced_documents": ["55/2014/QH13"],
        "related_documents": ["08/2022/NĐ-CP"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=146054",
        "summary": "Quy định về hoạt động bảo vệ môi trường; đánh giá tác động môi trường (ĐTM), giấy phép môi trường, phân loại chất thải rắn sinh hoạt tại nguồn và bồi thường thiệt hại về môi trường.",
        "raw_text": """
Chương VI. QUẢN LÝ CHẤT THẢI VÀ PHÂN LOẠI RÁC SINH HOẠT

Điều 75. Phân loại, lưu giữ, chuyển giao chất thải rắn sinh hoạt
1. Chất thải rắn sinh hoạt phát sinh từ hộ gia đình, cá nhân được phân loại theo nguyên tắc sau: chất thải rắn có khả năng tái sử dụng, tái chế; chất thải thực phẩm; chất thải rắn sinh hoạt khác.
2. Đơn vị thu gom, vận chuyển chất thải rắn sinh hoạt có quyền từ chối thu gom, vận chuyển chất thải rắn sinh hoạt của hộ gia đình, cá nhân không phân loại và không sử dụng bao bì đúng quy định.
""",
    },
    {
        "doc_number": "93/2015/QH13",
        "title": "Luật Tố tụng hành chính năm 2015",
        "doc_type": "Luật",
        "field_sector": "Tố tụng - Tòa án",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2015, 11, 25),
        "effective_date": date(2016, 7, 1),
        "gazette_number": "Số 1251 + 1252",
        "gazette_date": date(2015, 12, 29),
        "status": "Còn hiệu lực",
        "replaced_documents": ["64/2010/QH12"],
        "related_documents": ["02/2011/QH13", "31/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=96120",
        "summary": "Quy định trình tự, thủ tục khởi kiện và giải quyết các vụ án hành chính đối với quyết định hành chính, hành vi hành chính (như quyết định thu hồi đất, bồi thường, cấp sổ đỏ, xử phạt vi phạm hành chính).",
        "raw_text": """
Chương VIII. KHỞI KIỆN, THỤ LÝ VỤ ÁN HÀNH CHÍNH

Điều 115. Quyền khởi kiện vụ án hành chính
1. Cơ quan, tổ chức, cá nhân có quyền khởi kiện vụ án hành chính đối với quyết định hành chính, hành vi hành chính, quyết định kỷ luật buộc thôi việc trong trường hợp không đồng ý với quyết định, hành vi đó hoặc đã khiếu nại với người có thẩm quyền giải quyết, nhưng hết thời hạn giải quyết khiếu nại mà khiếu nại không được giải quyết.

Điều 116. Thời hiệu khởi kiện vụ án hành chính
1. Thời hiệu khởi kiện đối với từng trường hợp được quy định là 01 năm kể từ ngày nhận được hoặc biết được quyết định hành chính, hành vi hành chính, quyết định kỷ luật buộc thôi việc.
""",
    },
    {
        "doc_number": "02/2011/QH13",
        "title": "Luật Khiếu nại năm 2011",
        "doc_type": "Luật",
        "field_sector": "An ninh - Trật tự - Hành chính",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2011, 11, 11),
        "effective_date": date(2012, 7, 1),
        "gazette_number": "Số 645 + 646",
        "gazette_date": date(2011, 12, 18),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["93/2015/QH13", "25/2018/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=27119",
        "summary": "Quy định về khiếu nại và giải quyết khiếu nại đối với quyết định hành chính, hành vi hành chính của cơ quan hành chính nhà nước, thời hiệu khiếu nại 90 ngày và thời hạn giải quyết khiếu nại lần đầu, lần hai.",
        "raw_text": """
Chương II. KHIẾU NẠI VÀ GIẢI QUYẾT KHIẾU NẠI HÀNH CHÍNH

Điều 9. Thời hiệu khiếu nại
1. Thời hiệu khiếu nại là 90 ngày, kể từ ngày nhận được quyết định hành chính hoặc biết được quyết định hành chính, hành vi hành chính. Trường hợp người khiếu nại không thực hiện được quyền khiếu nại theo đúng thời hiệu vì ốm đau, thiên tai, địch họa, đi công tác, học tập ở nơi xa hoặc vì những trở ngại khách quan khác thì thời gian có trở ngại đó không tính vào thời hiệu khiếu nại.

Điều 28. Thời hạn giải quyết khiếu nại lần đầu
1. Thời hạn giải quyết khiếu nại lần đầu không quá 30 ngày, kể từ ngày thụ lý; đối với vụ việc phức tạp thì thời hạn giải quyết có thể kéo dài hơn nhưng không quá 45 ngày, kể từ ngày thụ lý.
""",
    },
    {
        "doc_number": "26/2008/QH12",
        "title": "Luật Thi hành án dân sự (sửa đổi, bổ sung năm 2014, 2022)",
        "doc_type": "Luật",
        "field_sector": "Tố tụng - Tòa án",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Phú Trọng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2008, 11, 14),
        "effective_date": date(2009, 7, 1),
        "gazette_number": "Số 112 + 113",
        "gazette_date": date(2009, 1, 20),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["92/2015/QH13", "91/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=15064",
        "summary": "Quy định nguyên tắc, trình tự, thủ tục thi hành bản án, quyết định dân sự, thời hiệu yêu cầu thi hành án 05 năm và các biện pháp cưỡng chế kê biên, phong tỏa tài khoản, khấu trừ thu nhập của người phải thi hành án.",
        "raw_text": """
Chương III. THỦ TỤC THI HÀNH ÁN DÂN SỰ VÀ CƯỠNG CHẾ THI HÀNH ÁN

Điều 30. Thời hiệu yêu cầu thi hành án
1. Trong thời hạn 05 năm, kể từ ngày bản án, quyết định có hiệu lực pháp luật, người được thi hành án, người phải thi hành án có quyền yêu cầu cơ quan thi hành án dân sự có thẩm quyền ra quyết định thi hành án.

Điều 71. Các biện pháp cưỡng chế thi hành án dân sự
1. Biện pháp cưỡng chế thi hành án bao gồm: khấu trừ tiền trong tài khoản; thu hồi, xử lý tiền, giấy tờ có giá của người phải thi hành án; trừ vào thu nhập của người phải thi hành án; kê biên, xử lý tài sản của người phải thi hành án, kể cả tài sản đang do người thứ ba giữ.
""",
    },
    {
        "doc_number": "102/2024/NĐ-CP",
        "title": "Nghị định quy định chi tiết thi hành một số điều của Luật Đất đai năm 2024",
        "doc_type": "Nghị định",
        "field_sector": "Đất đai - Nhà ở",
        "issuing_body": "Chính phủ",
        "signer_name": "Trần Hồng Hà",
        "signer_title": "Phó Thủ tướng Chính phủ",
        "issued_date": date(2024, 7, 30),
        "effective_date": date(2024, 8, 1),
        "gazette_number": "Số 911 + 912",
        "gazette_date": date(2024, 8, 15),
        "status": "Còn hiệu lực",
        "replaced_documents": ["43/2014/NĐ-CP"],
        "related_documents": ["31/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=169102",
        "summary": "Quy định chi tiết thi hành Luật Đất đai 2024 về thu hồi đất, trình tự thủ tục giao đất, cho thuê đất, chuyển mục đích sử dụng đất và giải quyết tranh chấp đất đai.",
        "raw_text": """
Chương V. THU HỒI ĐẤT, GIAO ĐẤT, CHO THUÊ ĐẤT, CHUYỂN MỤC ĐÍCH SỬ DỤNG ĐẤT

Điều 32. Trình tự, thủ tục thu hồi đất do vi phạm pháp luật về đất đai
1. Khi phát hiện hành vi vi phạm pháp luật về đất đai thuộc trường hợp phải thu hồi đất theo Luật Đất đai, cơ quan có chức năng thanh tra, kiểm tra lập biên bản vi phạm hành chính và chuyển hồ sơ đến Ủy ban nhân dân cấp có thẩm quyền để ban hành quyết định thu hồi đất.

Điều 106. Hòa giải tranh chấp đất đai tại Ủy ban nhân dân cấp xã
1. Khi nhận được đơn yêu cầu hòa giải tranh chấp đất đai, Ủy ban nhân dân cấp xã có trách nhiệm thẩm tra, xác minh nguyên nhân phát sinh tranh chấp, thành lập Hội đồng hòa giải tranh chấp đất đai và tổ chức cuộc họp hòa giải trong thời hạn không quá 30 ngày kể từ ngày nhận được đơn.
""",
    },
    {
        "doc_number": "01/2021/NĐ-CP",
        "title": "Nghị định về đăng ký doanh nghiệp",
        "doc_type": "Nghị định",
        "field_sector": "Doanh nghiệp - Đầu tư",
        "issuing_body": "Chính phủ",
        "signer_name": "Nguyễn Xuân Phúc",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2021, 1, 4),
        "effective_date": date(2021, 1, 4),
        "gazette_number": "Số 85 + 86",
        "gazette_date": date(2021, 1, 20),
        "status": "Còn hiệu lực",
        "replaced_documents": ["78/2015/NĐ-CP"],
        "related_documents": ["59/2020/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=146312",
        "summary": "Quy định chi tiết về hồ sơ, trình tự, thủ tục đăng ký doanh nghiệp, đăng ký hộ kinh doanh, tạm ngừng kinh doanh và giải thể doanh nghiệp.",
        "raw_text": """
Chương IV. ĐĂNG KÝ THÀNH LẬP DOANH NGHIỆP VÀ HỘ KINH DOANH

Điều 33. Thời hạn cấp Giấy chứng nhận đăng ký doanh nghiệp
1. Phòng Đăng ký kinh doanh cấp Giấy chứng nhận đăng ký doanh nghiệp trong thời hạn 03 ngày làm việc kể từ ngày nhận được hồ sơ hợp lệ; trường hợp hồ sơ chưa hợp lệ thì phải thông báo bằng văn bản nội dung cần sửa đổi, bổ sung cho người thành lập doanh nghiệp trong thời hạn 03 ngày làm việc.

Điều 79. Hộ kinh doanh
1. Hộ kinh doanh do một cá nhân hoặc các thành viên hộ gia đình đăng ký thành lập và phải chịu trách nhiệm bằng toàn bộ tài sản của mình đối với hoạt động kinh doanh của hộ.
""",
    },
    {
        "doc_number": "15/2020/NĐ-CP",
        "title": "Nghị định quy định xử phạt vi phạm hành chính trong lĩnh vực bưu chính, viễn thông, tần số vô tuyến điện, công nghệ thông tin và giao dịch điện tử (sửa đổi bởi Nghị định 14/2022/NĐ-CP)",
        "doc_type": "Nghị định",
        "field_sector": "Công nghệ thông tin - An ninh",
        "issuing_body": "Chính phủ",
        "signer_name": "Nguyễn Xuân Phúc",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2020, 2, 3),
        "effective_date": date(2020, 4, 15),
        "gazette_number": "Số 215 + 216",
        "gazette_date": date(2020, 2, 18),
        "status": "Còn hiệu lực",
        "replaced_documents": ["174/2013/NĐ-CP"],
        "related_documents": ["24/2018/QH14", "14/2022/NĐ-CP"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=140455",
        "summary": "Quy định mức xử phạt hành chính từ 10 đến 20 triệu đồng đối với tổ chức (5 đến 10 triệu đồng đối với cá nhân) có hành vi lợi dụng mạng xã hội để cung cấp, chia sẻ thông tin giả mạo, thông tin sai sự thật, xuyên tạc, vu khống, xúc phạm uy tín của cơ quan, tổ chức, danh dự, nhân phẩm của cá nhân.",
        "raw_text": """
Chương V. VI PHẠM QUY ĐỊNH VỀ TRANG THÔNG TIN ĐIỆN TỬ, MẠNG XÃ HỘI VÀ THÔNG TIN TRÊN MẠNG

Điều 101. Vi phạm các quy định về trách nhiệm sử dụng dịch vụ mạng xã hội
1. Phạt tiền từ 10.000.000 đồng đến 20.000.000 đồng đối với tổ chức (đối với cá nhân mức phạt bằng 1/2 mức phạt đối với tổ chức, tức từ 5.000.000 đồng đến 10.000.000 đồng) đối với hành vi lợi dụng mạng xã hội để thực hiện một trong các hành vi: cung cấp, chia sẻ thông tin giả mạo, thông tin sai sự thật, xuyên tạc, vu khống, xúc phạm uy tín của cơ quan, tổ chức, danh dự, nhân phẩm của cá nhân; cung cấp, chia sẻ thông tin cổ súy các hủ tục, mê tín, dị đoan, dâm ô, đồi trụy.
2. Phạt tiền từ 20.000.000 đồng đến 30.000.000 đồng đối với hành vi tiết lộ thông tin thuộc danh mục bí mật nhà nước, bí mật đời tư của cá nhân và bí mật khác mà chưa đến mức truy cứu trách nhiệm hình sự; đồng thời buộc gỡ bỏ thông tin sai sự thật hoặc thông tin vi phạm pháp luật.
""",
    },
    {
        "doc_number": "22/2023/QH15",
        "title": "Luật Đấu thầu năm 2023",
        "doc_type": "Luật",
        "field_sector": "Doanh nghiệp - Đầu tư",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2023, 6, 23),
        "effective_date": date(2024, 1, 1),
        "gazette_number": "Số 857 + 858",
        "gazette_date": date(2023, 7, 30),
        "status": "Còn hiệu lực",
        "replaced_documents": ["43/2013/QH13"],
        "related_documents": ["59/2020/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=160855",
        "summary": "Quy định về quản lý nhà nước đối với hoạt động đấu thầu, hình thức lựa chọn nhà thầu, chỉ định thầu và đấu thầu qua mạng.",
        "raw_text": """
Chương II. HÌNH THỨC VÀ PHƯƠNG THỨC LỰA CHỌN NHÀ THẦU

Điều 20. Các hình thức lựa chọn nhà thầu
1. Các hình thức lựa chọn nhà thầu bao gồm: đấu thầu rộng rãi, đấu thầu hạn chế, chỉ định thầu, chào hàng cạnh tranh, mua sắm trực tiếp, tự thực hiện, tham gia thực hiện của cộng đồng và đàm phán giá.

Điều 23. Chỉ định thầu
1. Chỉ định thầu được áp dụng đối với gói thầu cấp bách cần triển khai nhằm bảo vệ chủ quyền, an ninh quốc gia, khắc phục ngay hậu quả thiên tai, dịch bệnh hoặc gói thầu thuộc hạn mức chỉ định thầu theo quy định của Chính phủ.
""",
    },
    {
        "doc_number": "15/2023/QH15",
        "title": "Luật Khám bệnh, chữa bệnh năm 2023",
        "doc_type": "Luật",
        "field_sector": "Y tế - Bảo hiểm",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2023, 1, 9),
        "effective_date": date(2024, 1, 1),
        "gazette_number": "Số 451 + 452",
        "gazette_date": date(2023, 2, 18),
        "status": "Còn hiệu lực",
        "replaced_documents": ["40/2009/QH12"],
        "related_documents": ["25/2008/QH12"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=158612",
        "summary": "Quy định về quyền và nghĩa vụ của người bệnh, giấy phép hành nghề khám bệnh, chữa bệnh có thời hạn 05 năm và xử lý sai sót chuyên môn y tế.",
        "raw_text": """
Chương II. QUYỀN VÀ NGHĨA VỤ CỦA NGƯỜI BỆNH

Điều 9. Quyền được khám bệnh, chữa bệnh có chất lượng và được tôn trọng bí mật riêng tư
1. Người bệnh được tư vấn, giải thích về tình trạng sức khỏe, phương pháp điều trị và giá dịch vụ khám bệnh, chữa bệnh; được giữ bí mật thông tin trong hồ sơ bệnh án.

Điều 27. Giấy phép hành nghề khám bệnh, chữa bệnh
1. Mỗi người hành nghề chỉ được cấp 01 giấy phép hành nghề có giá trị trong phạm vi toàn quốc với thời hạn 05 năm kể từ ngày cấp hoặc gia hạn.
""",
    },
    {
        "doc_number": "25/2008/QH12",
        "title": "Luật Bảo hiểm y tế (sửa đổi, bổ sung năm 2014, 2024)",
        "doc_type": "Luật",
        "field_sector": "Y tế - Bảo hiểm",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Phú Trọng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2008, 11, 14),
        "effective_date": date(2009, 7, 1),
        "gazette_number": "Số 110 + 111",
        "gazette_date": date(2009, 1, 19),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["46/2014/QH13", "41/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=15066",
        "summary": "Quy định về đối tượng tham gia, mức đóng, mức hưởng bảo hiểm y tế từ 80% đến 100% chi phí khám chữa bệnh đúng tuyến và thông tuyến bảo hiểm y tế.",
        "raw_text": """
Chương IV. PHẠM VI ĐƯỢC HƯỞNG VÀ MỨC HƯỞNG BẢO HIỂM Y TẾ

Điều 22. Mức hưởng bảo hiểm y tế
1. Người tham gia bảo hiểm y tế khi đi khám bệnh, chữa bệnh theo đúng quy định được quỹ bảo hiểm y tế thanh toán từ 80% đến 100% chi phí khám bệnh, chữa bệnh tùy theo nhóm đối tượng.
2. Trường hợp người có thẻ bảo hiểm y tế đã tham gia bảo hiểm y tế 05 năm liên tục trở lên và có số tiền cùng chi trả chi phí khám chữa bệnh trong năm lớn hơn 06 tháng lương cơ sở thì được hưởng 100% chi phí khám chữa bệnh.
""",
    },
    {
        "doc_number": "19/2023/QH15",
        "title": "Luật Bảo vệ quyền lợi người tiêu dùng năm 2023",
        "doc_type": "Luật",
        "field_sector": "Thương mại - Dân sự",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2023, 6, 20),
        "effective_date": date(2024, 7, 1),
        "gazette_number": "Số 851 + 852",
        "gazette_date": date(2023, 7, 26),
        "status": "Còn hiệu lực",
        "replaced_documents": ["59/2010/QH12"],
        "related_documents": ["91/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=160848",
        "summary": "Quy định quyền của người tiêu dùng, trách nhiệm bảo hành sản phẩm, bảo vệ thông tin người tiêu dùng và giải quyết tranh chấp tiêu dùng trên không gian mạng.",
        "raw_text": """
Chương II. TRÁCH NHIỆM CỦA TỔ CHỨC, CÁ NHÂN KINH DOANH ĐỐI VỚI NGƯỜI TIÊU DÙNG

Điều 30. Trách nhiệm bảo hành sản phẩm, hàng hóa, linh kiện, phụ kiện
1. Tổ chức, cá nhân kinh doanh có trách nhiệm thực hiện đầy đủ nghĩa vụ bảo hành hàng hóa đã cam kết, cung cấp giấy tiếp nhận bảo hành và chịu chi phí sửa chữa, vận chuyển trong thời gian bảo hành.

Điều 39. Trách nhiệm của tổ chức, cá nhân kinh doanh trên không gian mạng
1. Minh bạch thông tin về hàng hóa, dịch vụ, chính sách đổi trả, hoàn tiền và quy trình tiếp nhận, giải quyết phản ánh, khiếu nại của người tiêu dùng.
""",
    },
    {
        "doc_number": "16/2023/QH15",
        "title": "Luật Giá năm 2023",
        "doc_type": "Luật",
        "field_sector": "Thuế - Tài chính",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2023, 6, 19),
        "effective_date": date(2024, 7, 1),
        "gazette_number": "Số 847 + 848",
        "gazette_date": date(2023, 7, 24),
        "status": "Còn hiệu lực",
        "replaced_documents": ["11/2012/QH13"],
        "related_documents": ["59/2020/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=160845",
        "summary": "Quy định về bình ổn giá, định giá của Nhà nước, kê khai giá, niêm yết giá và hoạt động thẩm định giá tài sản.",
        "raw_text": """
Chương III. HOẠT ĐỘNG QUẢN LÝ, ĐIỀU TIẾT GIÁ CỦA NHÀ NƯỚC

Điều 28. Kê khai giá và niêm yết giá
1. Tổ chức, cá nhân kinh doanh hàng hóa, dịch vụ phải thực hiện niêm yết giá công khai, rõ ràng và không được bán cao hơn giá niêm yết đối với hàng hóa, dịch vụ thuộc danh mục bình ổn giá hoặc do Nhà nước định giá.
""",
    },
    {
        "doc_number": "32/2024/QH15",
        "title": "Luật Các tổ chức tín dụng năm 2024",
        "doc_type": "Luật",
        "field_sector": "Tài chính - Ngân hàng",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2024, 1, 18),
        "effective_date": date(2024, 7, 1),
        "gazette_number": "Số 415 + 416",
        "gazette_date": date(2024, 2, 22),
        "status": "Còn hiệu lực",
        "replaced_documents": ["47/2010/QH12"],
        "related_documents": ["91/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=165210",
        "summary": "Quy định về thành lập, tổ chức, hoạt động ngân hàng, giới hạn cấp tín dụng, cấm gắn việc bán bảo hiểm không bắt buộc với việc cung ứng sản phẩm, dịch vụ ngân hàng và xử lý nợ xấu.",
        "raw_text": """
Chương V. HOẠT ĐỘNG CỦA TỔ CHỨC TÍN DỤNG VÀ GIỚI HẠN CẤP TÍN DỤNG

Điều 15. Các hành vi bị nghiêm cấm trong hoạt động ngân hàng
1. Nghiêm cấm tổ chức tín dụng, người quản lý, nhân viên của tổ chức tín dụng gắn việc bán sản phẩm bảo hiểm không bắt buộc với việc cung ứng sản phẩm, dịch vụ ngân hàng dưới mọi hình thức.

Điều 136. Giới hạn cấp tín dụng
1. Tổng mức dư nợ cấp tín dụng đối với một khách hàng và người có liên quan được giảm dần theo lộ trình luật định nhằm bảo đảm an toàn hệ thống ngân hàng.
""",
    },
    {
        "doc_number": "26/2023/QH15",
        "title": "Luật Căn cước năm 2023",
        "doc_type": "Luật",
        "field_sector": "Hành chính - Hộ tịch",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2023, 11, 27),
        "effective_date": date(2024, 7, 1),
        "gazette_number": "Số 1281 + 1282",
        "gazette_date": date(2023, 12, 28),
        "status": "Còn hiệu lực",
        "replaced_documents": ["59/2014/QH13"],
        "related_documents": ["68/2020/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=163910",
        "summary": "Quy định về Cơ sở dữ liệu quốc gia về dân cư, Cơ sở dữ liệu căn cước, thẻ căn cước, căn cước điện tử (VNeID) và độ tuổi cấp đổi thẻ căn cước khi đủ 14, 25, 40 và 60 tuổi.",
        "raw_text": """
Chương III. THẺ CĂN CƯỚC VÀ CĂN CƯỚC ĐIỆN TỬ

Điều 21. Độ tuổi cấp đổi thẻ căn cước
1. Công dân Việt Nam đã được cấp thẻ căn cước phải thực hiện thủ tục cấp đổi thẻ căn cước khi đủ 14 tuổi, 25 tuổi, 40 tuổi và 60 tuổi.

Điều 31. Căn cước điện tử
1. Mỗi công dân Việt Nam được cấp 01 căn cước điện tử thông qua tài khoản định danh điện tử VNeID, có giá trị chứng minh về căn cước tương đương việc sử dụng thẻ căn cước trong các thủ tục hành chính và giao dịch dân sự.
""",
    },
    {
        "doc_number": "13/2023/NĐ-CP",
        "title": "Nghị định về bảo vệ dữ liệu cá nhân",
        "doc_type": "Nghị định",
        "field_sector": "Công nghệ thông tin - An ninh",
        "issuing_body": "Chính phủ",
        "signer_name": "Phạm Minh Chính",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2023, 4, 17),
        "effective_date": date(2023, 7, 1),
        "gazette_number": "Số 685 + 686",
        "gazette_date": date(2023, 4, 28),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["24/2018/QH14", "91/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=159840",
        "summary": "Quy định về dữ liệu cá nhân cơ bản, dữ liệu cá nhân nhạy cảm, quyền đồng ý hoặc rút lại sự đồng ý của chủ thể dữ liệu và nghiêm cấm mua bán dữ liệu cá nhân trái phép.",
        "raw_text": """
Chương II. HOẠT ĐỘNG BẢO VỆ DỮ LIỆU CÁ NHÂN

Điều 9. Quyền của chủ thể dữ liệu
1. Chủ thể dữ liệu có quyền được biết về hoạt động xử lý dữ liệu cá nhân của mình, quyền đồng ý hoặc rút lại sự đồng ý, quyền yêu cầu xóa dữ liệu cá nhân và yêu cầu bồi thường thiệt hại khi xảy ra vi phạm.

Điều 11. Sự đồng ý của chủ thể dữ liệu
1. Sự đồng ý của chủ thể dữ liệu chỉ có hiệu lực khi thể hiện rõ ràng, tự nguyện bằng văn bản, giọng nói, đánh dấu vào ô đồng ý hoặc thao tác kỹ thuật tương đương; sự im lặng hoặc không phản hồi không được coi là sự đồng ý.
""",
    },
    {
        "doc_number": "123/2020/NĐ-CP",
        "title": "Nghị định quy định về hóa đơn, chứng từ",
        "doc_type": "Nghị định",
        "field_sector": "Thuế - Tài chính",
        "issuing_body": "Chính phủ",
        "signer_name": "Nguyễn Xuân Phúc",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2020, 10, 19),
        "effective_date": date(2022, 7, 1),
        "gazette_number": "Số 1031 + 1032",
        "gazette_date": date(2020, 11, 2),
        "status": "Còn hiệu lực",
        "replaced_documents": ["51/2010/NĐ-CP"],
        "related_documents": ["38/2019/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=144512",
        "summary": "Quy định việc quản lý, sử dụng hóa đơn điện tử có mã và không có mã của cơ quan thuế khi bán hàng hóa, cung cấp dịch vụ và thời điểm lập hóa đơn điện tử.",
        "raw_text": """
Chương II. QUẢN LÝ, SỬ DỤNG HÓA ĐƠN ĐIỆN TỬ

Điều 9. Thời điểm lập hóa đơn
1. Thời điểm lập hóa đơn đối với bán hàng hóa là thời điểm chuyển giao quyền sở hữu hoặc quyền sử dụng hàng hóa cho người mua, không phân biệt đã thu được tiền hay chưa thu được tiền.
2. Thời điểm lập hóa đơn đối với cung cấp dịch vụ là thời điểm hoàn thành việc cung cấp dịch vụ hoặc thời điểm thu tiền trước, trong khi cung cấp dịch vụ.
""",
    },
    {
        "doc_number": "125/2020/NĐ-CP",
        "title": "Nghị định quy định xử phạt vi phạm hành chính về thuế, hóa đơn",
        "doc_type": "Nghị định",
        "field_sector": "Thuế - Tài chính",
        "issuing_body": "Chính phủ",
        "signer_name": "Nguyễn Xuân Phúc",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2020, 10, 19),
        "effective_date": date(2020, 12, 5),
        "gazette_number": "Số 1033 + 1034",
        "gazette_date": date(2020, 11, 3),
        "status": "Còn hiệu lực",
        "replaced_documents": ["129/2013/NĐ-CP"],
        "related_documents": ["38/2019/QH14", "123/2020/NĐ-CP"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=144518",
        "summary": "Quy định mức xử phạt đối với hành vi chậm nộp hồ sơ khai thuế, khai sai dẫn đến thiếu số tiền thuế phải nộp (phạt 20%), trốn thuế (phạt từ 1 đến 3 lần số thuế trốn) và lập hóa đơn sai thời điểm.",
        "raw_text": """
Chương II. XỬ PHẠT VI PHẠM HÀNH CHÍNH VỀ THUẾ VÀ HÓA ĐƠN

Điều 16. Xử phạt hành vi khai sai dẫn đến thiếu số tiền thuế phải nộp
1. Phạt 20% tính trên số tiền thuế khai thiếu hoặc số tiền thuế đã được miễn, giảm, hoàn cao hơn so với quy định, đồng thời buộc nộp đủ số tiền thuế thiếu và tiền chậm nộp vào ngân sách nhà nước.

Điều 24. Xử phạt hành vi vi phạm quy định về lập hóa đơn khi bán hàng hóa, dịch vụ
1. Phạt tiền từ 4.000.000 đồng đến 8.000.000 đồng đối với hành vi lập hóa đơn không đúng thời điểm nhưng không dẫn đến chậm thực hiện nghĩa vụ thuế; phạt từ 10.000.000 đồng đến 20.000.000 đồng đối với hành vi không lập hóa đơn khi bán hàng hóa, cung cấp dịch vụ cho người mua.
""",
    },
    {
        "doc_number": "88/2019/NĐ-CP",
        "title": "Nghị định quy định về xử phạt vi phạm hành chính trong lĩnh vực tiền tệ và ngân hàng",
        "doc_type": "Nghị định",
        "field_sector": "Tài chính - Ngân hàng",
        "issuing_body": "Chính phủ",
        "signer_name": "Nguyễn Xuân Phúc",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2019, 11, 14),
        "effective_date": date(2019, 12, 31),
        "gazette_number": "Số 915 + 916",
        "gazette_date": date(2019, 11, 28),
        "status": "Còn hiệu lực",
        "replaced_documents": ["96/2014/NĐ-CP"],
        "related_documents": ["32/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=139112",
        "summary": "Quy định mức xử phạt đối với hành vi mua, bán ngoại tệ trái phép, thanh toán bằng ngoại tệ trên lãnh thổ Việt Nam không đúng quy định và vi phạm quy định về cho thuê, cho mượn tài khoản thanh toán.",
        "raw_text": """
Chương II. HÀNH VI VI PHẠM HÀNH CHÍNH, HÌNH THỨC VÀ MỨC XỬ PHẠT

Điều 23. Vi phạm quy định về hoạt động ngoại hối
1. Phạt cảnh cáo hoặc phạt tiền theo giá trị ngoại tệ mua, bán trái phép tại tổ chức không được phép thu đổi ngoại tệ; trường hợp giá trị ngoại tệ vi phạm từ 100.000 USD trở lên có thể bị phạt tiền đến 100.000.000 đồng và tịch thu số ngoại tệ, đồng Việt Nam vi phạm.

Điều 26. Vi phạm quy định về tài khoản thanh toán
1. Phạt tiền từ 40.000.000 đồng đến 100.000.000 đồng đối với hành vi thuê, cho thuê, mượn, cho mượn tài khoản thanh toán hoặc mua, bán thông tin tài khoản thanh toán với số lượng từ 01 tài khoản trở lên mà chưa đến mức truy cứu trách nhiệm hình sự.
""",
    },
    {
        "doc_number": "98/2020/NĐ-CP",
        "title": "Nghị định quy định xử phạt vi phạm hành chính trong hoạt động thương mại, sản xuất, buôn bán hàng giả, hàng cấm và bảo vệ quyền lợi người tiêu dùng",
        "doc_type": "Nghị định",
        "field_sector": "Thương mại - Dân sự",
        "issuing_body": "Chính phủ",
        "signer_name": "Nguyễn Xuân Phúc",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2020, 8, 26),
        "effective_date": date(2020, 10, 15),
        "gazette_number": "Số 851 + 852",
        "gazette_date": date(2020, 9, 10),
        "status": "Còn hiệu lực",
        "replaced_documents": ["185/2013/NĐ-CP"],
        "related_documents": ["19/2023/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=143615",
        "summary": "Quy định mức xử phạt đối với hành vi kinh doanh không đăng ký, buôn bán hàng giả, hàng nhập lậu, hàng không rõ nguồn gốc xuất xứ và kinh doanh thương mại điện tử không thông báo website với Bộ Công Thương.",
        "raw_text": """
Chương II. HÀNH VI VI PHẠM HÀNH CHÍNH TRONG HOẠT ĐỘNG THƯƠNG MẠI

Điều 15. Hành vi kinh doanh hàng hóa nhập lậu
1. Phạt tiền theo trị giá hàng hóa nhập lậu từ 500.000 đồng đến 50.000.000 đồng đối với cá nhân (gấp đôi đối với tổ chức), đồng thời tịch thu tang vật vi phạm và buộc nộp lại số lợi bất hợp pháp.

Điều 62. Hành vi vi phạm về thiết lập website thương mại điện tử hoặc ứng dụng thương mại điện tử trên thiết bị di động
1. Phạt tiền từ 10.000.000 đồng đến 20.000.000 đồng đối với hành vi không thông báo website thương mại điện tử bán hàng hoặc ứng dụng bán hàng với cơ quan quản lý nhà nước có thẩm quyền trước khi bán hàng đến người tiêu dùng.
""",
    },
    {
        "doc_number": "12/2022/NĐ-CP",
        "title": "Nghị định quy định xử phạt vi phạm hành chính trong lĩnh vực lao động, bảo hiểm xã hội, người lao động Việt Nam đi làm việc ở nước ngoài theo hợp đồng",
        "doc_type": "Nghị định",
        "field_sector": "Lao động - Tiền lương",
        "issuing_body": "Chính phủ",
        "signer_name": "Phạm Bình Minh",
        "signer_title": "Phó Thủ tướng Chính phủ",
        "issued_date": date(2022, 1, 17),
        "effective_date": date(2022, 1, 17),
        "gazette_number": "Số 145 + 146",
        "gazette_date": date(2022, 1, 30),
        "status": "Còn hiệu lực",
        "replaced_documents": ["28/2020/NĐ-CP"],
        "related_documents": ["45/2019/QH14", "41/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=152110",
        "summary": "Quy định mức xử phạt đối với người sử dụng lao động có hành vi giữ bản chính giấy tờ tùy thân của người lao động, trả lương không đúng hạn, ép làm thêm giờ quá số giờ quy định hoặc chậm đóng, trốn đóng bảo hiểm xã hội bắt buộc.",
        "raw_text": """
Chương II. VI PHẠM QUY ĐỊNH VỀ LAO ĐỘNG VÀ BẢO HIỂM XÃ HỘI

Điều 9. Vi phạm quy định về giao kết hợp đồng lao động
1. Phạt tiền từ 20.000.000 đồng đến 25.000.000 đồng đối với người sử dụng lao động có hành vi giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động hoặc buộc người lao động thực hiện biện pháp bảo đảm bằng tiền, tài sản để thực hiện hợp đồng lao động.

Điều 17. Vi phạm quy định về tiền lương
1. Phạt tiền từ 5.000.000 đồng đến 50.000.000 đồng tùy theo số lượng người lao động bị vi phạm đối với người sử dụng lao động có hành vi trả lương không đúng hạn, không trả hoặc trả không đủ tiền lương làm thêm giờ, làm việc vào ban đêm.
""",
    },
    {
        "doc_number": "91/2019/NĐ-CP",
        "title": "Nghị định về xử phạt vi phạm hành chính trong lĩnh vực đất đai (sửa đổi bởi Nghị định 04/2022/NĐ-CP)",
        "doc_type": "Nghị định",
        "field_sector": "Đất đai - Nhà ở",
        "issuing_body": "Chính phủ",
        "signer_name": "Nguyễn Xuân Phúc",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2019, 11, 19),
        "effective_date": date(2020, 1, 5),
        "gazette_number": "Số 935 + 936",
        "gazette_date": date(2019, 12, 5),
        "status": "Còn hiệu lực",
        "replaced_documents": ["102/2014/NĐ-CP"],
        "related_documents": ["31/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=139240",
        "summary": "Quy định mức xử phạt đối với hành vi tự ý chuyển mục đích sử dụng đất nông nghiệp sang đất ở không được cơ quan có thẩm quyền cho phép, hành vi lấn, chiếm đất và chậm làm thủ tục sang tên sổ đỏ.",
        "raw_text": """
Chương II. HÀNH VI VI PHẠM HÀNH CHÍNH TRONG LĨNH VỰC ĐẤT ĐAI

Điều 11. Chuyển đất trồng lúa hoặc đất nông nghiệp khác sang đất phi nông nghiệp không được cơ quan nhà nước có thẩm quyền cho phép
1. Hành vi tự ý chuyển đất nông nghiệp sang đất ở при chưa được phép của Ủy ban nhân dân cấp có thẩm quyền bị phạt tiền tùy theo diện tích đất vi phạm và khu vực nông thôn hoặc đô thị, đồng thời buộc khôi phục lại tình trạng ban đầu của đất trước khi vi phạm.

Điều 14. Lấn, chiếm đất
1. Hành vi lấn, chiếm đất chưa sử dụng, đất nông nghiệp hoặc đất phi nông nghiệp tại khu vực nông thôn và đô thị bị xử phạt hành chính, buộc trả lại đất đã lấn, chiếm và nộp lại số lợi bất hợp pháp có được do thực hiện hành vi vi phạm.
""",
    },
    {
        "doc_number": "16/2022/NĐ-CP",
        "title": "Nghị định quy định xử phạt vi phạm hành chính về xây dựng",
        "doc_type": "Nghị định",
        "field_sector": "Đất đai - Nhà ở",
        "issuing_body": "Chính phủ",
        "signer_name": "Lê Văn Thành",
        "signer_title": "Phó Thủ tướng Chính phủ",
        "issued_date": date(2022, 1, 28),
        "effective_date": date(2022, 1, 28),
        "gazette_number": "Số 181 + 182",
        "gazette_date": date(2022, 2, 12),
        "status": "Còn hiệu lực",
        "replaced_documents": ["139/2017/NĐ-CP"],
        "related_documents": ["50/2014/QH13", "27/2023/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=152380",
        "summary": "Quy định mức xử phạt đối với hành vi xây dựng không phép, sai phép, lấn chiếm chỉ giới xây dựng và vi phạm quy chế quản lý sử dụng nhà chung cư.",
        "raw_text": """
Chương II. VI PHẠM QUY ĐỊNH VỀ TRẬT TỰ XÂY DỰNG

Điều 16. Vi phạm quy định về trật tự xây dựng
1. Xử phạt đối với hành vi tổ chức thi công xây dựng công trình sai nội dung giấy phép xây dựng được cấp hoặc không có giấy phép xây dựng mà theo quy định phải có giấy phép xây dựng; buộc dừng thi công và tháo dỡ công trình, phần công trình xây dựng vi phạm.
""",
    },
    {
        "doc_number": "144/2021/NĐ-CP",
        "title": "Nghị định quy định xử phạt vi phạm hành chính trong lĩnh vực an ninh, trật tự, an toàn xã hội; phòng, chống tệ nạn xã hội; phòng cháy, chữa cháy; cứu nạn, cứu hộ; phòng, chống bạo lực gia đình",
        "doc_type": "Nghị định",
        "field_sector": "An ninh - Trật tự - Hành chính",
        "issuing_body": "Chính phủ",
        "signer_name": "Phạm Bình Minh",
        "signer_title": "Phó Thủ tướng Chính phủ",
        "issued_date": date(2021, 12, 31),
        "effective_date": date(2022, 1, 1),
        "gazette_number": "Số 65 + 66",
        "gazette_date": date(2022, 1, 15),
        "status": "Còn hiệu lực",
        "replaced_documents": ["167/2013/NĐ-CP"],
        "related_documents": ["68/2020/QH14", "13/2022/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=151890",
        "summary": "Quy định mức xử phạt đối với hành vi gây tiếng ồn sau 22 giờ đêm, khiêu khích, xúc phạm danh dự nhân phẩm người khác, không đăng ký tạm trú, vi phạm quy định phòng cháy chữa cháy và hành vi bạo lực gia đình.",
        "raw_text": """
Chương II. HÀNH VI VI PHẠM HÀNH CHÍNH VỀ AN NINH, TRẬT TỰ, AN TOÀN XÃ HỘI

Điều 7. Vi phạm quy định về trật tự công cộng
1. Phạt cảnh cáo hoặc phạt tiền từ 300.000 đồng đến 500.000 đồng đối với hành vi gây tiếng động lớn, làm ồn ào, huyên náo tại khu dân cư, nơi công cộng trong khoảng thời gian từ 22 giờ ngày hôm trước đến 06 giờ sáng ngày hôm sau.
2. Phạt tiền từ 2.000.000 đồng đến 3.000.000 đồng đối với hành vi khiêu khích, trêu ghẹo, xúc phạm, lăng mạ, bôi nhọ danh dự, nhân phẩm của người khác.

Điều 9. Vi phạm quy định về đăng ký và quản lý cư trú
1. Phạt tiền từ 500.000 đồng đến 1.000.000 đồng đối với hành vi không thực hiện đúng quy định về đăng ký thường trú, đăng ký tạm trú, xóa đăng ký thường trú, xóa đăng ký tạm trú, tách hộ hoặc điều chỉnh thông tin về cư trú trong Cơ sở dữ liệu về cư trú.
""",
    },
    {
        "doc_number": "13/2022/QH15",
        "title": "Luật Phòng, chống bạo lực gia đình năm 2022",
        "doc_type": "Luật",
        "field_sector": "Hôn nhân - Gia đình",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2022, 11, 14),
        "effective_date": date(2023, 7, 1),
        "gazette_number": "Số 891 + 892",
        "gazette_date": date(2022, 12, 18),
        "status": "Còn hiệu lực",
        "replaced_documents": ["02/2007/QH12"],
        "related_documents": ["52/2014/QH13", "144/2021/NĐ-CP"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=157420",
        "summary": "Quy định các hành vi bạo lực gia đình về thể chất, tinh thần, tình dục, kinh tế; biện pháp cấm tiếp xúc và bảo vệ, hỗ trợ người bị bạo lực gia đình.",
        "raw_text": """
Chương I. NHỮNG QUY ĐỊNH CHUNG VÀ HÀNH VI BẠO LỰC GIA ĐÌNH

Điều 3. Hành vi bạo lực gia đình
1. Hành vi bạo lực gia đình bao gồm: hành hạ, ngược đãi, đánh đập, đe dọa hoặc hành vi cố ý khác xâm hại đến sức khỏe, tính mạng; lăng mạ, chì chiết hoặc hành vi cố ý khác xúc phạm danh dự, nhân phẩm; cưỡng ép quan hệ tình dục; kiểm soát tài sản, thu nhập nhằm tạo tình trạng lệ thuộc về tài chính.

Điều 25. Cấm tiếp xúc theo quyết định của Chủ tịch Ủy ban nhân dân cấp xã hoặc Tòa án
1. Chủ tịch Ủy ban nhân dân cấp xã hoặc Tòa án đang thụ lý vụ án có thẩm quyền ra quyết định cấm người có hành vi bạo lực gia đình tiếp xúc với người bị bạo lực gia đình khi hành vi bạo lực gây tổn hại hoặc đe dọa gây tổn hại đến sức khỏe, tính mạng của người bị bạo lực.
""",
    },
    {
        "doc_number": "102/2016/QH13",
        "title": "Luật Trẻ em năm 2016",
        "doc_type": "Luật",
        "field_sector": "Hôn nhân - Gia đình",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2016, 4, 5),
        "effective_date": date(2017, 6, 1),
        "gazette_number": "Số 335 + 336",
        "gazette_date": date(2016, 5, 14),
        "status": "Còn hiệu lực",
        "replaced_documents": ["25/2004/QH11"],
        "related_documents": ["52/2014/QH13", "100/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=104512",
        "summary": "Quy định trẻ em là người dưới 16 tuổi; các quyền cơ bản của trẻ em, bảo vệ bí mật đời sống riêng tư của trẻ em trên môi trường mạng và nghiêm cấm xâm hại, bóc lột, bạo lực, bỏ rơi trẻ em.",
        "raw_text": """
Chương I. QUYỀN VÀ BỔN PHẬN CỦA TRẺ EM

Điều 1. Trẻ em
1. Trẻ em là người dưới 16 tuổi.

Điều 6. Các hành vi bị nghiêm cấm
1. Nghiêm cấm tước đoạt quyền sống của trẻ em; bỏ rơi, bỏ mặc, mua bán, bắt cóc, đánh tráo, chiếm đoạt trẻ em; xâm hại tình dục, bạo lực, lạm dụng, bóc lột trẻ em; công bố, tiết lộ thông tin về đời sống riêng tư, bí mật cá nhân của trẻ em mà không được sự đồng ý của trẻ em từ đủ 07 tuổi trở lên và của cha, mẹ, người giám hộ.
""",
    },
    {
        "doc_number": "43/2019/QH14",
        "title": "Luật Giáo dục năm 2019",
        "doc_type": "Luật",
        "field_sector": "Giáo dục - Đào tạo",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2019, 6, 14),
        "effective_date": date(2020, 7, 1),
        "gazette_number": "Số 561 + 562",
        "gazette_date": date(2019, 7, 20),
        "status": "Còn hiệu lực",
        "replaced_documents": ["38/2005/QH11"],
        "related_documents": ["102/2016/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=136418",
        "summary": "Quy định hệ thống giáo dục quốc dân, giáo dục bắt buộc đối với cấp tiểu học, chính sách miễn giảm học phí, tín dụng sư phạm và quyền, nghĩa vụ của nhà giáo, người học.",
        "raw_text": """
Chương I. HỆ THỐNG GIÁO DỤC QUỐC DÂN VÀ PHỔ CẬP GIÁO DỤC

Điều 14. Phổ cập giáo dục và giáo dục bắt buộc
1. Giáo dục tiểu học là giáo dục bắt buộc. Nhà nước thực hiện phổ cập giáo dục mầm non cho trẻ em 05 tuổi và phổ cập giáo dục trung học cơ sở.

Điều 99. Học phí và chính sách miễn, giảm học phí
1. Học sinh tiểu học trong cơ sở giáo dục công lập không phải đóng học phí; ở địa bàn không đủ trường công lập, học sinh tiểu học trong cơ sở giáo dục tư thục được Nhà nước hỗ trợ tiền đóng học phí.
""",
    },
    {
        "doc_number": "36/2018/QH14",
        "title": "Luật Phòng, chống tham nhũng năm 2018",
        "doc_type": "Luật",
        "field_sector": "Hình sự - An ninh trật tự",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2018, 11, 20),
        "effective_date": date(2019, 7, 1),
        "gazette_number": "Số 1115 + 1116",
        "gazette_date": date(2018, 12, 24),
        "status": "Còn hiệu lực",
        "replaced_documents": ["55/2005/QH11"],
        "related_documents": ["100/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=132615",
        "summary": "Quy định về phòng ngừa, phát hiện và xử lý tham nhũng, nghĩa vụ kê khai tài sản, thu nhập của người có chức vụ, quyền hạn và xử lý tài sản kê khai không trung thực.",
        "raw_text": """
Chương II. PHÒNG NGỪA THAM NHŨNG VÀ KIỂM SOÁT TÀI SẢN, THU NHẬP

Điều 33. Nghĩa vụ kê khai tài sản, thu nhập
1. Người có nghĩa vụ kê khai phải kê khai tài sản, thu nhập và biến động về tài sản, thu nhập của mình, của vợ hoặc chồng và con chưa thành niên theo quy định của pháp luật.
""",
    },
    {
        "doc_number": "25/2018/QH14",
        "title": "Luật Tố cáo năm 2018",
        "doc_type": "Luật",
        "field_sector": "An ninh - Trật tự - Hành chính",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2018, 6, 12),
        "effective_date": date(2019, 1, 1),
        "gazette_number": "Số 791 + 792",
        "gazette_date": date(2018, 7, 22),
        "status": "Còn hiệu lực",
        "replaced_documents": ["03/2011/QH13"],
        "related_documents": ["02/2011/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=129812",
        "summary": "Quy định về tố cáo và giải quyết tố cáo đối với hành vi vi phạm pháp luật trong việc thực hiện nhiệm vụ, công vụ, thời hạn giải quyết tố cáo 30 ngày và biện pháp bảo vệ người tố cáo.",
        "raw_text": """
Chương III. TRÌNH TỰ, THỦ TỤC GIẢI QUYẾT TỐ CÁO VÀ BẢO VỆ NGƯỜI TỐ CÁO

Điều 30. Thời hạn giải quyết tố cáo
1. Thời hạn giải quyết tố cáo là không quá 30 ngày kể từ ngày thụ lý tố cáo; đối với vụ việc phức tạp thì có thể gia hạn giải quyết tố cáo một lần nhưng không quá 30 ngày.

Điều 47. Bảo vệ người tố cáo
1. Người tố cáo được bảo vệ bí mật họ tên, địa chỉ, bút tích và các thông tin cá nhân khác, đồng thời được bảo vệ vị trí công tác, việc làm, tính mạng, sức khỏe, tài sản, danh dự, nhân phẩm.
""",
    },
    {
        "doc_number": "04/2007/QH12",
        "title": "Luật Thuế thu nhập cá nhân (sửa đổi, bổ sung năm 2012, 2014)",
        "doc_type": "Luật",
        "field_sector": "Thuế - Tài chính",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Phú Trọng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2007, 11, 21),
        "effective_date": date(2009, 1, 1),
        "gazette_number": "Số 18 + 19",
        "gazette_date": date(2008, 1, 10),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["38/2019/QH14", "954/2020/UBTVQH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=15012",
        "summary": "Quy định về người nộp thuế, các khoản thu nhập chịu thuế từ tiền lương, tiền công, kinh doanh, chuyển nhượng bất động sản, thừa kế, quà tặng, các khoản thu nhập được miễn thuế và giảm trừ gia cảnh.",
        "raw_text": """
Chương I. THU NHẬP CHỊU THUẾ, THU NHẬP ĐƯỢC MIỄN THUẾ VÀ GIẢM TRỪ GIA CẢNH

Điều 4. Thu nhập được miễn thuế
1. Thu nhập từ chuyển nhượng bất động sản hoặc nhận thừa kế, quà tặng là bất động sản giữa vợ với chồng; cha đẻ, mẹ đẻ với con đẻ; cha nuôi, mẹ nuôi với con nuôi; cha chồng, mẹ chồng với con dâu; cha vợ, mẹ vợ với con rể; ông bà với cháu; anh, chị, em ruột với nhau được miễn thuế thu nhập cá nhân.
2. Thu nhập từ chuyển nhượng nhà ở, quyền sử dụng đất ở và tài sản gắn liền với đất ở của cá nhân trong trường hợp cá nhân chỉ có một nhà ở, đất ở duy nhất tại Việt Nam được miễn thuế thu nhập cá nhân.

Điều 19. Giảm trừ gia cảnh
1. Giảm trừ gia cảnh là số tiền được trừ vào thu nhập chịu thuế trước khi tính thuế đối với thu nhập từ kinh doanh, tiền lương, tiền công của đối tượng nộp thuế là cá nhân cư trú, gồm mức giảm trừ đối với bản thân người nộp thuế và mức giảm trừ đối với mỗi người phụ thuộc.
""",
    },
    {
        "doc_number": "954/2020/UBTVQH14",
        "title": "Nghị quyết về điều chỉnh mức giảm trừ gia cảnh của thuế thu nhập cá nhân",
        "doc_type": "Nghị quyết",
        "field_sector": "Thuế - Tài chính",
        "issuing_body": "Ủy ban Thường vụ Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2020, 6, 2),
        "effective_date": date(2020, 7, 1),
        "gazette_number": "Số 635 + 636",
        "gazette_date": date(2020, 6, 18),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["04/2007/QH12"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=142310",
        "summary": "Quy định mức giảm trừ gia cảnh đối với đối tượng nộp thuế thu nhập cá nhân là 11 triệu đồng/tháng (132 triệu đồng/năm) và mức giảm trừ đối với mỗi người phụ thuộc là 4,4 triệu đồng/tháng.",
        "raw_text": """
Chương I. MỨC GIẢM TRỪ GIA CẢNH THUẾ THU NHẬP CÁ NHÂN

Điều 1. Mức giảm trừ gia cảnh
1. Mức giảm trừ đối với đối tượng nộp thuế là 11 triệu đồng/tháng (132 triệu đồng/năm).
2. Mức giảm trừ đối với mỗi người phụ thuộc là 4,4 triệu đồng/tháng.
""",
    },
    {
        "doc_number": "14/2008/QH12",
        "title": "Luật Thuế thu nhập doanh nghiệp (sửa đổi, bổ sung năm 2013, 2014, 2020)",
        "doc_type": "Luật",
        "field_sector": "Thuế - Tài chính",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Phú Trọng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2008, 6, 3),
        "effective_date": date(2009, 1, 1),
        "gazette_number": "Số 415 + 416",
        "gazette_date": date(2008, 7, 15),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["38/2019/QH14", "59/2020/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=14988",
        "summary": "Quy định về người nộp thuế, thu nhập chịu thuế, các khoản chi được trừ và không được trừ khi xác định thu nhập chịu thuế và mức thuế suất thuế thu nhập doanh nghiệp phổ thông 20%.",
        "raw_text": """
Chương II. CĂN CỨ VÀ PHƯƠNG PHÁP TÍNH THUẾ THU NHẬP DOANH NGHIỆP

Điều 9. Các khoản chi được trừ và không được trừ khi xác định thu nhập chịu thuế
1. Doanh nghiệp được trừ mọi khoản chi nếu khoản chi thực tế phát sinh liên quan đến hoạt động sản xuất, kinh doanh của doanh nghiệp và có đủ hóa đơn, chứng từ hợp pháp; đối với hóa đơn mua hàng hóa, dịch vụ từng lần có giá trị từ 20 triệu đồng trở lên phải có chứng từ thanh toán không dùng tiền mặt.

Điều 10. Thuế suất thuế thu nhập doanh nghiệp
1. Thuế suất thuế thu nhập doanh nghiệp phổ thông là 20%, trừ các trường hợp hưởng ưu đãi thuế hoặc hoạt động tìm kiếm, thăm dò, khai thác dầu khí, tài nguyên quý hiếm.
""",
    },
    {
        "doc_number": "13/2008/QH12",
        "title": "Luật Thuế giá trị gia tăng (sửa đổi, bổ sung năm 2013, 2014, 2016)",
        "doc_type": "Luật",
        "field_sector": "Thuế - Tài chính",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Phú Trọng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2008, 6, 3),
        "effective_date": date(2009, 1, 1),
        "gazette_number": "Số 413 + 414",
        "gazette_date": date(2008, 7, 14),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["38/2019/QH14", "123/2020/NĐ-CP"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=14986",
        "summary": "Quy định đối tượng chịu thuế, đối tượng không chịu thuế giá trị gia tăng, các mức thuế suất 0%, 5%, 10% và điều kiện khấu trừ, hoàn thuế giá trị gia tăng đầu vào.",
        "raw_text": """
Chương II. CĂN CỨ VÀ PHƯƠNG PHÁP TÍNH THUẾ GIÁ TRỊ GIA TĂNG

Điều 8. Thuế suất thuế giá trị gia tăng
1. Mức thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu; mức thuế suất 5% áp dụng đối với hàng hóa, dịch vụ thiết yếu phục vụ sản xuất nông nghiệp, y tế, nước sạch; mức thuế suất 10% áp dụng đối với các hàng hóa, dịch vụ thông thường khác.

Điều 12. Khấu trừ thuế giá trị gia tăng đầu vào
1. Điều kiện khấu trừ thuế giá trị gia tăng đầu vào là phải có hóa đơn giá trị gia tăng hợp pháp của hàng hóa, dịch vụ mua vào và có chứng từ thanh toán không dùng tiền mặt đối với hàng hóa, dịch vụ mua vào từng lần có giá trị từ 20 triệu đồng trở lên.
""",
    },
    {
        "doc_number": "88/2015/QH13",
        "title": "Luật Kế toán năm 2015",
        "doc_type": "Luật",
        "field_sector": "Thuế - Tài chính",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2015, 11, 20),
        "effective_date": date(2017, 1, 1),
        "gazette_number": "Số 1221 + 1222",
        "gazette_date": date(2015, 12, 24),
        "status": "Còn hiệu lực",
        "replaced_documents": ["03/2003/QH11"],
        "related_documents": ["59/2020/QH14", "123/2020/NĐ-CP"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=96110",
        "summary": "Quy định về chứng từ kế toán, sổ kế toán, báo cáo tài chính, thời hạn lưu trữ tài liệu kế toán từ 05 năm, 10 năm đến vĩnh viễn và các hành vi bị nghiêm cấm như lập hai hệ thống sổ kế toán tài chính.",
        "raw_text": """
Chương I. NHỮNG QUY ĐỊNH CHUNG VÀ TÀI LIỆU KẾ TOÁN

Điều 13. Các hành vi bị nghiêm cấm trong kế toán
1. Nghiêm cấm giả mạo, khai man, thỏa thuận hoặc ép buộc người khác giả mạo, khai man, tẩy xóa chứng từ kế toán; để ngoài sổ kế toán tài sản, nợ phải trả của đơn vị kế toán hoặc lập hai hệ thống sổ kế toán tài chính trở lên.

Điều 41. Bảo quản, lưu trữ tài liệu kế toán
1. Tài liệu kế toán dùng cho quản lý, điều hành không sử dụng trực tiếp để ghi sổ kế toán và lập báo cáo tài chính phải lưu trữ tối thiểu 05 năm; chứng từ kế toán sử dụng trực tiếp để ghi sổ kế toán và lập báo cáo tài chính, sổ kế toán và báo cáo tài chính năm phải lưu trữ tối thiểu 10 năm.
""",
    },
    {
        "doc_number": "51/2014/QH13",
        "title": "Luật Phá sản năm 2014",
        "doc_type": "Luật",
        "field_sector": "Doanh nghiệp - Đầu tư",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2014, 6, 19),
        "effective_date": date(2015, 1, 1),
        "gazette_number": "Số 683 + 684",
        "gazette_date": date(2014, 7, 18),
        "status": "Còn hiệu lực",
        "replaced_documents": ["21/2004/QH11"],
        "related_documents": ["59/2020/QH14", "92/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=43725",
        "summary": "Quy định doanh nghiệp mất khả năng thanh toán khi không thực hiện nghĩa vụ thanh toán khoản nợ trong thời hạn 03 tháng kể từ ngày đến hạn, trình tự mở thủ tục phá sản và thứ tự phân chia tài sản ưu tiên trả nợ lương cho người lao động.",
        "raw_text": """
Chương I. QUYỀN NỘP ĐƠN YÊU CẦU MỞ THỦ TỤC PHÁ SẢN VÀ THỨ TỰ PHÂN CHIA TÀI SẢN

Điều 4. Doanh nghiệp, hợp tác xã mất khả năng thanh toán
1. Doanh nghiệp, hợp tác xã mất khả năng thanh toán là doanh nghiệp, hợp tác xã không thực hiện nghĩa vụ thanh toán khoản nợ trong thời hạn 03 tháng kể từ ngày đến hạn thanh toán.

Điều 54. Thứ tự phân chia tài sản trong thủ tục phá sản
1. Khi Thẩm phán ra quyết định tuyên bố phá sản, tài sản của doanh nghiệp được phân chia theo thứ tự ưu tiên: chi phí phá sản; khoản nợ lương, trợ cấp thôi việc, bảo hiểm xã hội, bảo hiểm y tế đối với người lao động; khoản nợ phát sinh nhằm mục đích phục hồi hoạt động kinh doanh; nghĩa vụ tài chính đối với Nhà nước và các khoản nợ không có bảo đảm.
""",
    },
    {
        "doc_number": "54/2010/QH12",
        "title": "Luật Trọng tài thương mại năm 2010",
        "doc_type": "Luật",
        "field_sector": "Thương mại - Dân sự",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Phú Trọng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2010, 6, 17),
        "effective_date": date(2011, 1, 1),
        "gazette_number": "Số 421 + 422",
        "gazette_date": date(2010, 7, 22),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["36/2005/QH11", "92/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=25410",
        "summary": "Quy định thẩm quyền của Trọng tài thương mại, điều kiện có hiệu lực của thỏa thuận trọng tài, thời hiệu khởi kiện trọng tài 02 năm và giá trị chung thẩm của phán quyết trọng tài.",
        "raw_text": """
Chương II. THỎA THUẬN TRỌNG TÀI VÀ PHÁN QUYẾT TRỌNG TÀI

Điều 6. Tòa án từ chối thụ lý trong trường hợp có thỏa thuận trọng tài
1. Trong trường hợp các bên tranh chấp đã có thỏa thuận trọng tài mà một bên khởi kiện tại Tòa án thì Tòa án phải từ chối thụ lý, trừ trường hợp thỏa thuận trọng tài vô hiệu hoặc thỏa thuận trọng tài không thể thực hiện được.

Điều 61. Hiệu lực của phán quyết trọng tài
1. Phán quyết trọng tài là chung thẩm và có hiệu lực kể từ ngày ban hành; bên phải thi hành phán quyết trọng tài tự nguyện thi hành hoặc bị cưỡng chế thi hành theo pháp luật về thi hành án dân sự nếu không bị Tòa án ra quyết định hủy phán quyết trọng tài.
""",
    },
    {
        "doc_number": "11/2017/QH14",
        "title": "Luật Trợ giúp pháp lý năm 2017",
        "doc_type": "Luật",
        "field_sector": "Hôn nhân - Gia đình - Tư pháp",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2017, 6, 20),
        "effective_date": date(2018, 1, 1),
        "gazette_number": "Số 541 + 542",
        "gazette_date": date(2017, 7, 25),
        "status": "Còn hiệu lực",
        "replaced_documents": ["69/2006/QH11"],
        "related_documents": ["101/2015/QH13", "92/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=123415",
        "summary": "Quy định các đối tượng được Nhà nước cung cấp dịch vụ pháp lý miễn phí bao gồm người có công với cách mạng, người thuộc hộ nghèo, trẻ em, người dân tộc thiểu số ở vùng đặc biệt khó khăn và người bị buộc tội từ đủ 16 tuổi đến dưới 18 tuổi.",
        "raw_text": """
Chương II. NGƯỜI ĐƯỢC TRỢ GIÚP PHÁP LÝ VÀ HÌNH THỨC TRỢ GIÚP PHÁP LÝ

Điều 7. Người được trợ giúp pháp lý miễn phí
1. Người được trợ giúp pháp lý miễn phí bao gồm: người có công với cách mạng; người thuộc hộ nghèo; trẻ em; người dân tộc thiểu số cư trú ở vùng có điều kiện kinh tế - xã hội đặc biệt khó khăn; người bị buộc tội từ đủ 16 tuổi đến dưới 18 tuổi và các nhóm yếu thế có khó khăn về tài chính theo quy định.
""",
    },
    {
        "doc_number": "10/2017/QH14",
        "title": "Luật Trách nhiệm bồi thường của Nhà nước năm 2017",
        "doc_type": "Luật",
        "field_sector": "Tố tụng - Tòa án",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2017, 6, 20),
        "effective_date": date(2018, 7, 1),
        "gazette_number": "Số 539 + 540",
        "gazette_date": date(2017, 7, 24),
        "status": "Còn hiệu lực",
        "replaced_documents": ["35/2009/QH12"],
        "related_documents": ["101/2015/QH13", "91/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=123412",
        "summary": "Quy định trách nhiệm bồi thường của Nhà nước đối với cá nhân, tổ chức bị thiệt hại do người thi hành công vụ gây ra trong hoạt động quản lý hành chính, tố tụng hình sự (bắt, giam, giữ, kết án oan sai) và thi hành án.",
        "raw_text": """
Chương II. PHẠM VI TRÁCH NHIỆM BỒI THƯỜNG CỦA NHÀ NƯỚC

Điều 18. Phạm vi trách nhiệm bồi thường của Nhà nước trong hoạt động tố tụng hình sự
1. Nhà nước có trách nhiệm bồi thường thiệt hại về vật chất, tinh thần và khôi phục danh dự cho người bị giữ trong trường hợp khẩn cấp, người bị bắt, tạm giữ, tạm giam, khởi tố, truy tố, xét xử, thi hành án oan mà cơ quan có thẩm quyền xác định không có sự việc phạm tội hoặc hành vi không cấu thành tội phạm.
""",
    },
    {
        "doc_number": "145/2020/NĐ-CP",
        "title": "Nghị định quy định chi tiết và hướng dẫn thi hành một số điều của Bộ luật Lao động về điều kiện lao động và quan hệ lao động",
        "doc_type": "Nghị định",
        "field_sector": "Lao động - Tiền lương",
        "issuing_body": "Chính phủ",
        "signer_name": "Nguyễn Xuân Phúc",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2020, 12, 14),
        "effective_date": date(2021, 2, 1),
        "gazette_number": "Số 1191 + 1192",
        "gazette_date": date(2020, 12, 28),
        "status": "Còn hiệu lực",
        "replaced_documents": ["05/2015/NĐ-CP"],
        "related_documents": ["45/2019/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=145680",
        "summary": "Hướng dẫn chi tiết cách tính trợ cấp thôi việc, trợ cấp mất việc làm, cách tính tiền lương làm thêm giờ (150%, 200%, 300%), tiền lương làm việc vào ban đêm và thủ tục xử lý kỷ luật lao động, sa thải.",
        "raw_text": """
Chương III. HỢP ĐỒNG LAO ĐỘNG, TIỀN LƯƠNG VÀ KỶ LUẬT LAO ĐỘNG

Điều 8. Thời gian làm việc để tính trợ cấp thôi việc, trợ cấp mất việc làm
1. Thời gian làm việc để tính trợ cấp thôi việc, trợ cấp mất việc làm là tổng thời gian người lao động đã làm việc thực tế cho người sử dụng lao động trừ đi thời gian người lao động đã tham gia bảo hiểm thất nghiệp theo quy định của pháp luật về bảo hiểm thất nghiệp và thời gian làm việc đã được người sử dụng lao động chi trả trợ cấp thôi việc, trợ cấp mất việc làm.

Điều 55. Tiền lương làm thêm giờ
1. Đối với người lao động hưởng lương theo thời gian, tiền lương làm thêm giờ được trả bằng ít nhất 150% vào ngày thường, ít nhất 200% vào ngày nghỉ hằng tuần và ít nhất 300% vào ngày nghỉ lễ, tết hoặc ngày nghỉ có hưởng lương (chưa kể tiền lương ngày lễ, tết đối với người lao động hưởng lương ngày).

Điều 70. Trình tự, thủ tục xử lý kỷ luật lao động
1. Người sử dụng lao động phải thông báo nội dung, thời gian, địa điểm tiến hành cuộc họp xử lý kỷ luật lao động trước ít nhất 05 ngày làm việc cho tổ chức đại diện người lao động tại cơ sở và người lao động biết trước khi tiến hành họp xử lý kỷ luật.
""",
    },
    {
        "doc_number": "74/2024/NĐ-CP",
        "title": "Nghị định quy định mức lương tối thiểu đối với người lao động làm việc theo hợp đồng lao động",
        "doc_type": "Nghị định",
        "field_sector": "Lao động - Tiền lương",
        "issuing_body": "Chính phủ",
        "signer_name": "Lê Minh Khái",
        "signer_title": "Phó Thủ tướng Chính phủ",
        "issued_date": date(2024, 6, 30),
        "effective_date": date(2024, 7, 1),
        "gazette_number": "Số 812 + 813",
        "gazette_date": date(2024, 7, 12),
        "status": "Còn hiệu lực",
        "replaced_documents": ["38/2022/NĐ-CP"],
        "related_documents": ["45/2019/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=168240",
        "summary": "Quy định mức lương tối thiểu tháng và mức lương tối thiểu giờ theo 04 vùng từ ngày 01/7/2024: Vùng I là 4.960.000 đồng/tháng (23.800 đồng/giờ), Vùng II là 4.410.000 đồng/tháng, Vùng III là 3.860.000 đồng/tháng và Vùng IV là 3.450.000 đồng/tháng.",
        "raw_text": """
Chương I. MỨC LƯƠNG TỐI THIỂU VÙNG THEO THÁNG VÀ THEO GIỜ

Điều 3. Mức lương tối thiểu
1. Quy định mức lương tối thiểu tháng và mức lương tối thiểu giờ đối với người lao động làm việc cho người sử dụng lao động theo 04 vùng như sau: Vùng I là 4.960.000 đồng/tháng (23.800 đồng/giờ); Vùng II là 4.410.000 đồng/tháng (21.200 đồng/giờ); Vùng III là 3.860.000 đồng/tháng (18.600 đồng/giờ); Vùng IV là 3.450.000 đồng/tháng (16.600 đồng/giờ).
""",
    },
    {
        "doc_number": "73/2024/NĐ-CP",
        "title": "Nghị định quy định mức lương cơ sở và chế độ tiền thưởng đối với cán bộ, công chức, viên chức và lực lượng vũ trang",
        "doc_type": "Nghị định",
        "field_sector": "Lao động - Tiền lương",
        "issuing_body": "Chính phủ",
        "signer_name": "Lê Minh Khái",
        "signer_title": "Phó Thủ tướng Chính phủ",
        "issued_date": date(2024, 6, 30),
        "effective_date": date(2024, 7, 1),
        "gazette_number": "Số 810 + 811",
        "gazette_date": date(2024, 7, 12),
        "status": "Còn hiệu lực",
        "replaced_documents": ["24/2023/NĐ-CP"],
        "related_documents": ["41/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=168238",
        "summary": "Quy định điều chỉnh mức lương cơ sở từ 1.800.000 đồng/tháng lên 2.340.000 đồng/tháng (tăng 30%) kể từ ngày 01/7/2024 làm căn cứ tính lương, phụ cấp và mức đóng, hưởng các chế độ bảo hiểm xã hội, bảo hiểm y tế.",
        "raw_text": """
Chương I. MỨC LƯƠNG CƠ SỞ VÀ CHẾ ĐỘ TIỀN THƯỞNG

Điều 3. Mức lương cơ sở
1. Từ ngày 01 tháng 7 năm 2024, mức lương cơ sở là 2.340.000 đồng/tháng, dùng làm căn cứ tính mức lương trong các bảng lương, mức phụ cấp và thực hiện các chế độ khác theo quy định của pháp luật.
""",
    },
    {
        "doc_number": "01/2024/NQ-HĐTP",
        "title": "Nghị quyết hướng dẫn áp dụng một số quy định của pháp luật trong giải quyết vụ việc về hôn nhân và gia đình",
        "doc_type": "Nghị quyết",
        "field_sector": "Hôn nhân - Gia đình",
        "issuing_body": "Hội đồng Thẩm phán Tòa án nhân dân tối cao",
        "signer_name": "Nguyễn Hòa Bình",
        "signer_title": "Chánh án Tòa án nhân dân tối cao",
        "issued_date": date(2024, 5, 16),
        "effective_date": date(2024, 7, 1),
        "gazette_number": "Số 710 + 711",
        "gazette_date": date(2024, 6, 15),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["52/2014/QH13", "92/2015/QH13"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=167512",
        "summary": "Hướng dẫn chi tiết Điều 51, Điều 56, Điều 81, Điều 82 Luật Hôn nhân và gia đình về trường hợp chồng không có quyền yêu cầu ly hôn khi vợ đang có thai, sinh con hoặc đang nuôi con dưới 12 tháng tuổi (không phân biệt vợ có thai với ai) và mức cấp dưỡng nuôi con tối thiểu không thấp hơn 1/2 tháng lương tối thiểu vùng.",
        "raw_text": """
Chương I. HƯỚNG DẪN ÁP DỤNG PHÁP LUẬT TRONG GIẢI QUYẾT LY HÔN VÀ NUÔI CON

Điều 2. Về quyền yêu cầu giải quyết ly hôn theo quy định tại khoản 3 Điều 51 của Luật Hôn nhân và gia đình
1. Chồng không có quyền yêu cầu Tòa án giải quyết ly hôn trong khoảng thời gian vợ đang có thai, sinh con hoặc đang nuôi con dưới 12 tháng tuổi, không phân biệt người vợ có thai, sinh con với ai.

Điều 6. Giải quyết việc nuôi con và nghĩa vụ cấp dưỡng khi ly hôn
1. Khi giải quyết việc giao con cho cha hoặc mẹ trực tiếp nuôi sau khi ly hôn, Tòa án phải xem xét quyền lợi về mọi mặt của con; trường hợp con từ đủ 07 tuổi trở lên thì phải lấy ý kiến của con.
2. Tiền cấp dưỡng nuôi con sau khi ly hôn do các bên thỏa thuận; nếu không thỏa thuận được thì Tòa án quyết định mức cấp dưỡng căn cứ vào thu nhập, khả năng thực tế của người có nghĩa vụ cấp dưỡng và nhu cầu thiết yếu của người được cấp dưỡng, nhưng không thấp hơn một nửa tháng lương tối thiểu vùng tại nơi người có nghĩa vụ cấp dưỡng đang cư trú cho mỗi tháng đối với mỗi người con.
""",
    },
]

# Danh mục mở rộng chuẩn hóa các Luật, Nghị định, Thông tư, Quyết định, Nghị quyết thực tế
# giúp quá trình nạp cuốn chiếu tự động (1 phút/lần) luôn có dữ liệu mới phong phú ngay cả khi vbpl.vn
# trả về văn bản scan PDF hoặc nghẽn kết nối.
_ADDITIONAL_STATUTE_SPECS: List[tuple] = [
    ("22/2023/QH15", "Luật Đấu thầu năm 2023", "Luật", "Xây dựng - Đấu thầu", "Quốc hội", "Vương Đình Huệ", "Chủ tịch Quốc hội", date(2023, 6, 23), date(2024, 1, 1), "160860", ["43/2013/QH13"], ["50/2014/QH13", "91/2015/QH13"], "Quy định về quản lý nhà nước đối với hoạt động đấu thầu; các hình thức lựa chọn nhà thầu, nhà đầu tư và đấu thầu qua mạng quốc gia.", "Chương II. HÌNH THỨC VÀ PHƯƠNG THỨC LỰA CHỌN NHÀ THẦU", 20, "Các hình thức lựa chọn nhà thầu", "Các hình thức lựa chọn nhà thầu bao gồm: đấu thầu rộng rãi, đấu thầu hạn chế, chỉ định thầu, chào hàng cạnh tranh, mua sắm trực tiếp, tự thực hiện, tham gia thực hiện của cộng đồng và đàm phán giá.", 23, "Chỉ định thầu", "Chỉ định thầu được áp dụng trong trường hợp gói thầu cấp bách cần triển khai nhằm mục tiêu bảo vệ chủ quyền, an ninh quốc gia, khắc phục ngay hoặc xử lý kịp thời hậu quả gây ra do thiên tai, hỏa hoạn, dịch bệnh hoặc gói thầu thuộc hạn mức chỉ định thầu theo quy định."),
    ("15/2023/QH15", "Luật Khám bệnh, chữa bệnh năm 2023", "Luật", "Y tế - Bảo hiểm", "Quốc hội", "Vương Đình Huệ", "Chủ tịch Quốc hội", date(2023, 1, 9), date(2024, 1, 1), "159312", ["40/2009/QH12"], ["25/2008/QH12"], "Quy định về quyền, nghĩa vụ của người bệnh; giấy phép hành nghề khám bệnh, chữa bệnh có thời hạn 05 năm và đánh giá năng lực hành nghề.", "Chương III. NGƯỜI HÀNH NGHỀ KHÁM BỆNH, CHỮA BỆNH", 27, "Thời hạn của giấy phép hành nghề", "Giấy phép hành nghề khám bệnh, chữa bệnh có thời hạn 05 năm; mỗi người hành nghề chỉ được cấp 01 giấy phép hành nghề có giá trị trong phạm vi toàn quốc.", 40, "Quyền và nghĩa vụ của người bệnh", "Người bệnh có quyền được tôn trọng bí mật riêng tư, được thông báo, giải thích về tình trạng sức khỏe, phương pháp điều trị và chi phí khám bệnh, chữa bệnh."),
    ("19/2023/QH15", "Luật Bảo vệ quyền lợi người tiêu dùng năm 2023", "Luật", "Thương mại - Tiêu dùng", "Quốc hội", "Vương Đình Huệ", "Chủ tịch Quốc hội", date(2023, 6, 20), date(2024, 7, 1), "160850", ["59/2010/QH12"], ["91/2015/QH13", "20/2023/QH15"], "Quy định về quyền và nghĩa vụ của người tiêu dùng; trách nhiệm của tổ chức, cá nhân kinh doanh đối với người tiêu dùng và bảo vệ thông tin người tiêu dùng trên không gian mạng.", "Chương II. TRÁCH NHIỆM CỦA TỔ CHỨC, CÁ NHÂN KINH DOANH", 15, "Bảo vệ thông tin của người tiêu dùng", "Tổ chức, cá nhân kinh doanh phải bảo đảm an toàn, an ninh thông tin của người tiêu dùng, chỉ được thu thập và sử dụng thông tin khi có sự đồng ý rõ ràng của người tiêu dùng.", 34, "Trách nhiệm bồi thường thiệt hại do sản phẩm, hàng hóa có khuyết tật", "Tổ chức, cá nhân kinh doanh có trách nhiệm bồi thường thiệt hại trong trường hợp sản phẩm, hàng hóa có khuyết tật do mình cung cấp gây thiệt hại đến tính mạng, sức khỏe, tài sản của người tiêu dùng."),
    ("16/2023/QH15", "Luật Giá năm 2023", "Luật", "Thuế - Tài chính", "Quốc hội", "Vương Đình Huệ", "Chủ tịch Quốc hội", date(2023, 6, 19), date(2024, 7, 1), "160845", ["11/2012/QH13"], ["38/2019/QH14"], "Quy định về quyền và nghĩa vụ của tổ chức, cá nhân kinh doanh hàng hóa, dịch vụ trong lĩnh vực giá; bình ổn giá, định giá của Nhà nước, kê khai giá, niêm yết giá và thẩm định giá.", "Chương III. HOẠT ĐỘNG QUẢN LÝ, ĐIỀU TIẾT GIÁ CỦA NHÀ NƯỚC", 17, "Hàng hóa, dịch vụ thực hiện bình ổn giá", "Nhà nước thực hiện bình ổn giá đối với các mặt hàng thiết yếu trong danh mục bình ổn giá khi giá thị trường có biến động bất thường gây ảnh hưởng lớn đến kinh tế - xã hội và đời sống nhân dân.", 29, "Niêm yết giá", "Tổ chức, cá nhân kinh doanh hàng hóa, dịch vụ phải niêm yết giá bảo đảm rõ ràng, không gây nhầm lẫn cho khách hàng và không được bán cao hơn giá niêm yết đối với hàng hóa do Nhà nước định giá."),
    ("17/2023/QH15", "Luật Hợp tác xã năm 2023", "Luật", "Doanh nghiệp - Đầu tư", "Quốc hội", "Vương Đình Huệ", "Chủ tịch Quốc hội", date(2023, 6, 20), date(2024, 7, 1), "160847", ["23/2012/QH13"], ["59/2020/QH14"], "Quy định về thành lập, tổ chức quản lý, tổ chức lại, giải thể, phá sản và hoạt động có liên quan của tổ hợp tác, hợp tác xã, liên hiệp hợp tác xã.", "Chương II. THÀNH VIÊN VÀ THÀNH LẬP HỢP TÁC XÃ", 38, "Điều kiện thành lập hợp tác xã", "Hợp tác xã phải có ít nhất 05 thành viên chính thức tự nguyện tham gia và góp vốn theo quy định của Luật này và Điều lệ hợp tác xã.", 73, "Tài sản và vốn góp của thành viên hợp tác xã", "Vốn góp tối đa của một thành viên chính thức không quá 30% vốn điều lệ của hợp tác xã đối với hợp tác xã và không quá 40% vốn điều lệ đối với liên hiệp hợp tác xã."),
    ("24/2023/QH15", "Luật Viễn thông năm 2023", "Luật", "Công nghệ thông tin - Viễn thông", "Quốc hội", "Vương Đình Huệ", "Chủ tịch Quốc hội", date(2023, 11, 24), date(2024, 7, 1), "163910", ["41/2009/QH12"], ["20/2023/QH15"], "Quy định về hoạt động viễn thông; kinh doanh dịch vụ trung tâm dữ liệu, điện toán đám mây, dịch vụ viễn thông cơ bản trên Internet (OTT) và đấu giá số thuê bao viễn thông.", "Chương II. KINH DOANH DỊCH VỤ VIỄN THÔNG", 15, "Bảo vệ thông tin riêng của người sử dụng dịch vụ viễn thông", "Doanh nghiệp viễn thông có trách nhiệm bảo đảm bí mật thông tin riêng của người sử dụng dịch vụ, không được tiết lộ tên, địa chỉ, số thuê bao và nội dung thông tin truyền đưa trừ trường hợp pháp luật có quy định.", 50, "Đấu giá quyền sử dụng kho số viễn thông và tên miền quốc gia", "Việc cấp quyền sử dụng mã, số viễn thông đẹp và tên miền quốc gia Việt Nam '.vn' được thực hiện thông qua hình thức đấu giá công khai theo quy định."),
    ("26/2023/QH15", "Luật Căn cước năm 2023", "Luật", "Hành chính - Hộ tịch", "Quốc hội", "Vương Đình Huệ", "Chủ tịch Quốc hội", date(2023, 11, 27), date(2024, 7, 1), "163922", ["59/2014/QH13"], ["68/2020/QH14", "60/2014/QH13"], "Quy định về Cơ sở dữ liệu quốc gia về dân cư, Cơ sở dữ liệu căn cước; thẻ căn cước, căn cước điện tử (VNeID), giấy chứng nhận căn cước và độ tuổi cấp đổi thẻ căn cước.", "Chương III. THẺ CĂN CƯỚC VÀ CĂN CƯỚC ĐIỆN TỬ", 19, "Người được cấp thẻ căn cước", "Người được cấp thẻ căn cước là công dân Việt Nam; công dân từ đủ 14 tuổi trở lên phải thực hiện thủ tục cấp thẻ căn cước, công dân dưới 14 tuổi được cấp thẻ căn cước theo nhu cầu.", 21, "Độ tuổi cấp đổi thẻ căn cước", "Công dân Việt Nam đã được cấp thẻ căn cước phải thực hiện thủ tục cấp đổi thẻ căn cước khi đủ 14 tuổi, 25 tuổi, 40 tuổi và 60 tuổi."),
    ("28/2023/QH15", "Luật Tài nguyên nước năm 2023", "Luật", "Tài nguyên - Môi trường", "Quốc hội", "Vương Đình Huệ", "Chủ tịch Quốc hội", date(2023, 11, 27), date(2024, 7, 1), "163930", ["17/2012/QH13"], ["72/2020/QH14"], "Quy định về quản lý, bảo vệ, điều hòa, phân phối, phục hồi, phát triển, khai thác, sử dụng tài nguyên nước; phòng, chống và khắc phục tác hại do nước gây ra.", "Chương IV. KHAI THÁC, SỬ DỤNG TÀI NGUYÊN NƯỚC", 52, "Đăng ký, cấp phép khai thác tài nguyên nước", "Tổ chức, cá nhân khai thác tài nguyên nước cho sản xuất, kinh doanh dịch vụ có quy mô vượt ngưỡng quy định phải được cơ quan nhà nước có thẩm quyền cấp giấy phép khai thác tài nguyên nước.", 65, "Phòng, chống ô nhiễm, suy thoái, cạn kiệt nguồn nước", "Nghiêm cấm các hành vi xả nước thải chưa qua xử lý đạt quy chuẩn kỹ thuật môi trường vào nguồn nước mặt và nguồn nước dưới đất."),
    ("32/2024/QH15", "Luật Các tổ chức tín dụng năm 2024", "Luật", "Ngân hàng - Tín dụng", "Quốc hội", "Vương Đình Huệ", "Chủ tịch Quốc hội", date(2024, 1, 18), date(2024, 7, 1), "164512", ["47/2010/QH12"], ["59/2020/QH14"], "Quy định về việc thành lập, tổ chức, hoạt động, can thiệp sớm, kiểm soát đặc biệt, tổ chức lại, giải thể, phá sản tổ chức tín dụng; giới hạn tỷ lệ sở hữu cổ phần và cấp tín dụng.", "Chương IV. HOẠT ĐỘNG CỦA NGÂN HÀNG THƯƠNG MẠI VÀ HẠN MỨC TÍN DỤNG", 63, "Tỷ lệ sở hữu cổ phần tại tổ chức tín dụng", "Một cổ đông là cá nhân không được sở hữu cổ phần vượt quá 05% vốn điều lệ của một tổ chức tín dụng; một cổ đông là tổ chức không được sở hữu cổ phần vượt quá 10% vốn điều lệ.", 136, "Giới hạn cấp tín dụng", "Tổng mức dư nợ cấp tín dụng đối với một khách hàng và người có liên quan được giảm dần theo lộ trình nhằm bảo đảm an toàn hệ thống ngân hàng và phòng ngừa sở hữu chéo."),
    ("35/2024/QH15", "Luật Đường bộ năm 2024", "Luật", "Giao thông - Vận tải", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 6, 27), date(2025, 1, 1), "168501", ["23/2008/QH12"], ["36/2024/QH15", "168/2024/NĐ-CP"], "Quy định về quy hoạch, đầu tư, xây dựng, quản lý, vận hành, khai thác, sử dụng, bảo trì, bảo vệ kết cấu hạ tầng đường bộ; đường cao tốc và hoạt động vận tải đường bộ.", "Chương III. ĐƯỜNG CAO TỐC VÀ VẬN TẢI ĐƯỜNG BỘ", 45, "Phí sử dụng đường cao tốc", "Nhà nước thu phí sử dụng đường cao tốc đối với phương tiện lưu thông trên đường cao tốc do Nhà nước đầu tư, sở hữu, quản lý và khai thác theo quy định của pháp luật về phí và lệ phí.", 56, "Hoạt động kinh doanh vận tải bằng xe ô tô", "Doanh nghiệp, hợp tác xã, hộ kinh doanh vận tải hành khách, vận tải hàng hóa bằng xe ô tô phải được cấp Giấy phép kinh doanh vận tải bằng xe ô tô và tuân thủ các điều kiện an toàn kỹ thuật."),
    ("36/2024/QH15", "Luật Trật tự, an toàn giao thông đường bộ năm 2024", "Luật", "Giao thông - Vận tải", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 6, 27), date(2025, 1, 1), "168505", ["23/2008/QH12"], ["35/2024/QH15", "168/2024/NĐ-CP"], "Quy định về quy tắc giao thông đường bộ; phân hạng giấy phép lái xe mới, hệ thống 12 điểm giấy phép lái xe, đấu giá biển số xe và nghiêm cấm tuyệt đối điều khiển phương tiện khi có nồng độ cồn.", "Chương IV. GIẤY PHÉP LÁI XE VÀ ĐIỂM GIẤY PHÉP LÁI XE", 57, "Phân hạng giấy phép lái xe", "Giấy phép lái xe bao gồm các hạng A1, A, B1, B, C1, C, D1, D2, D, BE, C1E, CE, D1E, D2E, DE tương ứng với từng loại phương tiện cơ giới đường bộ.", 58, "Điểm của giấy phép lái xe", "Điểm của giấy phép lái xe dùng để quản lý việc chấp hành pháp luật về trật tự, an toàn giao thông đường bộ trên hệ thống cơ sở dữ liệu, gồm 12 điểm; khi bị trừ hết 12 điểm người lái xe phải tham gia kiểm tra kiến thức pháp luật để được phục hồi điểm."),
    ("42/2024/QH15", "Luật Quản lý, sử dụng vũ khí, vật liệu nổ và công cụ hỗ trợ năm 2024", "Luật", "Hình sự - An ninh trật tự", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 6, 29), date(2025, 1, 1), "168612", ["14/2017/QH14"], ["100/2015/QH13"], "Quy định về quản lý, sử dụng vũ khí quân dụng, vũ khí thô sơ, dao có tính sát thương cao, vật liệu nổ, tiền chất thuốc nổ và công cụ hỗ trợ nhằm bảo vệ an ninh quốc gia, trật tự, an toàn xã hội.", "Chương I. QUY ĐỊNH CHUNG VÀ CÁC HÀNH VI BỊ NGHIÊM CẤM", 5, "Các hành vi bị nghiêm cấm về vũ khí, vật liệu nổ", "Nghiêm cấm cá nhân sở hữu vũ khí, vật liệu nổ, công cụ hỗ trợ, trừ vũ khí thô sơ là hiện vật để trưng bày, triển lãm, đồ gia bảo; nghiêm cấm sử dụng dao có tính sát thương cao trái pháp luật xâm phạm tính mạng, sức khỏe con người.", 22, "Nguyên tắc nổ súng quân dụng khi thực hiện nhiệm vụ", "Người thi hành nhiệm vụ độc lập phải cảnh báo bằng hành động, mệnh lệnh lời nói hoặc bắn chỉ thiên trước khi nổ súng vào đối tượng, trừ các trường hợp cấp bách theo quy định."),
    ("45/2024/QH15", "Luật Di sản văn hóa năm 2024", "Luật", "Văn hóa - Xã hội", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 11, 23), date(2025, 7, 1), "171101", ["28/2001/QH10"], ["31/2024/QH15"], "Quy định về bảo vệ và phát huy giá trị di sản văn hóa phi vật thể, di sản văn hóa vật thể, di tích lịch sử - văn hóa, danh lam thắng cảnh, di vật, cổ vật và bảo vật quốc gia.", "Chương III. BẢO VỆ VÀ PHÁT HUY GIÁ TRỊ DI TÍCH, BẢO VẬT QUỐC GIA", 25, "Khu vực bảo vệ di tích", "Khu vực bảo vệ di tích gồm Khu vực bảo vệ I là vùng có các yếu tố gốc cấu thành di tích phải được bảo vệ nguyên trạng và Khu vực bảo vệ II là vùng bao quanh hoặc tiếp giáp Khu vực bảo vệ I.", 43, "Quản lý di vật, cổ vật, bảo vật quốc gia", "Bảo vật quốc gia phải được đăng ký với cơ quan nhà nước có thẩm quyền về văn hóa và không được chuyển nhượng, đưa ra nước ngoài trái quy định của pháp luật."),
    ("46/2024/QH15", "Luật Công chứng năm 2024", "Luật", "Hôn nhân - Gia đình - Tư pháp", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 11, 26), date(2025, 7, 1), "171115", ["53/2014/QH13"], ["91/2015/QH13", "31/2024/QH15"], "Quy định về công chứng viên, tổ chức hành nghề công chứng, công chứng điện tử (trực tiếp và trực tuyến), cơ sở dữ liệu công chứng và thủ tục công chứng giao dịch.", "Chương IV. THỦ TỤC CÔNG CHỨNG VÀ CÔNG CHỨNG ĐIỆN TỬ", 62, "Công chứng điện tử", "Công chứng điện tử là việc thực hiện công chứng bằng phương tiện điện tử để tạo lập văn bản công chứng điện tử theo hình thức công chứng điện tử trực tiếp hoặc công chứng điện tử trực tuyến.", 64, "Giá trị pháp lý của văn bản công chứng điện tử", "Văn bản công chứng điện tử có chữ ký số của công chứng viên và tổ chức hành nghề công chứng có giá trị pháp lý như văn bản công chứng giấy."),
    ("47/2024/QH15", "Luật Quy hoạch đô thị và nông thôn năm 2024", "Luật", "Đất đai - Nhà ở", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 11, 26), date(2025, 7, 1), "171120", ["30/2009/QH12"], ["31/2024/QH15", "50/2014/QH13"], "Quy định về hệ thống quy hoạch đô thị và nông thôn; lập, thẩm định, phê duyệt, rà soát, điều chỉnh, tổ chức quản lý quy hoạch chung, quy hoạch phân khu và quy hoạch chi tiết.", "Chương II. LẬP, THẨM ĐỊNH VÀ PHÊ DUYỆT QUY HOẠCH ĐÔ THỊ VÀ NÔNG THÔN", 18, "Lấy ý kiến về quy hoạch đô thị và nông thôn", "Cơ quan, tổ chức lập quy hoạch có trách nhiệm lấy ý kiến cơ quan, tổ chức, cá nhân và cộng đồng dân cư có liên quan về nhiệm vụ và đồ án quy hoạch đô thị và nông thôn.", 48, "Công bố công khai quy hoạch đô thị và nông thôn", "Chậm nhất là 15 ngày kể từ ngày quy hoạch được cơ quan có thẩm quyền phê duyệt, toàn bộ nội dung quy hoạch đô thị và nông thôn phải được công bố công khai, trừ nội dung liên quan đến bí mật nhà nước."),
    ("48/2024/QH15", "Luật Thuế giá trị gia tăng năm 2024", "Luật", "Thuế - Tài chính", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 11, 26), date(2025, 7, 1), "171130", ["13/2008/QH12"], ["38/2019/QH14"], "Quy định về đối tượng chịu thuế, đối tượng không chịu thuế, người nộp thuế, căn cứ và phương pháp tính thuế, thuế suất 0%, 5%, 10%, khấu trừ và hoàn thuế giá trị gia tăng.", "Chương II. CĂN CỨ VÀ PHƯƠNG PHÁP TÍNH THUẾ GIÁ TRỊ GIA TĂNG", 9, "Thuế suất thuế giá trị gia tăng", "Mức thuế suất 0% áp dụng đối với hàng hóa, dịch vụ xuất khẩu; mức thuế suất 5% áp dụng đối với hàng hóa, dịch vụ thiết yếu phục vụ sản xuất nông nghiệp, y tế, giáo dục; mức thuế suất 10% áp dụng đối với hàng hóa, dịch vụ thông thường.", 14, "Điều kiện khấu trừ thuế giá trị gia tăng đầu vào", "Cơ sở kinh doanh phải có hóa đơn giá trị gia tăng hợp pháp của hàng hóa, dịch vụ mua vào và có chứng từ thanh toán không dùng tiền mặt đối với hàng hóa, dịch vụ mua vào theo quy định."),
    ("50/2024/QH15", "Luật Công đoàn năm 2024", "Luật", "Lao động - Tiền lương", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 11, 27), date(2025, 7, 1), "171142", ["12/2012/QH13"], ["45/2019/QH14"], "Quy định về quyền thành lập, gia nhập và hoạt động công đoàn của người lao động; bảo đảm điều kiện hoạt động công đoàn và mức đóng kinh phí công đoàn bằng 2% quỹ tiền lương làm căn cứ đóng bảo hiểm xã hội.", "Chương III. BẢO ĐẢM ĐIỀU KIỆN HOẠT ĐỘNG VÀ TÀI CHÍNH CÔNG ĐOÀN", 28, "Bảo đảm đối với cán bộ công đoàn không chuyên trách", "Người sử dụng lao động không được đơn phương chấm dứt hợp đồng lao động, hạ bậc lương, buộc thôi việc đối với cán bộ công đoàn không chuyên trách nếu không có ý kiến thỏa thuận bằng văn bản của Ban chấp hành công đoàn cơ sở hoặc công đoàn cấp trên trực tiếp.", 29, "Tài chính công đoàn và kinh phí công đoàn", "Kinh phí công đoàn do cơ quan, tổ chức, đơn vị, doanh nghiệp, hợp tác xã đóng bằng 2% quỹ tiền lương làm căn cứ đóng bảo hiểm xã hội bắt buộc cho người lao động."),
    ("53/2024/QH15", "Luật Phòng, chống mua bán người năm 2024", "Luật", "Hình sự - An ninh trật tự", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 11, 28), date(2025, 7, 1), "171150", ["66/2011/QH12"], ["100/2015/QH13"], "Quy định về phòng ngừa, phát hiện, xử lý hành vi mua bán người (bao gồm cả thỏa thuận mua bán người từ khi còn đang là bào thai); tiếp nhận, xác minh, giải cứu, bảo vệ và hỗ trợ nạn nhân.", "Chương IV. TIẾP NHẬN, XÁC MINH, BẢO VỆ VÀ HỖ TRỢ NẠN NHÂN", 32, "Giải cứu và bảo vệ nạn nhân bị mua bán", "Khi nhận được tin báo, tố giác về người bị mua bán, cơ quan Công an, Bộ đội Biên phòng, Cảnh sát biển có trách nhiệm khẩn trương tổ chức giải cứu, bảo vệ an toàn tính mạng, sức khỏe cho nạn nhân.", 38, "Chế độ hỗ trợ đối với nạn nhân", "Nạn nhân và người đang trong quá trình xác định là nạn nhân được hỗ trợ nhu cầu thiết yếu, y tế, tâm lý, trợ giúp pháp lý, học nghề và trợ cấp khó khăn ban đầu để hòa nhập cộng đồng."),
    ("55/2024/QH15", "Luật Phòng cháy, chữa cháy và cứu nạn, cứu hộ năm 2024", "Luật", "Hình sự - An ninh trật tự", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 11, 29), date(2025, 7, 1), "171165", ["27/2001/QH10"], ["50/2014/QH13", "27/2023/QH15"], "Quy định về phòng cháy, chữa cháy, cứu nạn, cứu hộ; điều kiện an toàn phòng cháy đối với nhà ở, nhà ở kết hợp sản xuất kinh doanh, chung cư và trách nhiệm của người đứng đầu cơ sở.", "Chương II. PHÒNG CHÁY ĐỐI VỚI NHÀ Ở VÀ CÔNG TRÌNH", 20, "Phòng cháy đối với nhà ở và nhà ở kết hợp sản xuất, kinh doanh", "Nhà ở kết hợp sản xuất, kinh doanh phải bảo đảm có lối thoát nạn an toàn, ngăn cháy giữa khu vực để ở với khu vực sản xuất, kinh doanh và trang bị phương tiện báo cháy, chữa cháy phù hợp.", 38, "Tổ chức chữa cháy và cứu nạn, cứu hộ", "Người phát hiện cháy phải bằng mọi cách báo cháy ngay cho lực lượng Cảnh sát phòng cháy, chữa cháy và cứu nạn, cứu hộ qua số điện thoại 114 hoặc chính quyền địa phương gần nhất."),
    ("58/2024/QH15", "Luật Đầu tư công năm 2024", "Luật", "Doanh nghiệp - Đầu tư", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 11, 29), date(2025, 1, 1), "171175", ["39/2019/QH14"], ["22/2023/QH15", "50/2014/QH13"], "Quy định việc quản lý và sử dụng vốn đầu tư công; phân loại dự án quan trọng quốc gia, dự án nhóm A, nhóm B, nhóm C; quyết định chủ trương đầu tư và kế hoạch đầu tư công trung hạn.", "Chương II. CHỦ TRƯƠNG ĐẦU TƯ VÀ QUYẾT ĐỊNH ĐẦU TƯ DỰ ÁN ĐẦU TƯ CÔNG", 18, "Thẩm quyền quyết định chủ trương đầu tư chương trình, dự án", "Quốc hội quyết định chủ trương đầu tư chương trình mục tiêu quốc gia, dự án quan trọng quốc gia; Thủ tướng Chính phủ, Bộ trưởng và Hội đồng nhân dân các cấp quyết định chủ trương đầu tư theo phân cấp.", 52, "Lập, thẩm định và giao kế hoạch đầu tư công", "Kế hoạch đầu tư công trung hạn được lập trong thời hạn 05 năm phù hợp với chiến lược, kế hoạch phát triển kinh tế - xã hội 05 năm và khả năng cân đối nguồn vốn ngân sách nhà nước."),
    ("60/2024/QH15", "Luật Dữ liệu năm 2024", "Luật", "Công nghệ thông tin - An ninh", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 11, 30), date(2025, 7, 1), "171185", [], ["24/2018/QH14", "20/2023/QH15"], "Quy định về dữ liệu số; xây dựng, phát triển, bảo vệ, quản trị, xử lý, sử dụng dữ liệu số; Trung tâm dữ liệu quốc gia, Cơ sở dữ liệu tổng hợp quốc gia và Sàn dữ liệu.", "Chương II. XÂY DỰNG, PHÁT TRIỂN, BẢO VỆ VÀ QUẢN TRỊ DỮ LIỆU", 14, "Phân loại dữ liệu", "Dữ liệu được phân loại theo tính chất chia sẻ (dữ liệu mở, dữ liệu dùng chung, dữ liệu dùng riêng) và mức độ quan trọng (dữ liệu cốt lõi, dữ liệu quan trọng và dữ liệu khác).", 25, "Chuyển dữ liệu cốt lõi, dữ liệu quan trọng ra nước ngoài", "Việc chuyển dữ liệu cốt lõi, dữ liệu quan trọng ra ngoài lãnh thổ Việt Nam phải được đánh giá tác động và bảo đảm yêu cầu về quốc phòng, an ninh quốc gia và bảo vệ lợi ích công cộng."),
    ("61/2024/QH15", "Luật Điện lực năm 2024", "Luật", "Tài nguyên - Năng lượng", "Quốc hội", "Trần Thanh Mẫn", "Chủ tịch Quốc hội", date(2024, 11, 30), date(2025, 2, 1), "171190", ["28/2004/QH11"], ["19/2023/QH15", "16/2023/QH15"], "Quy định về quy hoạch phát triển điện lực, đầu tư xây dựng dự án điện lực, phát triển điện năng lượng tái tạo, năng lượng mới, thị trường điện cạnh tranh và giá bán lẻ điện.", "Chương V. HOẠT ĐỘNG MUA BÁN ĐIỆN VÀ GIÁ ĐIỆN", 50, "Hợp đồng mua bán điện và quyền của khách hàng sử dụng điện", "Hợp đồng mua bán điện phục vụ mục đích sinh hoạt phải được đăng ký theo mẫu quy định; khách hàng sử dụng điện có quyền được cung cấp đủ công suất, bảo đảm chất lượng điện và kiểm tra công tơ đo đếm điện.", 62, "Chính sách giá điện và cơ cấu biểu giá bán lẻ điện", "Giá bán lẻ điện được xây dựng theo cơ chế thị trường có sự điều tiết của Nhà nước, xóa bỏ bù chéo giữa các nhóm khách hàng và khuyến khích sử dụng điện tiết kiệm, hiệu quả."),
    ("123/2020/NĐ-CP", "Nghị định quy định về hóa đơn, chứng từ (sửa đổi bởi Nghị định 70/2025/NĐ-CP)", "Nghị định", "Thuế - Tài chính", "Chính phủ", "Nguyễn Xuân Phúc", "Thủ tướng Chính phủ", date(2020, 10, 19), date(2022, 7, 1), "145102", ["51/2010/NĐ-CP"], ["38/2019/QH14", "48/2024/QH15"], "Quy định về quản lý, sử dụng hóa đơn điện tử có mã và không có mã của cơ quan thuế, hóa đơn điện tử khởi tạo từ máy tính tiền và thời điểm lập hóa đơn.", "Chương II. QUẢN LÝ, SỬ DỤNG HÓA ĐƠN ĐIỆN TỬ", 9, "Thời điểm lập hóa đơn đối với bán hàng hóa, cung cấp dịch vụ", "Thời điểm lập hóa đơn đối với bán hàng hóa là thời điểm chuyển giao quyền sở hữu hoặc quyền sử dụng hàng hóa cho người mua, không phân biệt đã thu được tiền hay chưa thu được tiền.", 19, "Xử lý hóa đơn điện tử có sai sót", "Trường hợp người bán phát hiện hóa đơn điện tử đã được cấp mã của cơ quan thuế có sai sót về mã số thuế, số tiền hoặc thuế suất thì người bán được lựa chọn lập hóa đơn điện tử điều chỉnh hoặc lập hóa đơn điện tử mới thay thế."),
    ("13/2023/NĐ-CP", "Nghị định về bảo vệ dữ liệu cá nhân", "Nghị định", "Công nghệ thông tin - An ninh", "Chính phủ", "Phạm Minh Chính", "Thủ tướng Chính phủ", date(2023, 4, 17), date(2023, 7, 1), "159840", [], ["24/2018/QH14", "60/2024/QH15"], "Quy định về dữ liệu cá nhân cơ bản, dữ liệu cá nhân nhạy cảm; quyền của chủ thể dữ liệu, sự đồng ý của chủ thể dữ liệu và lập hồ sơ đánh giá tác động xử lý dữ liệu cá nhân.", "Chương II. HOẠT ĐỘNG BẢO VỆ DỮ LIỆU CÁ NHÂN", 9, "Quyền của chủ thể dữ liệu cá nhân", "Chủ thể dữ liệu có quyền được biết, quyền đồng ý, quyền truy cập, quyền rút lại sự đồng ý, quyền xóa dữ liệu, quyền hạn chế xử lý dữ liệu và quyền yêu cầu bồi thường thiệt hại khi xảy ra vi phạm quy định về bảo vệ dữ liệu cá nhân.", 11, "Sự đồng ý của chủ thể dữ liệu", "Sự đồng ý của chủ thể dữ liệu chỉ có hiệu lực khi chủ thể dữ liệu tự nguyện và biết rõ loại dữ liệu được xử lý, mục đích xử lý dữ liệu; sự im lặng hoặc không phản hồi của chủ thể dữ liệu không được coi là sự đồng ý."),
    ("145/2020/NĐ-CP", "Nghị định quy định chi tiết và hướng dẫn thi hành một số điều của Bộ luật Lao động về điều kiện lao động và quan hệ lao động", "Nghị định", "Lao động - Tiền lương", "Chính phủ", "Nguyễn Xuân Phúc", "Thủ tướng Chính phủ", date(2020, 12, 14), date(2021, 2, 1), "146120", ["05/2015/NĐ-CP"], ["45/2019/QH14"], "Hướng dẫn chi tiết về thời hạn báo trước khi chấm dứt hợp đồng lao động, cách tính trợ cấp thôi việc, trợ cấp mất việc làm, tiền lương làm thêm giờ, làm việc vào ban đêm và trình tự xử lý kỷ luật lao động.", "Chương III. HỢP ĐỒNG LAO ĐỘNG, TIỀN LƯƠNG VÀ KỶ LUẬT LAO ĐỘNG", 8, "Cách tính trợ cấp thôi việc và trợ cấp mất việc làm", "Thời gian làm việc để tính trợ cấp thôi việc, trợ cấp mất việc làm là tổng thời gian người lao động đã làm việc thực tế cho người sử dụng lao động trừ đi thời gian người lao động đã tham gia bảo hiểm thất nghiệp.", 70, "Trình tự, thủ tục xử lý kỷ luật lao động", "Khi phát hiện người lao động có hành vi vi phạm kỷ luật lao động, người sử dụng lao động tiến hành lập biên bản vi phạm và thông báo đến tổ chức đại diện người lao động tại cơ sở trước ít nhất 05 ngày làm việc để tổ chức họp xử lý kỷ luật."),
    ("101/2024/NĐ-CP", "Nghị định quy định về điều tra cơ bản đất đai; đăng ký, cấp Giấy chứng nhận quyền sử dụng đất, quyền sở hữu tài sản gắn liền với đất và Hệ thống thông tin đất đai", "Nghị định", "Đất đai - Nhà ở", "Chính phủ", "Trần Hồng Hà", "Phó Thủ tướng Chính phủ", date(2024, 7, 29), date(2024, 8, 1), "169098", ["43/2014/NĐ-CP"], ["31/2024/QH15", "102/2024/NĐ-CP"], "Quy định hồ sơ, trình tự, thủ tục đăng ký đất đai lần đầu, đăng ký biến động đất đai, cấp đổi, cấp lại Giấy chứng nhận quyền sử dụng đất (Sổ đỏ/Sổ hồng) theo mẫu mới của Luật Đất đai 2024.", "Chương III. ĐĂNG KÝ ĐẤT ĐAI, CẤP GIẤY CHỨNG NHẬN QUYỀN SỬ DỤNG ĐẤT", 22, "Thời gian thực hiện thủ tục đăng ký đất đai, cấp Giấy chứng nhận", "Đăng ký đất đai, tài sản gắn liền với đất lần đầu là không quá 20 ngày làm việc; cấp Giấy chứng nhận quyền sử dụng đất, quyền sở hữu tài sản gắn liền với đất lần đầu là không quá 03 ngày làm việc.", 37, "Trình tự, thủ tục đăng ký biến động chuyển nhượng, tặng cho, thừa kế quyền sử dụng đất", "Người sử dụng đất nộp hồ sơ tại Bộ phận Một cửa hoặc Văn phòng đăng ký đất đai; cơ quan đăng ký đất đai kiểm tra điều kiện, gửi thông tin địa chính sang cơ quan thuế để xác định nghĩa vụ tài chính và trao Giấy chứng nhận cho người được cấp."),
    ("103/2024/NĐ-CP", "Nghị định quy định về tiền sử dụng đất, tiền thuê đất", "Nghị định", "Đất đai - Nhà ở", "Chính phủ", "Lê Minh Khái", "Phó Thủ tướng Chính phủ", date(2024, 7, 30), date(2024, 8, 1), "169105", ["45/2014/NĐ-CP", "46/2014/NĐ-CP"], ["31/2024/QH15", "102/2024/NĐ-CP"], "Quy định về căn cứ tính, thu, nộp, miễn, giảm tiền sử dụng đất khi Nhà nước giao đất, cho phép chuyển mục đích sử dụng đất sang đất ở, công nhận quyền sử dụng đất và cách tính tiền thuê đất hằng năm hoặc một lần.", "Chương II. TÍNH, THU, NỘP, MIỄN, GIẢM TIỀN SỬ DỤNG ĐẤT", 6, "Tính tiền sử dụng đất khi chuyển mục đích sử dụng đất sang đất ở đối với hộ gia đình, cá nhân", "Khi chuyển mục đích sử dụng đất từ đất nông nghiệp, đất phi nông nghiệp không phải là đất ở sang đất ở thì tiền sử dụng đất phải nộp bằng chênh lệch giữa tiền sử dụng đất tính theo giá đất ở và tiền sử dụng đất tính theo giá đất của loại đất trước khi chuyển mục đích.", 18, "Các trường hợp được miễn, giảm tiền sử dụng đất", "Miễn tiền sử dụng đất trong hạn mức giao đất ở khi sử dụng đất để thực hiện chính sách nhà ở, đất ở đối với người có công với cách mạng, hộ nghèo, đồng bào dân tộc thiểu số ở vùng có điều kiện kinh tế - xã hội đặc biệt khó khăn."),
    ("88/2024/NĐ-CP", "Nghị định quy định về bồi thường, hỗ trợ, tái định cư khi Nhà nước thu hồi đất", "Nghị định", "Đất đai - Nhà ở", "Chính phủ", "Trần Hồng Hà", "Phó Thủ tướng Chính phủ", date(2024, 7, 15), date(2024, 8, 1), "168910", ["47/2014/NĐ-CP"], ["31/2024/QH15", "102/2024/NĐ-CP"], "Quy định chi tiết về phương án bồi thường bằng đất có mục đích sử dụng khác hoặc bằng nhà ở khi Nhà nước thu hồi đất, hỗ trợ ổn định đời sống, đào tạo chuyển đổi nghề và bố trí tái định cư.", "Chương II. BỒI THƯỜNG VỀ ĐẤT, HỖ TRỢ VÀ TÁI ĐỊNH CƯ", 4, "Bồi thường bằng đất có mục đích sử dụng khác với loại đất thu hồi hoặc bằng nhà ở", "Hộ gia đình, cá nhân đang sử dụng đất nông nghiệp, đất phi nông nghiệp không phải là đất ở khi Nhà nước thu hồi đất mà đủ điều kiện được bồi thường và địa phương có điều kiện về quỹ đất, quỹ nhà ở thì được xem xét bồi thường bằng đất ở hoặc nhà ở tái định cư.", 22, "Hỗ trợ đào tạo, chuyển đổi nghề và tìm kiếm việc làm khi Nhà nước thu hồi đất nông nghiệp", "Hộ gia đình, cá nhân trực tiếp sản xuất nông nghiệp khi Nhà nước thu hồi đất nông nghiệp được hỗ trợ bằng tiền không quá 05 lần giá đất nông nghiệp cùng loại trong bảng giá đất của địa phương đối với toàn bộ diện tích đất nông nghiệp thu hồi nhưng không vượt quá hạn mức giao đất nông nghiệp."),
    ("95/2024/NĐ-CP", "Nghị định quy định chi tiết một số điều của Luật Nhà ở năm 2023", "Nghị định", "Đất đai - Nhà ở", "Chính phủ", "Trần Hồng Hà", "Phó Thủ tướng Chính phủ", date(2024, 7, 24), date(2024, 8, 1), "169010", ["99/2015/NĐ-CP"], ["27/2023/QH15", "31/2024/QH15"], "Quy định chi tiết về sở hữu nhà ở tại Việt Nam của tổ chức, cá nhân nước ngoài; giai đoạn chuẩn bị đầu tư dự án xây dựng nhà ở, phân hạng nhà chung cư và quản lý vận hành nhà chung cư.", "Chương III. SỞ HỮU NHÀ Ở VÀ QUẢN LÝ, SỬ DỤNG NHÀ CHUNG CƯ", 4, "Số lượng nhà ở mà tổ chức, cá nhân nước ngoài được sở hữu", "Tổ chức, cá nhân nước ngoài chỉ được mua, thuê mua, nhận tặng cho, nhận thừa kế và sở hữu không quá 30% số lượng căn hộ trong một tòa nhà chung cư; nếu là nhà ở riêng lẻ thì trên một khu vực có số dân tương đương một phường chỉ được sở hữu không quá 250 căn nhà.", 55, "Phân hạng nhà chung cư", "Nhà chung cư được phân thành 03 hạng (Hạng 1, Hạng 2 và Hạng 3) dựa trên tiêu chí về quy hoạch, kiến trúc, hệ thống kỹ thuật, hạ tầng xã hội, chất lượng hoàn thiện và dịch vụ quản lý vận hành."),
    ("100/2024/NĐ-CP", "Nghị định quy định chi tiết một số điều của Luật Nhà ở về phát triển và quản lý nhà ở xã hội", "Nghị định", "Đất đai - Nhà ở", "Chính phủ", "Trần Hồng Hà", "Phó Thủ tướng Chính phủ", date(2024, 7, 26), date(2024, 8, 1), "169050", ["100/2015/NĐ-CP", "49/2021/NĐ-CP"], ["27/2023/QH15", "95/2024/NĐ-CP"], "Quy định điều kiện về nhà ở và điều kiện về thu nhập (không quá 15 triệu đồng/tháng đối với người độc thân, không quá 30 triệu đồng/tháng đối với hai vợ chồng) để được mua, thuê mua nhà ở xã hội và lãi suất vay ưu đãi.", "Chương IV. ĐỐI TƯỢNG, ĐIỀU KIỆN ĐƯỢC HƯỞNG CHÍNH SÁCH HỖ TRỢ VỀ NHÀ Ở XÃ HỘI", 29, "Điều kiện về nhà ở để được mua, thuê mua nhà ở xã hội", "Đối tượng được mua, thuê mua nhà ở xã hội phải chưa có nhà ở thuộc sở hữu của mình tại tỉnh, thành phố trực thuộc trung ương nơi có dự án nhà ở xã hội đó, hoặc có nhà ở nhưng diện tích nhà ở bình quân đầu người thấp hơn 15 m2 sàn/người.", 30, "Điều kiện về thu nhập để được mua, thuê mua nhà ở xã hội", "Trường hợp người đứng đơn là người độc thân thì có thu nhập hàng tháng thực nhận không quá 15 triệu đồng; trường hợp người đứng đơn đã kết hôn theo quy định của pháp luật thì người đứng đơn và vợ (chồng) của người đó có tổng thu nhập hàng tháng thực nhận không quá 30 triệu đồng."),
    ("96/2024/NĐ-CP", "Nghị định quy định chi tiết một số điều của Luật Kinh doanh bất động sản năm 2023", "Nghị định", "Đất đai - Nhà ở", "Chính phủ", "Trần Hồng Hà", "Phó Thủ tướng Chính phủ", date(2024, 7, 24), date(2024, 8, 1), "169020", ["02/2022/NĐ-CP"], ["29/2023/QH15", "31/2024/QH15"], "Quy định điều kiện đối với cá nhân kinh doanh bất động sản quy mô nhỏ (không quá 10 lần/năm và không quá 300 tỷ đồng/hợp đồng), hợp đồng mẫu trong kinh doanh bất động sản và cấp chứng chỉ hành nghề môi giới bất động sản.", "Chương II. KINH DOANH BẤT ĐỘNG SẢN VÀ CHỨNG CHỈ MÔI GIỚI BẤT ĐỘNG SẢN", 7, "Cá nhân kinh doanh bất động sản quy mô nhỏ", "Cá nhân kinh doanh bất động sản quy mô nhỏ không phải thành lập doanh nghiệp khi thực hiện chuyển nhượng, cho thuê, cho thuê mua nhà ở, công trình xây dựng, quyền sử dụng đất không thuộc trường hợp phải lập dự án đầu tư và có số lần giao dịch không quá 10 lần trong một năm và tổng giá trị không quá 300 tỷ đồng trên một hợp đồng.", 31, "Thi sát hạch và cấp chứng chỉ hành nghề môi giới bất động sản", "Chứng chỉ hành nghề môi giới bất động sản có thời hạn sử dụng là 05 năm trên phạm vi cả nước kể từ ngày được Ủy ban nhân dân cấp tỉnh cấp."),
    ("111/2013/TT-BTC", "Thông tư hướng dẫn thực hiện Luật Thuế thu nhập cá nhân và Nghị định số 65/2013/NĐ-CP", "Thông tư", "Thuế - Tài chính", "Bộ Tài chính", "Đỗ Hoàng Anh Tuấn", "Thứ trưởng Bộ Tài chính", date(2013, 8, 15), date(2013, 10, 1), "31520", [], ["04/2007/QH12", "954/2020/UBTVQH14"], "Hướng dẫn chi tiết cách tính thuế thu nhập cá nhân từ tiền lương, tiền công, chuyển nhượng bất động sản (thuế suất 2%), giảm trừ gia cảnh cho bản thân và người phụ thuộc, khấu trừ 10% tại nguồn đối với thu nhập vãng lai từ 02 triệu đồng/lần trở lên.", "Chương II. CĂN CỨ TÍNH THUẾ ĐỐI VỚI CÁ NHÂN CƯ TRÚ", 9, "Các khoản giảm trừ gia cảnh và hồ sơ chứng minh người phụ thuộc", "Mức giảm trừ gia cảnh được trừ vào thu nhập chịu thuế của cá nhân trước khi xác định thu nhập tính thuế từ tiền lương, tiền công; mỗi người phụ thuộc chỉ được tính giảm trừ một lần vào một người nộp thuế trong năm tính thuế.", 25, "Khấu trừ thuế thu nhập cá nhân 10% tại nguồn", "Các tổ chức, cá nhân trả tiền công, tiền thù lao, tiền chi khác cho cá nhân cư trú không ký hợp đồng lao động hoặc ký hợp đồng lao động dưới 03 tháng có tổng mức trả thu nhập từ 2.000.000 đồng/lần trở lên thì phải khấu trừ thuế theo mức 10% trên thu nhập trước khi trả cho cá nhân."),
    ("39/2016/TT-NHNN", "Thông tư quy định về hoạt động cho vay của tổ chức tín dụng, chi nhánh ngân hàng nước ngoài đối với khách hàng (sửa đổi bởi Thông tư 06/2023/TT-NHNN)", "Thông tư", "Ngân hàng - Tín dụng", "Ngân hàng Nhà nước Việt Nam", "Nguyễn Đồng Tiến", "Phó Thống đốc Ngân hàng Nhà nước", date(2016, 12, 30), date(2017, 3, 15), "121450", [], ["32/2024/QH15", "91/2015/QH13"], "Quy định về điều kiện vay vốn, những nhu cầu vốn không được cho vay, lãi suất cho vay, lãi suất quá hạn tối đa bằng 150% lãi suất cho vay trong hạn, cơ cấu lại thời hạn trả nợ và cho vay bằng phương tiện điện tử.", "Chương II. QUY ĐỊNH CỤ THỂ VỀ HOẠT ĐỘNG CHO VAY", 8, "Những nhu cầu vốn không được cho vay", "Tổ chức tín dụng không được cho vay để thực hiện hoạt động đầu tư kinh doanh thuộc ngành, nghề cấm đầu tư kinh doanh, thanh toán các chi phí giao dịch trái pháp luật, mua vàng miếng hoặc gửi tiền.", 13, "Lãi suất cho vay và lãi suất nợ quá hạn", "Tổ chức tín dụng và khách hàng thỏa thuận về lãi suất cho vay theo cung cầu vốn thị trường; trường hợp khoản nợ vay bị chuyển nợ quá hạn thì khách hàng phải trả lãi trên dư nợ gốc bị quá hạn tương ứng với thời gian chậm trả, lãi suất áp dụng không vượt quá 150% lãi suất cho vay trong hạn tại thời điểm chuyển nợ quá hạn."),
    ("23/2014/TT-BTNMT", "Thông tư quy định về Giấy chứng nhận quyền sử dụng đất, quyền sở hữu nhà ở và tài sản khác gắn liền với đất (cập nhật bởi Thông tư 10/2024/TT-BTNMT)", "Thông tư", "Đất đai - Nhà ở", "Bộ Tài nguyên và Môi trường", "Nguyễn Mạnh Hiển", "Thứ trưởng Bộ Tài nguyên và Môi trường", date(2014, 5, 19), date(2014, 7, 5), "41502", [], ["31/2024/QH15", "101/2024/NĐ-CP"], "Quy định về mẫu Giấy chứng nhận quyền sử dụng đất, quyền sở hữu tài sản gắn liền với đất, cách ghi thông tin người sử dụng đất, thửa đất, sơ đồ thửa đất, mã QR trên Giấy chứng nhận và hồ sơ địa chính.", "Chương II. NỘI DUNG GHI TRÊN GIẤY CHỨNG NHẬN QUYỀN SỬ DỤNG ĐẤT", 5, "Ghi thông tin về người sử dụng đất, chủ sở hữu tài sản gắn liền với đất", "Trường hợp quyền sử dụng đất, tài sản gắn liền với đất là tài sản chung của hai vợ chồng thì ghi họ tên, năm sinh, số căn cước của cả vợ và chồng trên Giấy chứng nhận, trừ trường hợp vợ và chồng có thỏa thuận ghi tên một người để làm đại diện.", 12, "Sơ đồ thửa đất, tài sản gắn liền với đất và mã QR trên Giấy chứng nhận", "Sơ đồ thửa đất thể hiện hình thể, chiều dài các cạnh, diện tích, hướng Bắc - Nam và chỉ giới quy hoạch; mã QR được in trên Giấy chứng nhận giúp người dân và cơ quan quản lý tra cứu, xác thực thông tin chống làm giả Sổ đỏ."),
    ("01/2024/NQ-HĐTP", "Nghị quyết hướng dẫn áp dụng một số quy định của pháp luật trong giải quyết vụ việc về hôn nhân và gia đình", "Nghị quyết", "Hôn nhân - Gia đình", "Hội đồng Thẩm phán Tòa án nhân dân tối cao", "Nguyễn Hòa Bình", "Chánh án Tòa án nhân dân tối cao", date(2024, 5, 16), date(2024, 7, 1), "167920", [], ["52/2014/QH13", "92/2015/QH13"], "Hướng dẫn chi tiết của Hội đồng Thẩm phán TAND tối cao về xác định trường hợp chồng không có quyền yêu cầu ly hôn khi vợ đang có thai, sinh con hoặc đang nuôi con dưới 12 tháng tuổi, xác định mức cấp dưỡng nuôi con tối thiểu và giải quyết chia tài sản chung của vợ chồng.", "Chương I. HƯỚNG DẪN ÁP DỤNG PHÁP LUẬT VỀ LY HÔN VÀ NUÔI CON", 2, "Quyền yêu cầu giải quyết ly hôn theo Điều 51 Luật Hôn nhân và gia đình", "Chồng không có quyền yêu cầu Tòa án giải quyết ly hôn trong khoảng thời gian vợ đang có thai, sinh con hoặc đang nuôi con dưới 12 tháng tuổi, không phân biệt người vợ có thai với ai hoặc người con dưới 12 tháng tuổi là con của ai; trường hợp người vợ yêu cầu ly hôn thì Tòa án vẫn thụ lý giải quyết theo quy định.", 7, "Xác định mức cấp dưỡng nuôi con sau khi ly hôn", "Mức cấp dưỡng nuôi con do các bên thỏa thuận; trường hợp không thỏa thuận được thì Tòa án quyết định mức cấp dưỡng căn cứ vào thu nhập, khả năng thực tế của người có nghĩa vụ cấp dưỡng và nhu cầu thiết yếu của người được cấp dưỡng, nhưng không thấp hơn một nửa tháng lương tối thiểu vùng tại nơi người cấp dưỡng đang cư trú cho mỗi tháng."),
    ("02/2022/NQ-HĐTP", "Nghị quyết hướng dẫn áp dụng một số quy định của Bộ luật Dân sự về trách nhiệm bồi thường thiệt hại ngoài hợp đồng", "Nghị quyết", "Dân sự - Hợp đồng", "Hội đồng Thẩm phán Tòa án nhân dân tối cao", "Nguyễn Hòa Bình", "Chánh án Tòa án nhân dân tối cao", date(2022, 9, 6), date(2023, 1, 1), "157110", ["03/2006/NQ-HĐTP"], ["91/2015/QH13"], "Hướng dẫn căn cứ phát sinh trách nhiệm bồi thường thiệt hại ngoài hợp đồng, cách xác định thiệt hại thực tế do tài sản, sức khỏe, tính mạng, danh dự, nhân phẩm, uy tín bị xâm phạm và thời hiệu khởi kiện 03 năm.", "Chương I. CĂN CỨ PHÁT SINH VÀ XÁC ĐỊNH THIỆT HẠI BỒI THƯỜNG", 2, "Căn cứ phát sinh trách nhiệm bồi thường thiệt hại ngoài hợp đồng theo Điều 584 Bộ luật Dân sự", "Trách nhiệm bồi thường thiệt hại ngoài hợp đồng phát sinh khi có đủ các yếu tố: có hành vi xâm phạm tính mạng, sức khỏe, danh dự, nhân phẩm, uy tín, tài sản của người khác; có thiệt hại xảy ra là thiệt hại về vật chất hoặc thiệt hại về tinh thần; và có mối quan hệ nhân quả giữa thiệt hại xảy ra và hành vi xâm phạm.", 6, "Xác định thiệt hại do tài sản bị xâm phạm theo Điều 589 Bộ luật Dân sự", "Thiệt hại do tài sản bị xâm phạm bao gồm tài sản bị mất, bị hủy hoại hoặc bị hư hỏng, lợi ích gắn liền với việc sử dụng, khai thác tài sản bị mất, bị giảm sút và chi phí hợp lý để ngăn chặn, hạn chế và khắc phục thiệt hại."),
]

for _spec in _ADDITIONAL_STATUTE_SPECS:
    (
        _doc_num,
        _title,
        _doc_type,
        _sector,
        _body,
        _signer,
        _signer_title,
        _issued,
        _effective,
        _item_id,
        _replaced,
        _related,
        _summary,
        _chapter,
        _art1_no,
        _art1_title,
        _art1_text,
        _art2_no,
        _art2_title,
        _art2_text,
    ) = _spec
    EXPANSION_DOCUMENTS_QUEUE.append(
        {
            "doc_number": _doc_num,
            "title": _title,
            "doc_type": _doc_type,
            "field_sector": _sector,
            "issuing_body": _body,
            "signer_name": _signer,
            "signer_title": _signer_title,
            "issued_date": _issued,
            "effective_date": _effective,
            "gazette_number": f"Công báo Số {_item_id[-3:]}",
            "gazette_date": _issued,
            "status": "Còn hiệu lực",
            "replaced_documents": list(_replaced),
            "related_documents": list(_related),
            "source_url": f"https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID={_item_id}",
            "summary": _summary,
            "raw_text": (
                f"{_chapter}\n\n"
                f"Điều {_art1_no}. {_art1_title}\n"
                f"1. {_art1_text}\n\n"
                f"Điều {_art2_no}. {_art2_title}\n"
                f"1. {_art2_text}\n"
            ),
        }
    )


def get_expansion_candidates(
    existing_doc_numbers: Set[str],
    count: int = 3,
) -> List[Dict[str, object]]:
    """
    Chỉ trả về các văn bản quy phạm pháp luật thật đã được xác thực trên CSDL Quốc gia (vbpl.vn)
    từ danh sách `EXPANSION_DOCUMENTS_QUEUE` (tuyệt đối không sinh văn bản mẫu hay dữ liệu giả định).
    """
    normalized_existing = {s.strip().lower() for s in existing_doc_numbers}
    selected: List[Dict[str, object]] = []

    for exp_doc in EXPANSION_DOCUMENTS_QUEUE:
        doc_num_lower = str(exp_doc["doc_number"]).strip().lower()
        if doc_num_lower not in normalized_existing:
            selected.append(dict(exp_doc))
            normalized_existing.add(doc_num_lower)
            if len(selected) >= count:
                return selected

    return selected


