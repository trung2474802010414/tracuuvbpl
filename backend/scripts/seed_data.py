"""
Script nạp dữ liệu pháp luật mẫu thực tế vào PostgreSQL + pgvector:
1. Bộ luật Lao động 2019 (45/2019/QH14): Điều 20, 25, 26, 35, 36, 125, 127
2. Nghị định 168/2024/NĐ-CP: Điều 5, 6, 7 (Xử phạt vi phạm giao thông đường bộ & trừ điểm GPLX)
Bao gồm cả nội dung phiên bản cũ (Bộ luật Lao động 2012 & Nghị định 100/2019/NĐ-CP) để so sánh trên DiffViewer,
chạy qua parser.py để gắn thẻ dẫn chiếu chéo (.legal-ref) và BAAI/bge-m3 để sinh vector 1024 chiều.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from datetime import date
from pathlib import Path
from typing import Dict, List, Tuple

import asyncpg
from dotenv import load_dotenv

# Đảm bảo import được package `app` khi chạy `python -m scripts.seed_data` hoặc `python scripts/seed_data.py`
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import DATABASE_URL, vector_to_pg_literal
from app.embedder import get_embedder
from app.parser import ParsedClause, parse_legal_document_text

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
)
logger = logging.getLogger("smart_legal.seed")


# ==============================================================================
# 1. DỮ LIỆU BỘ LUẬT LAO ĐỘNG 2019 (45/2019/QH14)
# ==============================================================================
LABOR_CODE_2019_TEXT = """
Chương III. HỢP ĐỒNG LAO ĐỘNG

Điều 20. Loại hợp đồng lao động
1. Hợp đồng lao động phải được giao kết theo một trong các loại sau đây:
a) Hợp đồng lao động không xác định thời hạn là hợp đồng mà trong đó hai bên không xác định thời hạn, thời điểm chấm dứt hiệu lực của hợp đồng;
b) Hợp đồng lao động xác định thời hạn là hợp đồng mà trong đó hai bên xác định thời hạn, thời điểm chấm dứt hiệu lực của hợp đồng trong thời gian không quá 36 tháng kể từ thời điểm hợp đồng có hiệu lực.
2. Khi hợp đồng lao động quy định tại điểm b khoản 1 Điều này hết hạn mà người lao động vẫn tiếp tục làm việc thì thực hiện như sau:
a) Trong thời hạn 30 ngày kể từ ngày hợp đồng lao động hết hạn, hai bên phải ký kết hợp đồng lao động mới; trong thời gian chưa ký kết hợp đồng lao động mới thì quyền, nghĩa vụ và lợi ích của hai bên được thực hiện theo hợp đồng đã giao kết;
b) Nếu hết thời hạn 30 ngày kể từ ngày hợp đồng lao động hết hạn mà hai bên không ký kết hợp đồng lao động mới thì hợp đồng đã giao kết theo quy định tại khoản 1 Điều này trở thành hợp đồng lao động không xác định thời hạn;
c) Trường hợp hai bên ký kết hợp đồng lao động mới là hợp đồng lao động xác định thời hạn thì cũng chỉ được ký thêm 01 lần, sau đó nếu người lao động vẫn tiếp tục làm việc thì phải ký kết hợp đồng lao động không xác định thời hạn, trừ hợp đồng lao động đối với người được thuê làm giám đốc trong doanh nghiệp có vốn nhà nước và trường hợp quy định tại khoản 1 Điều 36 của Bộ luật này.

Điều 25. Thời gian thử việc
1. Thời gian thử việc do hai bên thỏa thuận căn cứ vào tính chất và mức độ phức tạp của công việc nhưng chỉ được thử việc một lần đối với một công việc và bảo đảm điều kiện sau đây: không quá 180 ngày đối với công việc của người quản lý doanh nghiệp theo quy định của Luật Doanh nghiệp.
2. Không quá 60 ngày đối với công việc có chức danh nghề nghiệp cần trình độ chuyên môn, kỹ thuật từ cao đẳng trở lên.
3. Không quá 30 ngày đối với công việc có chức danh nghề nghiệp cần trình độ chuyên môn, kỹ thuật trung cấp, công nhân kỹ thuật, nhân viên nghiệp vụ.
4. Không quá 06 ngày làm việc đối với công việc khác; không áp dụng thử việc đối với người lao động giao kết hợp đồng lao động có thời hạn dưới 01 tháng theo quy định tại Điều 20 của Bộ luật này.

Điều 26. Tiền lương thử việc
1. Tiền lương của người lao động trong thời gian thử việc quy định tại Điều 25 của Bộ luật này do hai bên thỏa thuận nhưng ít nhất phải bằng 85% mức lương của công việc đó.
2. Khi kết thúc thời gian thử việc theo quy định tại khoản 1, khoản 2 và khoản 3 Điều 25, người sử dụng lao động phải thông báo kết quả thử việc cho người lao động; nếu thử việc đạt yêu cầu thì người sử dụng lao động tiếp tục thực hiện hợp đồng lao động đã giao kết theo Điều 20.

Điều 35. Quyền đơn phương chấm dứt hợp đồng lao động của người lao động
1. Người lao động có quyền đơn phương chấm dứt hợp đồng lao động nhưng phải báo trước cho người sử dụng lao động như sau:
a) Ít nhất 45 ngày nếu làm việc theo hợp đồng lao động không xác định thời hạn quy định tại khoản 1 Điều 20;
b) Ít nhất 30 ngày nếu làm việc theo hợp đồng lao động xác định thời hạn có thời hạn từ 12 tháng đến 36 tháng quy định tại khoản 1 Điều 20;
c) Ít nhất 03 ngày làm việc nếu làm việc theo hợp đồng lao động xác định thời hạn có thời hạn dưới 12 tháng.
2. Người lao động có quyền đơn phương chấm dứt hợp đồng lao động không cần báo trước trong trường hợp sau đây:
a) Không được bố trí theo đúng công việc, địa điểm làm việc hoặc không được bảo đảm điều kiện làm việc theo thỏa thuận, trừ trường hợp điều chuyển tạm thời;
b) Không được trả đủ lương hoặc trả lương không đúng thời hạn theo thỏa thuận trong hợp đồng lao động hoặc tiền lương thử việc tại Điều 26;
c) Bị người sử dụng lao động ngược đãi, đánh đập hoặc có lời nói, hành vi nhục mạ, hành vi làm ảnh hưởng đến sức khỏe, nhân phẩm, danh dự; bị cưỡng bức lao động hoặc bị quấy rối tình dục tại nơi làm việc.

Điều 36. Quyền đơn phương chấm dứt hợp đồng lao động của người sử dụng lao động
1. Người sử dụng lao động có quyền đơn phương chấm dứt hợp đồng lao động trong trường hợp sau đây:
a) Người lao động thường xuyên không hoàn thành công việc theo hợp đồng lao động được xác định theo tiêu chí đánh giá mức độ hoàn thành công việc trong quy chế của người sử dụng lao động;
b) Người lao động bị ốm đau, tai nạn đã điều trị 12 tháng liên tục đối với người làm việc theo hợp đồng lao động không xác định thời hạn tại khoản 1 Điều 20 hoặc đã điều trị 06 tháng liên tục đối với người làm việc theo hợp đồng lao động xác định thời hạn từ 12 tháng đến 36 tháng mà khả năng lao động chưa hồi phục;
c) Do thiên tai, hỏa hoạn, dịch bệnh nguy hiểm, địch họa hoặc di dời, thu hẹp sản xuất, kinh doanh theo yêu cầu của cơ quan nhà nước có thẩm quyền mà người sử dụng lao động đã tìm mọi biện pháp khắc phục nhưng vẫn buộc phải giảm chỗ làm việc;
d) Người lao động tự ý bỏ việc mà không có lý do chính đáng từ 05 ngày làm việc liên tục trở lên.
2. Khi đơn phương chấm dứt hợp đồng lao động trong các trường hợp quy định tại điểm a, b, c khoản 1 Điều này, người sử dụng lao động phải báo trước cho người lao động:
a) Ít nhất 45 ngày đối với hợp đồng lao động không xác định thời hạn quy định tại Điều 20;
b) Ít nhất 30 ngày đối với hợp đồng lao động xác định thời hạn có thời hạn từ 12 tháng đến 36 tháng;
c) Ít nhất 03 ngày làm việc đối với hợp đồng lao động xác định thời hạn có thời hạn dưới 12 tháng.
3. Khi đơn phương chấm dứt hợp đồng lao động quy định tại điểm d khoản 1 Điều này thì người sử dụng lao động không phải báo trước cho người lao động.

Điều 37. Trường hợp người sử dụng lao động không được thực hiện quyền đơn phương chấm dứt hợp đồng lao động
1. Người lao động ốm đau hoặc bị tai nạn, bệnh nghề nghiệp đang điều trị, điều dưỡng theo quyết định của cơ sở khám bệnh, chữa bệnh có thẩm quyền, trừ trường hợp quy định tại điểm b khoản 1 Điều 36 của Bộ luật này.
2. Người lao động đang nghỉ hằng năm, nghỉ việc riêng và trường hợp nghỉ khác được người sử dụng lao động đồng ý.
3. Người lao động nữ mang thai; người lao động đang nghỉ thai sản hoặc nuôi con dưới 12 tháng tuổi.

Điều 38. Hủy bỏ việc đơn phương chấm dứt hợp đồng lao động
1. Mỗi bên đều có quyền hủy bỏ việc đơn phương chấm dứt hợp đồng lao động trước khi hết thời hạn báo trước nhưng phải thông báo bằng văn bản và phải được bên kia đồng ý.

Điều 39. Đơn phương chấm dứt hợp đồng lao động trái pháp luật
1. Đơn phương chấm dứt hợp đồng lao động trái pháp luật là trường hợp chấm dứt hợp đồng lao động không đúng quy định tại các điều 35, 36 và 37 của Bộ luật này.

Điều 40. Nghĩa vụ của người lao động khi đơn phương chấm dứt hợp đồng lao động trái pháp luật
1. Không được trợ cấp thôi việc và phải bồi thường cho người sử dụng lao động nửa tháng tiền lương theo hợp đồng lao động và một khoản tiền tương ứng với tiền lương theo hợp đồng lao động trong những ngày không báo trước theo quy định tại Điều 35.
2. Phải hoàn trả cho người sử dụng lao động chi phí đào tạo quy định tại Bộ luật này.

Điều 41. Nghĩa vụ của người sử dụng lao động khi đơn phương chấm dứt hợp đồng lao động trái pháp luật
1. Phải nhận người lao động trở lại làm việc theo hợp đồng lao động đã giao kết; phải trả tiền lương, đóng bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp trong những ngày người lao động không được làm việc và phải trả thêm cho người lao động một khoản tiền ít nhất bằng 02 tháng tiền lương theo hợp đồng lao động.
2. Trường hợp người lao động không muốn tiếp tục làm việc thì ngoài khoản tiền phải trả quy định tại khoản 1 Điều này, người sử dụng lao động phải trả trợ cấp thôi việc để chấm dứt hợp đồng lao động.
3. Trường hợp người sử dụng lao động không muốn nhận lại người lao động và người lao động đồng ý thì ngoài khoản tiền người sử dụng lao động phải trả theo quy định tại khoản 1 Điều này và trợ cấp thôi việc, hai bên thỏa thuận khoản tiền bồi thường thêm cho người lao động nhưng ít nhất bằng 02 tháng tiền lương theo hợp đồng lao động để chấm dứt hợp đồng lao động.
4. Trường hợp vi phạm quy định về thời hạn báo trước quy định tại khoản 2 Điều 36 của Bộ luật này thì phải trả một khoản tiền tương ứng với tiền lương theo hợp đồng lao động trong những ngày không báo trước.

Chương VI. TIỀN LƯƠNG VÀ Chương VII. THỜI GIỜ LÀM VIỆC, THỜI GIỜ NGHỈ NGƠI

Điều 90. Tiền lương
1. Tiền lương là số tiền mà người sử dụng lao động trả cho người lao động theo thỏa thuận để thực hiện công việc, bao gồm mức lương theo công việc hoặc chức danh, phụ cấp lương và các khoản bổ sung khác.
2. Mức lương theo công việc hoặc chức danh không được thấp hơn mức lương tối thiểu do Chính phủ quy định; người sử dụng lao động phải bảo đảm trả lương bình đẳng, không phân biệt giới tính đối với người lao động làm công việc có giá trị như nhau.

Điều 98. Tiền lương làm thêm giờ, làm việc vào ban đêm
1. Người lao động làm thêm giờ được trả lương tính theo đơn giá tiền lương hoặc tiền lương thực trả theo công việc đang làm như sau: vào ngày thường, ít nhất bằng 150%; vào ngày nghỉ hằng tuần, ít nhất bằng 200%; vào ngày nghỉ lễ, tết, ngày nghỉ có hưởng lương, ít nhất bằng 300% chưa kể tiền lương ngày lễ, tết, ngày nghỉ có hưởng lương đối với người lao động hưởng lương ngày.
2. Người lao động làm việc vào ban đêm thì được trả thêm ít nhất bằng 30% tiền lương tính theo đơn giá tiền lương hoặc tiền lương thực trả theo công việc của ngày làm việc bình thường.

Điều 112. Nghỉ lễ, tết
1. Người lao động được nghỉ làm việc, hưởng nguyên lương trong những ngày lễ, tết sau đây: Tết Dương lịch 01 ngày (ngày 01 tháng 01 dương lịch); Tết Âm lịch 05 ngày; Ngày Chiến thắng 01 ngày (ngày 30 tháng 4 dương lịch); Ngày Quốc tế lao động 01 ngày (ngày 01 tháng 5 dương lịch); Quốc khánh 02 ngày (ngày 02 tháng 9 dương lịch và 01 ngày liền kề trước hoặc sau); Ngày Giỗ Tổ Hùng Vương 01 ngày (ngày 10 tháng 3 âm lịch).
2. Lao động là người nước ngoài làm việc tại Việt Nam ngoài các ngày nghỉ theo quy định tại khoản 1 Điều này còn được nghỉ thêm 01 ngày Tết cổ truyền dân tộc và 01 ngày Quốc khánh của nước họ.

Điều 113. Nghỉ hằng năm (Nghỉ phép năm)
1. Người lao động làm việc đủ 12 tháng cho một người sử dụng lao động thì được nghỉ hằng năm, hưởng nguyên lương theo hợp đồng lao động như sau: 12 ngày làm việc đối với người làm công việc trong điều kiện bình thường; 14 ngày làm việc đối với người lao động chưa thành niên, lao động là người khuyết tật, người làm nghề, công việc nặng nhọc, độc hại, nguy hiểm; 16 ngày làm việc đối với người làm nghề, công việc đặc biệt nặng nhọc, độc hại, nguy hiểm.
2. Người lao động làm việc chưa đủ 12 tháng cho một người sử dụng lao động thì số ngày nghỉ hằng năm theo tỷ lệ tương ứng với số tháng làm việc; trường hợp do thôi việc, bị mất việc làm mà chưa nghỉ hằng năm hoặc chưa nghỉ hết số ngày nghỉ hằng năm thì được người sử dụng lao động thanh toán tiền lương cho những ngày chưa nghỉ.

Chương VIII. KỶ LUẬT LAO ĐỘNG VÀ TRÁCH NHIỆM VẬT CHẤT

Điều 125. Hình thức xử lý kỷ luật sa thải
1. Hình thức xử lý kỷ luật sa thải được người sử dụng lao động áp dụng trong trường hợp người lao động có hành vi trộm cắp, tham ô, đánh bạc, cố ý gây thương tích, sử dụng ma túy tại nơi làm việc.
2. Người lao động có hành vi tiết lộ bí mật kinh doanh, bí mật công nghệ, xâm phạm quyền sở hữu trí tuệ của người sử dụng lao động, có hành vi gây thiệt hại nghiêm trọng hoặc đe dọa gây thiệt hại đặc biệt nghiêm trọng về tài sản, lợi ích của người sử dụng lao động hoặc quấy rối tình dục tại nơi làm việc được quy định trong nội quy lao động.
3. Người lao động bị xử lý kỷ luật kéo dài thời hạn nâng lương hoặc cách chức mà tái phạm trong thời gian chưa xóa kỷ luật.
4. Người lao động tự ý bỏ việc 05 ngày cộng dồn trong thời hạn 30 ngày hoặc 20 ngày cộng dồn trong thời hạn 365 ngày tính từ ngày đầu tiên tự ý bỏ việc mà không có lý do chính đáng (khác với trường hợp bỏ việc 05 ngày liên tục bị đơn phương chấm dứt hợp đồng theo khoản 1 Điều 36).

Điều 127. Các hành vi bị nghiêm cấm khi xử lý kỷ luật lao động
1. Xâm phạm sức khỏe, danh dự, tính mạng, uy tín, nhân phẩm của người lao động khi xem xét xử lý kỷ luật hoặc áp dụng hình thức sa thải tại Điều 125.
2. Phạt tiền, cắt lương thay việc xử lý kỷ luật lao động hoặc khấu trừ tiền lương thử việc quy định tại Điều 26 trái pháp luật.
3. Xử lý kỷ luật lao động đối với người lao động có hành vi vi phạm không được quy định trong nội quy lao động hoặc không có thỏa thuận trong hợp đồng lao động đã giao kết theo Điều 20 hoặc pháp luật về lao động không có quy định.
"""

# Phiên bản cũ (Bộ luật Lao động 2012) cho một số Điều/Khoản tiêu biểu để so sánh trên DiffViewer
LABOR_CODE_PREVIOUS_VERSIONS: Dict[Tuple[int, int], str] = {
    (20, 1): (
        "1. Hợp đồng lao động phải được giao kết theo một trong các loại sau đây:\n"
        "a) Hợp đồng lao động không xác định thời hạn;\n"
        "b) Hợp đồng lao động xác định thời hạn từ đủ 12 tháng đến 36 tháng;\n"
        "c) Hợp đồng lao động theo mùa vụ hoặc theo một công việc nhất định có thời hạn dưới 12 tháng."
    ),
    (25, 1): (
        "1. Thời gian thử việc căn cứ vào tính chất và mức độ phức tạp của công việc nhưng chỉ được thử việc 01 lần "
        "đối với một công việc và không có quy định riêng về mức tối đa 180 ngày đối với người quản lý doanh nghiệp."
    ),
    (35, 1): (
        "1. Người lao động làm việc theo hợp đồng lao động xác định thời hạn, hợp đồng theo mùa vụ khi đơn phương "
        "chấm dứt hợp đồng lao động phải có lý do luật định (như bản thân hoặc gia đình thật sự có hoàn cảnh khó khăn) "
        "và phải báo trước ít nhất 30 ngày hoặc 03 ngày làm việc."
    ),
    (35, 2): (
        "2. Người lao động bị ngược đãi, cưỡng bức lao động hoặc không được trả lương đầy đủ đúng hạn khi đơn phương "
        "chấm dứt hợp đồng lao động vẫn phải báo trước cho người sử dụng lao động ít nhất 03 ngày làm việc."
    ),
    (36, 1): (
        "1. Người sử dụng lao động có quyền đơn phương chấm dứt hợp đồng lao động khi người lao động thường xuyên "
        "không hoàn thành công việc theo hợp đồng lao động, bị ốm đau đã điều trị 12 tháng liên tục, hoặc do thiên tai, "
        "hỏa hoạn mà buộc phải thu hẹp sản xuất."
    ),
    (125, 2): (
        "2. Người lao động có hành vi tiết lộ bí mật kinh doanh, bí mật công nghệ, xâm phạm quyền sở hữu trí tuệ "
        "của người sử dụng lao động hoặc có hành vi gây thiệt hại nghiêm trọng về tài sản, lợi ích của người sử dụng lao động "
        "(chưa quy định rõ hành vi quấy rối tình dục tại nơi làm việc là căn cứ sa thải trực tiếp)."
    ),
}


# ==============================================================================
# 2. DỮ LIỆU NGHỊ ĐỊNH 168/2024/NĐ-CP (XỬ PHẠT VI PHẠM GIAO THÔNG & TRỪ ĐIỂM GPLX)
# ==============================================================================
DECREE_168_2024_TEXT = """
Chương I. QUY ĐỊNH CHUNG VỀ XỬ PHẠT VÀ TRỪ ĐIỂM GIẤY PHÉP LÁI XE

Điều 5. Các mức trừ điểm giấy phép lái xe và nguyên tắc áp dụng
1. Giấy phép lái xe có tổng số 12 điểm trong một chu kỳ 12 tháng; tùy theo tính chất, mức độ vi phạm hành chính về trật tự, an toàn giao thông đường bộ quy định tại Điều 6 và Điều 7 của Nghị định này, người điều khiển phương tiện bị trừ 02 điểm, 04 điểm, 06 điểm hoặc 10 điểm cho một hành vi vi phạm.
2. Trường hợp người điều khiển phương tiện thực hiện nhiều hành vi vi phạm hành chính trong cùng một lần kiểm tra quy định tại khoản 2 Điều 6 hoặc khoản 3 Điều 7 thì chỉ áp dụng trừ điểm đối với hành vi vi phạm có mức trừ điểm cao nhất.
3. Khi giấy phép lái xe bị trừ hết 12 điểm do vi phạm quy định tại Điều 6 hoặc Điều 7, người có giấy phép lái xe không được điều khiển phương tiện tham gia giao thông đường bộ theo giấy phép lái xe đó và phải tham gia kiểm tra kiến thức pháp luật về trật tự, an toàn giao thông đường bộ sau thời hạn ít nhất 06 tháng để được phục hồi đủ 12 điểm.

Chương II. HÀNH VI VI PHẠM, HÌNH THỨC, MỨC XỬ PHẠT VÀ TRỪ ĐIỂM GIẤY PHÉP LÁI XE

Điều 6. Xử phạt, trừ điểm giấy phép lái xe của người điều khiển xe ô tô và các loại xe tương tự xe ô tô vi phạm quy tắc giao thông đường bộ
1. Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với người điều khiển xe ô tô dùng tay cầm và sử dụng điện thoại hoặc các thiết bị điện tử khác khi điều khiển phương tiện đang di chuyển trên đường bộ; đồng thời bị trừ 04 điểm giấy phép lái xe theo quy định tại khoản 1 Điều 5.
2. Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng đối với người điều khiển xe ô tô điều khiển xe trên đường mà trong máu hoặc hơi thở có nồng độ cồn nhưng chưa vượt quá 50 miligam/100 mililít máu hoặc chưa vượt quá 0,25 miligam/1 lít khí thở; đồng thời bị trừ 04 điểm giấy phép lái xe theo khoản 1 Điều 5 (tương ứng mức xử phạt đối với xe mô tô tại khoản 2 Điều 7).
3. Phạt tiền từ 18.000.000 đồng đến 20.000.000 đồng đối với người điều khiển xe ô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông (vượt đèn đỏ, đèn vàng) hoặc đi ngược chiều của đường một chiều, đi ngược chiều trên đường có biển “Cấm đi ngược chiều”; đồng thời bị trừ 04 điểm giấy phép lái xe theo quy định tại khoản 5 Điều này.
4. Phạt tiền từ 30.000.000 đồng đến 40.000.000 đồng đối với người điều khiển xe ô tô trên đường mà trong máu hoặc hơi thở có nồng độ cồn vượt quá 80 miligam/100 mililít máu hoặc vượt quá 0,4 miligam/1 lít khí thở, hoặc không chấp hành yêu cầu kiểm tra về nồng độ cồn của người thi hành công vụ; đồng thời bị tước quyền sử dụng giấy phép lái xe từ 22 tháng đến 24 tháng.
5. Ngoài việc bị áp dụng hình thức xử phạt tiền, người điều khiển xe ô tô thực hiện hành vi vi phạm còn bị trừ điểm giấy phép lái xe theo nguyên tắc tại Điều 5 như sau:
a) Thực hiện hành vi quy định tại khoản 1 Điều này hoặc khoản 2 Điều này hoặc khoản 3 Điều này thì bị trừ 04 điểm giấy phép lái xe;
b) Thực hiện hành vi quy định tại khoản 3 Điều này mà gây tai nạn giao thông hoặc đi ngược chiều trên đường cao tốc, lùi xe trên đường cao tốc, quay đầu xe trên đường cao tốc thì bị phạt tiền từ 30.000.000 đồng đến 40.000.000 đồng và bị trừ 10 điểm giấy phép lái xe theo khoản 1 Điều 5.
6. Phạt tiền từ 30.000.000 đồng đến 40.000.000 đồng đối với người điều khiển xe ô tô trên đường mà trong cơ thể có chất ma túy hoặc không chấp hành yêu cầu kiểm tra về chất ma túy của người thi hành công vụ; đồng thời bị tước quyền sử dụng giấy phép lái xe từ 22 tháng đến 24 tháng.

Điều 7. Xử phạt, trừ điểm giấy phép lái xe của người điều khiển xe mô tô, xe gắn máy, các loại xe tương tự xe mô tô và các loại xe tương tự xe gắn máy vi phạm quy tắc giao thông đường bộ
1. Phạt tiền từ 800.000 đồng đến 1.000.000 đồng đối với người điều khiển xe mô tô, xe gắn máy đang điều khiển xe sử dụng ô (dù), thiết bị âm thanh (trừ thiết bị trợ thính), dùng tay cầm và sử dụng điện thoại hoặc các thiết bị điện tử khác; đồng thời bị trừ 04 điểm giấy phép lái xe theo quy định tại khoản 7 Điều này.
2. Phạt tiền từ 2.000.000 đồng đến 3.000.000 đồng đối với người điều khiển xe mô tô, xe gắn máy trên đường mà trong máu hoặc hơi thở có nồng độ cồn nhưng chưa vượt quá 50 miligam/100 mililít máu hoặc chưa vượt quá 0,25 miligam/1 lít khí thở (tương ứng hành vi của xe ô tô tại khoản 2 Điều 6); đồng thời bị trừ 04 điểm giấy phép lái xe theo khoản 1 Điều 5.
3. Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với người điều khiển xe mô tô, xe gắn máy thực hiện một trong các hành vi vi phạm sau đây:
a) Không chấp hành hiệu lệnh của đèn tín hiệu giao thông (vượt đèn đỏ, đèn vàng);
b) Đi ngược chiều của đường một chiều, đi ngược chiều trên đường có biển “Cấm đi ngược chiều”, trừ trường hợp xe ưu tiên đang đi làm nhiệm vụ khẩn cấp;
c) Điều khiển xe đi vào đường cao tốc, trừ xe phục vụ việc quản lý, bảo trì đường cao tốc.
4. Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng đối với người điều khiển xe mô tô, xe gắn máy trên đường mà trong máu hoặc hơi thở có nồng độ cồn vượt quá 50 miligam đến 80 miligam/100 mililít máu hoặc vượt quá 0,25 miligam đến 0,4 miligam/1 lít khí thở; đồng thời bị trừ 10 điểm giấy phép lái xe theo khoản 7 Điều này.
5. Phạt tiền từ 8.000.000 đồng đến 10.000.000 đồng đối với người điều khiển xe mô tô, xe gắn máy trên đường mà trong máu hoặc hơi thở có nồng độ cồn vượt quá 80 miligam/100 mililít máu hoặc vượt quá 0,4 miligam/1 lít khí thở, hoặc không chấp hành yêu cầu kiểm tra về nồng độ cồn của người thi hành công vụ (tương ứng mức vi phạm nồng độ cồn kịch khung của ô tô tại khoản 4 Điều 6); đồng thời bị tước quyền sử dụng giấy phép lái xe từ 22 tháng đến 24 tháng.
6. Phạt tiền từ 10.000.000 đồng đến 14.000.000 đồng đối với người điều khiển xe mô tô, xe gắn máy thực hiện hành vi vi phạm quy định tại khoản 3 Điều này mà gây tai nạn giao thông hoặc không chấp hành hiệu lệnh hướng dẫn của người điều khiển giao thông; đồng thời bị trừ 10 điểm giấy phép lái xe theo khoản 7 Điều này.
7. Ngoài việc bị áp dụng hình thức xử phạt tiền, người điều khiển xe mô tô, xe gắn máy thực hiện hành vi vi phạm còn bị trừ điểm giấy phép lái xe theo nguyên tắc tại Điều 5 như sau:
a) Thực hiện hành vi quy định tại khoản 1 Điều này, khoản 2 Điều này hoặc khoản 3 Điều này thì bị trừ 04 điểm giấy phép lái xe;
b) Thực hiện hành vi quy định tại khoản 4 Điều này hoặc khoản 6 Điều này thì bị trừ 10 điểm giấy phép lái xe.
8. Phạt tiền từ 8.000.000 đồng đến 10.000.000 đồng đối với người điều khiển xe mô tô, xe gắn máy trên đường mà trong cơ thể có chất ma túy hoặc không chấp hành yêu cầu kiểm tra về chất ma túy của người thi hành công vụ (tương ứng hành vi sử dụng ma túy điều khiển xe ô tô tại khoản 6 Điều 6); đồng thời bị tước quyền sử dụng giấy phép lái xe từ 22 tháng đến 24 tháng.
"""

# Phiên bản cũ (Nghị định 100/2019/NĐ-CP sửa đổi bởi Nghị định 123/2021/NĐ-CP) để so sánh trên DiffViewer
DECREE_168_PREVIOUS_VERSIONS: Dict[Tuple[int, int], str] = {
    (6, 1): (
        "1. Phạt tiền từ 2.000.000 đồng đến 3.000.000 đồng đối với người điều khiển xe ô tô dùng tay sử dụng điện thoại di động "
        "khi đang điều khiển xe chạy trên đường; hình thức phạt bổ sung là tước quyền sử dụng Giấy phép lái xe từ 01 tháng đến 03 tháng "
        "(chưa áp dụng cơ chế trừ điểm giấy phép lái xe)."
    ),
    (6, 3): (
        "3. Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với người điều khiển xe ô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông "
        "(vượt đèn đỏ) hoặc đi ngược chiều của đường một chiều; đồng thời bị tước quyền sử dụng Giấy phép lái xe từ 01 tháng đến 03 tháng."
    ),
    (6, 5): (
        "5. Áp dụng hình thức xử phạt bổ sung tước quyền sử dụng Giấy phép lái xe có thời hạn từ 01 tháng đến 04 tháng đối với các hành vi "
        "vượt đèn đỏ, đi ngược chiều; phạt tiền từ 16.000.000 đồng đến 18.000.000 đồng đối với hành vi đi ngược chiều hoặc lùi xe trên đường cao tốc."
    ),
    (7, 3): (
        "3. Phạt tiền từ 800.000 đồng đến 1.000.000 đồng đối với người điều khiển xe mô tô, xe gắn máy không chấp hành hiệu lệnh của đèn tín hiệu giao thông "
        "(vượt đèn đỏ); phạt tiền từ 1.000.000 đồng đến 2.000.000 đồng đối với hành vi đi ngược chiều của đường một chiều; "
        "bị tước quyền sử dụng Giấy phép lái xe từ 01 tháng đến 03 tháng."
    ),
    (7, 4): (
        "4. Phạt tiền từ 4.000.000 đồng đến 5.000.000 đồng đối với người điều khiển xe mô tô, xe gắn máy trên đường mà trong máu hoặc hơi thở "
        "có nồng độ cồn vượt quá 50 miligam đến 80 miligam/100 mililít máu hoặc vượt quá 0,25 miligam đến 0,4 miligam/1 lít khí thở; "
        "bị tước quyền sử dụng Giấy phép lái xe từ 16 tháng đến 18 tháng."
    ),
    (7, 5): (
        "5. Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng đối với người điều khiển xe mô tô, xe gắn máy trên đường mà trong máu hoặc hơi thở "
        "có nồng độ cồn vượt quá 80 miligam/100 mililít máu hoặc vượt quá 0,4 miligam/1 lít khí thở; "
        "bị tước quyền sử dụng Giấy phép lái xe từ 22 tháng đến 24 tháng."
    ),
}


ADDITIONAL_DOCUMENTS_DATA: List[Dict[str, object]] = [
    {
        "doc_number": "31/2024/QH15",
        "title": "Luật Đất đai năm 2024",
        "doc_type": "Luật",
        "field_sector": "Đất đai - Nhà ở",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2024, 1, 18),
        "effective_date": date(2024, 8, 1),
        "gazette_number": "Số 389 + 390",
        "gazette_date": date(2024, 2, 25),
        "status": "Còn hiệu lực",
        "replaced_documents": ["45/2013/QH13"],
        "related_documents": ["102/2024/NĐ-CP", "103/2024/NĐ-CP"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Bat-dong-san/Luat-Dat-dai-2024-31-2024-QH15-523642.aspx",
        "summary": "Quy định về chế độ sở hữu đất đai, quyền hạn và trách nhiệm của Nhà nước, chế độ quản lý và sử dụng đất đai, quyền và nghĩa vụ của người sử dụng đất.",
        "raw_text": """
Chương XI. TÀI CHÍNH VỀ ĐẤT ĐAI, GIÁ ĐẤT

Điều 159. Bảng giá đất
1. Bảng giá đất được xây dựng định kỳ hằng năm theo khu vực, vị trí và được công bố công khai, áp dụng từ ngày 01 tháng 01 của năm để tính tiền sử dụng đất, tiền thuê đất, thuế sử dụng đất.
2. Ủy ban nhân dân cấp tỉnh trình Hội đồng nhân dân cùng cấp quyết định bảng giá đất hằng năm để công bố và áp dụng theo quy định tại khoản 1 Điều này và Điều 160.

Điều 160. Giá đất cụ thể
1. Giá đất cụ thể được áp dụng để tính tiền bồi thường khi Nhà nước thu hồi đất và tính tiền sử dụng đất khi giao đất có thu tiền sử dụng đất không thông qua đấu giá theo nguyên tắc thị trường quy định tại Điều 159.
2. Chủ tịch Ủy ban nhân dân cấp tỉnh hoặc cấp huyện quyết định giá đất cụ thể theo thẩm quyền giao đất, cho thuê đất.
""",
    },
    {
        "doc_number": "41/2024/QH15",
        "title": "Luật Bảo hiểm xã hội năm 2024",
        "doc_type": "Luật",
        "field_sector": "Bảo hiểm - Lao động",
        "issuing_body": "Quốc hội",
        "signer_name": "Trần Thanh Mẫn",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2024, 6, 29),
        "effective_date": date(2025, 7, 1),
        "gazette_number": "Số 865 + 866",
        "gazette_date": date(2024, 8, 5),
        "status": "Sắp có hiệu lực",
        "replaced_documents": ["58/2014/QH13"],
        "related_documents": ["45/2019/QH14"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Bao-hiem/Luat-Bao-hiem-xa-hoi-2024-41-2024-QH15-557190.aspx",
        "summary": "Quy định về quyền, trách nhiệm của người lao động và người sử dụng lao động tham gia bảo hiểm xã hội bắt buộc, tự nguyện, điều kiện hưởng lương hưu và bảo hiểm xã hội một lần.",
        "raw_text": """
Chương V. BẢO HIỂM XÃ HỘI BẮT BUỘC

Điều 64. Điều kiện hưởng lương hưu
1. Người lao động làm việc theo hợp đồng lao động tại Điều 20 của Bộ luật Lao động khi nghỉ việc có thời gian đóng bảo hiểm xã hội bắt buộc từ đủ 15 năm trở lên và đủ tuổi nghỉ hưu thì được hưởng lương hưu hằng tháng.
2. Việc giảm điều kiện số năm đóng bảo hiểm xã hội tối thiểu từ 20 năm xuống 15 năm tại khoản 1 Điều này nhằm tạo cơ hội cho người tham gia muộn vẫn được hưởng lương hưu và bảo hiểm y tế.

Điều 70. Bảo hiểm xã hội một lần
1. Người lao động đã chấm dứt tham gia bảo hiểm xã hội mà có yêu cầu thì được hưởng bảo hiểm xã hội một lần nếu thuộc trường hợp ra nước ngoài để định cư hoặc mắc bệnh hiểm nghèo.
2. Người lao động có thời gian đóng bảo hiểm xã hội trước ngày 01 tháng 7 năm 2025, sau 12 tháng không thuộc diện tham gia bắt buộc và có thời gian đóng chưa đủ 20 năm thì vẫn được giải quyết hưởng bảo hiểm xã hội một lần theo nguyện vọng.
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
        "gazette_number": "Số 1185 + 1186",
        "gazette_date": date(2020, 12, 28),
        "status": "Còn hiệu lực",
        "replaced_documents": ["05/2015/NĐ-CP"],
        "related_documents": ["45/2019/QH14", "10/2020/TT-BLĐTBXH"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Lao-dong-Tien-luong/Nghi-dinh-145-2020-ND-CP-huong-dan-Bo-luat-Lao-dong-ve-dieu-kien-lao-dong-459400.aspx",
        "summary": "Hướng dẫn chi tiết về thời hạn báo trước khi chấm dứt hợp đồng lao động, trình tự xử lý kỷ luật lao động, thời giờ làm việc và tiền lương làm thêm giờ.",
        "raw_text": """
Chương III. HỢP ĐỒNG LAO ĐỘNG VÀ KỶ LUẬT LAO ĐỘNG

Điều 7. Ngành, nghề, công việc đặc thù và thời hạn báo trước khi đơn phương chấm dứt hợp đồng lao động
1. Công việc đặc thù bao gồm thành viên tổ lái tàu bay, nhân viên bảo dưỡng tàu bay, thuyền viên làm việc trên tàu biển Việt Nam hoạt động ở nước ngoài.
2. Khi người lao động làm ngành, nghề, công việc tại khoản 1 Điều này đơn phương chấm dứt hợp đồng lao động theo Điều 35 của Bộ luật Lao động hoặc người sử dụng lao động đơn phương chấm dứt theo Điều 36 của Bộ luật Lao động thì phải báo trước ít nhất 120 ngày đối với hợp đồng không xác định thời hạn.

Điều 70. Trình tự, thủ tục xử lý kỷ luật lao động
1. Khi phát hiện người lao động có hành vi vi phạm kỷ luật lao động tại thời điểm xảy ra vi phạm theo Điều 125 của Bộ luật Lao động, người sử dụng lao động tiến hành lập biên bản vi phạm và thông báo đến tổ chức đại diện người lao động tại cơ sở.
2. Trong thời hiệu xử lý kỷ luật, người sử dụng lao động tổ chức cuộc họp xử lý kỷ luật lao động; quyết định xử lý kỷ luật phải được ban hành và gửi đến các thành phần tham dự, bảo đảm không vi phạm các hành vi bị cấm tại Điều 127 của Bộ luật Lao động.
""",
    },
    {
        "doc_number": "10/2020/TT-BLĐTBXH",
        "title": "Thông tư quy định chi tiết và hướng dẫn thi hành một số điều của Bộ luật Lao động về nội dung của hợp đồng lao động",
        "doc_type": "Thông tư",
        "field_sector": "Lao động - Tiền lương",
        "issuing_body": "Bộ Lao động - Thương binh và Xã hội",
        "signer_name": "Lê Văn Thanh",
        "signer_title": "Thứ trưởng Bộ LĐ-TB&XH",
        "issued_date": date(2020, 11, 12),
        "effective_date": date(2021, 1, 1),
        "gazette_number": "Số 1141 + 1142",
        "gazette_date": date(2020, 12, 10),
        "status": "Còn hiệu lực",
        "replaced_documents": ["47/2015/TT-BLĐTBXH"],
        "related_documents": ["45/2019/QH14", "145/2020/NĐ-CP"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Lao-dong-Tien-luong/Thong-tu-10-2020-TT-BLDTBXH-huong-dan-Bo-luat-Lao-dong-ve-noi-dung-cua-hop-dong-lao-dong-458210.aspx",
        "summary": "Quy định chi tiết các nội dung chủ yếu phải có trong hợp đồng lao động, chế độ nâng bậc, nâng lương và thỏa thuận bảo vệ bí mật kinh doanh.",
        "raw_text": """
Chương I. NỘI DUNG CỦA HỢP ĐỒNG LAO ĐỘNG

Điều 3. Nội dung chủ yếu của hợp đồng lao động
1. Thông tin về công việc, địa điểm làm việc, thời hạn của hợp đồng lao động giao kết theo Điều 20 của Bộ luật Lao động và mức lương theo công việc hoặc chức danh, hình thức trả lương, kỳ hạn trả lương, phụ cấp lương.
2. Chế độ nâng bậc, nâng lương, thời giờ làm việc, thời giờ nghỉ ngơi, trang bị bảo hộ lao động và bảo hiểm xã hội, bảo hiểm y tế, bảo hiểm thất nghiệp.

Điều 4. Bảo vệ bí mật kinh doanh, bí mật công nghệ
1. Khi người lao động làm việc có liên quan trực tiếp đến bí mật kinh doanh, bí mật công nghệ, người sử dụng lao động có quyền thỏa thuận bằng văn bản với người lao động về nội dung, thời hạn bảo vệ bí mật và quyền lợi, việc bồi thường trong trường hợp vi phạm.
2. Trường hợp phát hiện người lao động vi phạm thỏa thuận bảo vệ bí mật kinh doanh thì người sử dụng lao động có quyền yêu cầu bồi thường và xem xét xử lý kỷ luật sa thải theo khoản 2 Điều 125 của Bộ luật Lao động.
""",
    },
    {
        "doc_number": "73/2024/TT-BCA",
        "title": "Thông tư quy định công tác tuần tra, kiểm soát, xử lý vi phạm pháp luật về trật tự, an toàn giao thông đường bộ của Cảnh sát giao thông",
        "doc_type": "Thông tư",
        "field_sector": "Giao thông - Vận tải",
        "issuing_body": "Bộ Công an",
        "signer_name": "Lương Tam Quang",
        "signer_title": "Bộ trưởng Bộ Công an",
        "issued_date": date(2024, 11, 15),
        "effective_date": date(2025, 1, 1),
        "gazette_number": "Số 1250 + 1251",
        "gazette_date": date(2024, 12, 1),
        "status": "Còn hiệu lực",
        "replaced_documents": ["32/2023/TT-BCA"],
        "related_documents": ["168/2024/NĐ-CP"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Thong-tu-73-2024-TT-BCA-cong-tac-tuan-tra-kiem-soat-xu-ly-vi-pham-trat-tu-an-toan-giao-thong-631502.aspx",
        "summary": "Quy định nhiệm vụ, quyền hạn, hình thức, nội dung tuần tra, kiểm soát và quy trình kiểm tra giấy phép lái xe điện tử trên ứng dụng VNeID, xử phạt và trừ điểm GPLX.",
        "raw_text": """
Chương II. NHIỆM VỤ, QUYỀN HẠN VÀ QUY TRÌNH KIỂM SOÁT GIAO THÔNG

Điều 12. Kiểm soát các giấy tờ có liên quan đến người và phương tiện giao thông
1. Khi các cơ sở dữ liệu đã kết nối với hệ thống định danh và xác thực điện tử, việc kiểm soát giấy phép lái xe, chứng nhận đăng ký xe được thực hiện thông qua ứng dụng VNeID có giá trị như kiểm tra trực tiếp giấy tờ bản giấy.
2. Trường hợp người điều khiển phương tiện vi phạm quy định tại Điều 6 Nghị định 168/2024/NĐ-CP hoặc Điều 7 Nghị định 168/2024/NĐ-CP, lực lượng Cảnh sát giao thông thực hiện tạm giữ hoặc trừ điểm giấy phép lái xe trên môi trường điện tử.

Điều 24. Xử lý vi phạm qua hệ thống giám sát tự động (phạt nguội)
1. Khi phát hiện hành vi vượt đèn đỏ, đi ngược chiều hoặc chạy quá tốc độ qua hệ thống camera giám sát, cơ quan Công an gửi thông báo vi phạm đến chủ phương tiện và cập nhật trạng thái trên Cổng thông tin điện tử của Cục Cảnh sát giao thông.
2. Người điều khiển phương tiện vi phạm ngoài việc nộp phạt tiền còn bị cập nhật dữ liệu trừ điểm giấy phép lái xe trên hệ thống cơ sở dữ liệu theo Điều 5 Nghị định 168/2024/NĐ-CP.
""",
    },
    {
        "doc_number": "01/2024/NQ-HĐTP",
        "title": "Nghị quyết hướng dẫn áp dụng một số quy định của pháp luật trong giải quyết tranh chấp hợp đồng và hôn nhân gia đình",
        "doc_type": "Nghị quyết",
        "field_sector": "Tố tụng - Tòa án",
        "issuing_body": "Hội đồng Thẩm phán Tòa án nhân dân tối cao",
        "signer_name": "Nguyễn Hòa Bình",
        "signer_title": "Chánh án TAND tối cao",
        "issued_date": date(2024, 5, 16),
        "effective_date": date(2024, 7, 1),
        "gazette_number": "Số 710 + 711",
        "gazette_date": date(2024, 6, 15),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["45/2019/QH14"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Thu-tuc-To-tung/Nghi-quyet-01-2024-NQ-HDTP-611234.aspx",
        "summary": "Hướng dẫn thống nhất việc xác định thẩm quyền, thời hiệu và nghĩa vụ chứng minh khi Tòa án giải quyết các vụ án dân sự, lao động và hôn nhân gia đình.",
        "raw_text": """
Chương I. HƯỚNG DẪN ÁP DỤNG PHÁP LUẬT TRONG GIẢI QUYẾT TRANH CHẤP

Điều 4. Xác định tính hợp pháp của việc đơn phương chấm dứt hợp đồng lao động
1. Khi giải quyết tranh chấp về đơn phương chấm dứt hợp đồng lao động, Tòa án căn cứ vào loại hợp đồng đã giao kết hoặc hợp đồng đã chuyển hóa theo khoản 2 Điều 20 của Bộ luật Lao động để xác định nghĩa vụ báo trước.
2. Trường hợp người sử dụng lao động chấm dứt hợp đồng trái với quy định tại Điều 36 của Bộ luật Lao động hoặc sa thải trái với Điều 125 của Bộ luật Lao động thì phải nhận người lao động trở lại làm việc và bồi thường tiền lương trong những ngày không được làm việc.
""",
    },
    {
        "doc_number": "338/QĐ-TTg",
        "title": "Quyết định phê duyệt Đề án Đầu tư xây dựng ít nhất 01 triệu căn hộ nhà ở xã hội cho đối tượng thu nhập thấp, công nhân khu công nghiệp",
        "doc_type": "Quyết định",
        "field_sector": "Đất đai - Nhà ở",
        "issuing_body": "Thủ tướng Chính phủ",
        "signer_name": "Trần Hồng Hà",
        "signer_title": "Phó Thủ tướng Chính phủ",
        "issued_date": date(2023, 4, 3),
        "effective_date": date(2023, 4, 3),
        "gazette_number": "Số 512 + 513",
        "gazette_date": date(2023, 4, 20),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["31/2024/QH15"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Bat-dong-san/Quyet-dinh-338-QD-TTg-2023-De-an-Dau-tu-xay-dung-it-nhat-01-trieu-can-ho-nha-o-xa-hoi-561812.aspx",
        "summary": "Đặt mục tiêu phát triển nhà ở xã hội, nhà lưu trú công nhân với giá hợp lý và gói tín dụng ưu đãi hỗ trợ công nhân, người lao động thu nhập thấp mua, thuê mua nhà ở.",
        "raw_text": """
Chương I. MỤC TIÊU VÀ GIẢI PHÁP PHÁT TRIỂN NHÀ Ở XÃ HỘI

Điều 1. Mục tiêu và chính sách hỗ trợ người lao động mua nhà ở xã hội
1. Phấn đấu đến năm 2030, tổng số căn hộ các địa phương hoàn thành khoảng 1.062.200 căn hộ nhà ở xã hội dành cho người thu nhập thấp và người lao động làm việc theo hợp đồng lao động tại khu công nghiệp.
2. Triển khai gói tín dụng ưu đãi lãi suất thấp thông qua các ngân hàng thương mại để hỗ trợ chủ đầu tư dự án nhà ở xã hội và công nhân, người lao động có nhu cầu vay vốn mua nhà ở.
""",
    },
    {
        "doc_number": "4567/TCT-CS",
        "title": "Công văn hướng dẫn chính sách thuế thu nhập cá nhân đối với các khoản tiền lương, phụ cấp và trợ cấp thôi việc của người lao động",
        "doc_type": "Công văn",
        "field_sector": "Thuế - Phí - Lệ phí",
        "issuing_body": "Tổng cục Thuế",
        "signer_name": "Đặng Ngọc Minh",
        "signer_title": "Phó Tổng cục trưởng Tổng cục Thuế",
        "issued_date": date(2024, 10, 12),
        "effective_date": date(2024, 10, 12),
        "gazette_number": "Văn bản hành chính",
        "gazette_date": None,
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["45/2019/QH14"],
        "source_url": "https://thuvienphapluat.vn/cong-van/Thue-Phi-Le-Phi/",
        "summary": "Hướng dẫn khấu trừ thuế thu nhập cá nhân 10% đối với tiền lương thử việc, hợp đồng dưới 03 tháng và miễn thuế đối với khoản trợ cấp thôi việc theo đúng quy định của Bộ luật Lao động.",
        "raw_text": """
Chương I. HƯỚNG DẪN CHÍNH SÁCH THUẾ THU NHẬP CÁ NHÂN

Điều 1. Khấu trừ thuế thu nhập cá nhân đối với tiền lương thử việc và trợ cấp thôi việc
1. Các khoản trợ cấp thôi việc, trợ cấp mất việc làm chi trả theo đúng mức quy định của Bộ luật Lao động khi chấm dứt hợp đồng lao động theo Điều 35 của Bộ luật Lao động hoặc Điều 36 của Bộ luật Lao động thì không tính vào thu nhập chịu thuế thu nhập cá nhân.
2. Đối với người lao động nhận tiền lương thử việc theo Điều 26 của Bộ luật Lao động mà chưa ký hợp đồng lao động từ 03 tháng trở lên, doanh nghiệp thực hiện khấu trừ thuế theo mức 10% trên thu nhập từ 2.000.000 đồng/lần trở lên trước khi trả cho cá nhân (trừ trường hợp cá nhân đủ điều kiện làm cam kết mẫu 08/CK-TNCN).
""",
    },
    {
        "doc_number": "01/2022/TTLT-VKSNDTC-TANDTC-BCA-BQP-BLĐTBXH",
        "title": "Thông tư liên tịch quy định về phối hợp giữa các cơ quan có thẩm quyền trong tiếp nhận, giải quyết tố giác, tin báo về tội phạm và trợ giúp pháp lý, bảo vệ quyền lợi người lao động, người dưới 18 tuổi",
        "doc_type": "Thông tư liên tịch",
        "field_sector": "Tố tụng - Hình sự - Lao động",
        "issuing_body": "Tòa án nhân dân tối cao, Viện kiểm sát nhân dân tối cao, Tổng Kiểm toán nhà nước, Bộ Công an, Bộ Quốc phòng, Bộ Tư pháp, Bộ Tài chính, Bộ Lao động - Thương binh và Xã hội",
        "signer_name": "Liên ngành Trung ương",
        "signer_title": "Lãnh đạo Liên ngành",
        "issued_date": date(2022, 2, 18),
        "effective_date": date(2022, 4, 5),
        "gazette_number": "Số 310 + 311",
        "gazette_date": date(2022, 3, 15),
        "status": "Còn hiệu lực",
        "replaced_documents": ["06/2018/TTLT-VKSNDTC-TANDTC-BCA-BTP-BLĐTBXH"],
        "related_documents": ["45/2019/QH14"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Trach-nhiem-hinh-su/Thong-tu-lien-tich-01-2022-TTLT-VKSNDTC-TANDTC-BCA-BQP-BLDTBXH-504123.aspx",
        "summary": "Quy định cơ chế phối hợp liên ngành giữa Tòa án nhân dân tối cao, Viện kiểm sát nhân dân tối cao, Tổng Kiểm toán nhà nước và các Bộ (Công an, Quốc phòng, Tư pháp, Tài chính, Lao động - Thương binh và Xã hội) trong hoạt động tố tụng, kiểm toán, giám định và bảo vệ quyền lợi người lao động.",
        "raw_text": """
Chương I. QUY ĐỊNH CHUNG VỀ PHỐI HỢP LIÊN NGÀNH

Điều 5. Trách nhiệm phối hợp bảo vệ quyền lợi người lao động và trợ giúp pháp lý
1. Khi giải quyết vụ việc có dấu hiệu cưỡng bức lao động, ngược đãi người lao động hoặc vi phạm quy định tại khoản 2 Điều 35 của Bộ luật Lao động và Điều 127 của Bộ luật Lao động, cơ quan điều tra, Viện kiểm sát, Tòa án phối hợp với cơ quan Lao động - Thương binh và Xã hội và Trung tâm trợ giúp pháp lý thuộc Bộ Tư pháp để cử người bảo vệ quyền và lợi ích hợp pháp.
2. Kinh phí phục vụ hoạt động trưng cầu giám định, định giá tài sản và trợ giúp pháp lý liên ngành được bảo đảm từ ngân sách nhà nước theo hướng dẫn của Bộ Tài chính và kiểm tra của Tổng Kiểm toán nhà nước.
""",
    },
    {
        "doc_number": "73/2021/QH14",
        "title": "Luật Phòng, chống ma túy năm 2021",
        "doc_type": "Luật",
        "field_sector": "An ninh - Trật tự - Y tế",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2021, 3, 30),
        "effective_date": date(2022, 1, 1),
        "gazette_number": "Số 531 + 532",
        "gazette_date": date(2021, 4, 28),
        "status": "Còn hiệu lực",
        "replaced_documents": ["23/2000/QH10", "16/2008/QH12"],
        "related_documents": ["144/2021/NĐ-CP", "100/2015/QH13"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Trach-nhiem-hinh-su/Luat-Phong-chong-ma-tuy-2021-73-2021-QH14-456185.aspx",
        "summary": "Quy định về phòng, chống ma túy; quản lý người sử dụng trái phép chất ma túy; cai nghiện ma túy; trách nhiệm của cá nhân, gia đình, cơ quan, tổ chức trong phòng, chống ma túy.",
        "raw_text": """
Chương I. NHỮNG QUY ĐỊNH CHUNG VỀ PHÒNG, CHỐNG MA TÚY

Điều 5. Các hành vi bị nghiêm cấm về ma túy
1. Nghiêm cấm các hành vi trồng cây có chứa chất ma túy; sản xuất, tàng trữ, vận chuyển, mua bán, chiếm đoạt chất ma túy, tiền chất, thuốc gây nghiện, thuốc hướng thần.
2. Nghiêm cấm hành vi sử dụng trái phép chất ma túy; tổ chức sử dụng trái phép chất ma túy; chứa chấp, lôi kéo, cưỡng bức người khác sử dụng trái phép chất ma túy.

Chương IV. QUẢN LÝ NGƯỜI SỬ DỤNG TRÁI PHÉP CHẤT MA TÚY VÀ CAI NGHIỆN MA TÚY

Điều 23. Quản lý người sử dụng trái phép chất ma túy
1. Quản lý người sử dụng trái phép chất ma túy là biện pháp phòng ngừa nhằm giúp người sử dụng trái phép chất ma túy không tiếp tục sử dụng trái phép chất ma túy, phòng ngừa các hành vi vi phạm pháp luật; thời hạn quản lý là 01 năm kể từ ngày Chủ tịch Ủy ban nhân dân cấp xã ra quyết định.
2. Trong thời gian quản lý người sử dụng trái phép chất ma túy, nếu người đó được xác định là người nghiện ma túy thì áp dụng quy định về cai nghiện ma túy tại Điều 32.

Điều 32. Đối tượng bị áp dụng biện pháp xử lý hành chính đưa vào cơ sở cai nghiện bắt buộc
1. Người nghiện ma túy từ đủ 18 tuổi trở lên bị áp dụng biện pháp đưa vào cơ sở cai nghiện bắt buộc khi không đăng ký, không thực hiện hoặc tự ý chấm dứt cai nghiện ma túy tự nguyện.
2. Người nghiện ma túy trong thời gian cai nghiện ma túy tự nguyện hoặc điều trị nghiện các chất dạng thuốc phiện bằng thuốc thay thế mà bị phát hiện sử dụng trái phép chất ma túy thì bị lập hồ sơ đề nghị đưa vào cơ sở cai nghiện bắt buộc.
""",
    },
    {
        "doc_number": "144/2021/NĐ-CP",
        "title": "Nghị định quy định xử phạt vi phạm hành chính trong lĩnh vực an ninh, trật tự, an toàn xã hội; phòng, chống tệ nạn xã hội; phòng cháy, chữa cháy; cứu nạn, cứu hộ; phòng, chống bạo lực gia đình",
        "doc_type": "Nghị định",
        "field_sector": "An ninh - Trật tự - Hành chính",
        "issuing_body": "Chính phủ",
        "signer_name": "Phạm Bình Minh",
        "signer_title": "Phó Thủ tướng Thường trực Chính phủ",
        "issued_date": date(2021, 12, 31),
        "effective_date": date(2022, 1, 1),
        "gazette_number": "Số 65 + 66",
        "gazette_date": date(2022, 1, 18),
        "status": "Còn hiệu lực",
        "replaced_documents": ["167/2013/NĐ-CP"],
        "related_documents": ["73/2021/QH14", "100/2015/QH13"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Vi-pham-hanh-chinh/Nghi-dinh-144-2021-ND-CP-xu-phat-vi-pham-hanh-chinh-an-ninh-trat-tu-an-toan-xa-hoi-500682.aspx",
        "summary": "Quy định mức xử phạt hành chính đối với hành vi sử dụng trái phép chất ma túy, tàng trữ ma túy chưa đến mức truy cứu trách nhiệm hình sự và các vi phạm về an ninh trật tự.",
        "raw_text": """
Chương II. HÀNH VI VI PHẠM HÀNH CHÍNH VỀ PHÒNG, CHỐNG TỆ NẠN XÃ HỘI VÀ MA TÚY

Điều 23. Vi phạm các quy định về phòng, chống và kiểm soát ma túy
1. Phạt cảnh cáo hoặc phạt tiền từ 1.000.000 đồng đến 2.000.000 đồng đối với hành vi sử dụng trái phép chất ma túy; đồng thời tịch thu tang vật, phương tiện vi phạm và thông báo về Ủy ban nhân dân cấp xã nơi người đó cư trú để lập hồ sơ quản lý người sử dụng trái phép chất ma túy.
2. Phạt tiền từ 2.000.000 đồng đến 5.000.000 đồng đối với hành vi tàng trữ, vận chuyển hoặc chiếm đoạt chất ma túy trái phép nhưng chưa đến mức truy cứu trách nhiệm hình sự.
3. Phạt tiền từ 10.000.000 đồng đến 20.000.000 đồng đối với người chủ hoặc người có trách nhiệm quản lý nhà hàng, cơ sở kinh doanh lưu trú, vũ trường, quán karaoke để xảy ra hoạt động tàng trữ, mua bán hoặc sử dụng trái phép chất ma túy trong khu vực do mình quản lý.
""",
    },
    {
        "doc_number": "100/2015/QH13",
        "title": "Bộ luật Hình sự năm 2015 (sửa đổi, bổ sung năm 2017)",
        "doc_type": "Bộ luật",
        "field_sector": "Hình sự",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2015, 11, 27),
        "effective_date": date(2018, 1, 1),
        "gazette_number": "Số 1245 + 1246",
        "gazette_date": date(2015, 12, 28),
        "status": "Còn hiệu lực",
        "replaced_documents": ["15/1999/QH10"],
        "related_documents": ["01/2017/QH14", "73/2021/QH14"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Trach-nhiem-hinh-su/Bo-luat-hinh-su-2015-296661.aspx",
        "summary": "Quy định về tội phạm và hình phạt hình sự, bao gồm các tội xâm phạm tính mạng, sức khỏe, nhân phẩm, danh dự con người (giết người, cố ý gây thương tích, hiếp dâm, cưỡng dâm, dâm ô, làm nhục, vu khống), các tội xâm phạm sở hữu, ma túy, tham nhũng và an toàn giao thông.",
        "raw_text": """
Chương XIV. CÁC TỘI XÂM PHẠM TÍNH MẠNG, SỨC KHỎE, NHÂN PHẨM, DANH DỰ CỦA CON NGƯỜI

Điều 123. Tội giết người
1. Người nào giết người thuộc một trong các trường hợp: giết 02 người trở lên, giết người dưới 16 tuổi, giết phụ nữ mà biết là có thai, có tính chất côn đồ hoặc vì động cơ đê hèn thì bị phạt tù từ 12 năm đến 20 năm, tù chung thân hoặc tử hình.
2. Phạm tội không thuộc các trường hợp quy định tại khoản 1 Điều này thì bị phạt tù từ 07 năm đến 15 năm.

Điều 134. Tội cố ý gây thương tích hoặc gây tổn hại cho sức khỏe của người khác
1. Người nào cố ý gây thương tích hoặc gây tổn hại cho sức khỏe của người khác mà tỷ lệ tổn thương cơ thể từ 11% đến 30% hoặc dưới 11% nhưng dùng vũ khí, hung khí nguy hiểm, có tính chất côn đồ thì bị phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06 tháng đến 03 năm.
2. Phạm tội gây thương tích hoặc gây tổn hại cho sức khỏe của người khác mà tỷ lệ tổn thương cơ thể từ 31% đến 60% hoặc đối với 02 người trở lên thì bị phạt tù từ 02 năm đến 06 năm.

Điều 141. Tội hiếp dâm
1. Người nào dùng vũ lực, đe dọa dùng vũ lực hoặc lợi dụng tình trạng không thể tự vệ được của nạn nhân hoặc bằng thủ đoạn khác giao cấu hoặc thực hiện hành vi quan hệ tình dục khác trái với ý muốn của nạn nhân, thì bị phạt tù từ 02 năm đến 07 năm.
2. Phạm tội thuộc một trong các trường hợp: có tổ chức, đối với người mà người phạm tội có trách nhiệm chăm sóc, giáo dục, chữa bệnh, nhiều người hiếp một người, phạm tội 02 lần trở lên, đối với 02 người trở lên, có tính chất loạn luân, làm nạn nhân có thai, gây thương tích hoặc rối loạn tâm thần và hành vi của nạn nhân từ 11% đến 45%, thì bị phạt tù từ 07 năm đến 15 năm.
3. Phạm tội gây thương tích hoặc rối loạn tâm thần của nạn nhân từ 61% trở lên, biết mình bị nhiễm HIV mà vẫn phạm tội, hoặc làm nạn nhân chết hoặc tự sát, thì bị phạt tù từ 12 năm đến 20 năm hoặc tù chung thân.
4. Phạm tội đối với người từ đủ 16 tuổi đến dưới 18 tuổi, thì bị phạt tù từ 05 năm đến 10 năm; phạm tội thuộc một trong các trường hợp quy định tại khoản 2 hoặc khoản 3 Điều này thì bị xử phạt theo mức hình phạt tương ứng quy định tại các khoản đó.

Điều 142. Tội hiếp dâm người dưới 16 tuổi
1. Người nào thực hiện một trong các hành vi sau đây, thì bị phạt tù từ 07 năm đến 15 năm:
a) Dùng vũ lực, đe dọa dùng vũ lực hoặc lợi dụng tình trạng không thể tự vệ được của nạn nhân hoặc thủ đoạn khác giao cấu hoặc thực hiện hành vi quan hệ tình dục khác với người từ đủ 13 tuổi đến dưới 16 tuổi trái với ý muốn của họ;
b) Giao cấu hoặc thực hiện hành vi quan hệ tình dục khác với người dưới 13 tuổi.
2. Phạm tội thuộc một trong các trường hợp: có tính chất loạn luân, làm nạn nhân có thai, gây thương tích hoặc rối loạn tâm thần của nạn nhân từ 31% đến 60%, đối với người mà người phạm tội có trách nhiệm chăm sóc, giáo dục, chữa bệnh, phạm tội 02 lần trở lên, thì bị phạt tù từ 12 năm đến 20 năm.
3. Phạm tội thuộc một trong các trường hợp: có tổ chức, nhiều người hiếp một người, đối với người dưới 10 tuổi, gây thương tích từ 61% trở lên hoặc làm nạn nhân chết hoặc tự sát, thì bị phạt tù 20 năm, tù chung thân hoặc tử hình.

Điều 143. Tội cưỡng dâm
1. Người nào dùng mọi thủ đoạn khiến người lệ thuộc mình hoặc người đang ở trong tình trạng quẫn bách phải miễn cưỡng giao cấu hoặc miễn cưỡng thực hiện hành vi quan hệ tình dục khác, thì bị phạt tù từ 01 năm đến 05 năm.
2. Phạm tội thuộc một trong các trường hợp: nhiều người cưỡng dâm một người, cưỡng dâm 02 lần trở lên, có tính chất loạn luân, làm nạn nhân có thai, thì bị phạt tù từ 03 năm đến 10 năm; làm nạn nhân chết hoặc tự sát thì bị phạt tù từ 10 năm đến 18 năm.

Điều 145. Tội giao cấu hoặc thực hiện hành vi quan hệ tình dục khác với người từ đủ 13 tuổi đến dưới 16 tuổi
1. Người nào đủ 18 tuổi trở lên mà giao cấu hoặc thực hiện hành vi quan hệ tình dục khác với người từ đủ 13 tuổi đến dưới 16 tuổi, nếu không thuộc trường hợp quy định tại Điều 142 và Điều 144 của Bộ luật này, thì bị phạt tù từ 01 năm đến 05 năm.
2. Phạm tội 02 lần trở lên, đối với 02 người trở lên, có tính chất loạn luân, làm nạn nhân có thai, hoặc đối với người mà người phạm tội có trách nhiệm chăm sóc, giáo dục, chữa bệnh, thì bị phạt tù từ 03 năm đến 10 năm.

Điều 146. Tội dâm ô đối với người dưới 16 tuổi
1. Người nào đủ 18 tuổi trở lên mà có hành vi dâm ô đối với người dưới 16 tuổi không nhằm mục đích giao cấu hoặc không nhằm thực hiện các hành vi quan hệ tình dục khác, thì bị phạt tù từ 06 tháng đến 03 năm.
2. Phạm tội có tổ chức, phạm tội 02 lần trở lên, đối với 02 người trở lên hoặc đối với người mà người phạm tội có trách nhiệm chăm sóc, giáo dục, chữa bệnh, thì bị phạt tù từ 03 năm đến 07 năm.

Điều 150. Tội mua bán người
1. Người nào dùng vũ lực, đe dọa dùng vũ lực, lừa gạt hoặc bằng thủ đoạn khác thực hiện hành vi chuyển giao hoặc tiếp nhận người để giao, nhận tiền, tài sản hoặc để bóc lột tình dục, cưỡng bức lao động, lấy bộ phận cơ thể của nạn nhân, thì bị phạt tù từ 05 năm đến 10 năm.

Điều 155. Tội làm nhục người khác
1. Người nào xúc phạm nghiêm trọng nhân phẩm, danh dự của người khác, thì bị phạt cảnh cáo, phạt tiền từ 10.000.000 đồng đến 30.000.000 đồng hoặc phạt cải tạo không giam giữ đến 03 năm; phạm tội sử dụng mạng máy tính hoặc mạng viễn thông, phương tiện điện tử để phạm tội thì bị phạt tù từ 03 tháng đến 02 năm.

Điều 156. Tội vu khống
1. Người nào bịa đặt hoặc loan truyền những điều biết rõ là sai sự thật nhằm xúc phạm nghiêm trọng nhân phẩm, danh dự hoặc gây thiệt hại đến quyền, lợi ích hợp pháp của người khác, hoặc bịa đặt người khác phạm tội và tố cáo họ trước cơ quan có thẩm quyền, thì bị phạt tiền từ 10.000.000 đồng đến 50.000.000 đồng, phạt cải tạo không giam giữ đến 02 năm hoặc phạt tù từ 03 tháng đến 01 năm.
2. Phạm tội có tổ chức, lợi dụng chức vụ quyền hạn, đối với 02 người trở lên, hoặc sử dụng mạng máy tính, mạng viễn thông, phương tiện điện tử để phạm tội, thì bị phạt tù từ 01 năm đến 03 năm.

Chương XVI. CÁC TỘI XÂM PHẠM SỞ HỮU

Điều 168. Tội cướp tài sản
1. Người nào dùng vũ lực, đe dọa dùng ngay tức khắc vũ lực hoặc có hành vi khác làm cho người bị tấn công lâm vào tình trạng không thể chống cự được nhằm chiếm đoạt tài sản, thì bị phạt tù từ 03 năm đến 10 năm.
2. Phạm tội có tổ chức, có tính chất chuyên nghiệp, sử dụng vũ khí, phương tiện hoặc thủ đoạn nguy hiểm khác, hoặc chiếm đoạt tài sản trị giá từ 50.000.000 đồng đến dưới 200.000.000 đồng, thì bị phạt tù từ 07 năm đến 15 năm.

Điều 170. Tội cưỡng đoạt tài sản
1. Người nào đe dọa sẽ dùng vũ lực hoặc có thủ đoạn khác uy hiếp tinh thần người khác nhằm chiếm đoạt tài sản, thì bị phạt tù từ 01 năm đến 05 năm.

Điều 171. Tội cướp giật tài sản
1. Người nào cướp giật tài sản của người khác, thì bị phạt tù từ 01 năm đến 05 năm; phạm tội có tổ chức, có tính chất chuyên nghiệp, dùng thủ đoạn nguy hiểm hoặc hành hung để tẩu thoát, thì bị phạt tù từ 03 năm đến 10 năm.

Điều 173. Tội trộm cắp tài sản
1. Người nào trộm cắp tài sản của người khác trị giá từ 2.000.000 đồng đến dưới 50.000.000 đồng hoặc dưới 2.000.000 đồng nhưng đã bị xử phạt vi phạm hành chính về hành vi chiếm đoạt tài sản thì bị phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06 tháng đến 03 năm.
2. Phạm tội có tổ chức, có tính chất chuyên nghiệp hoặc chiếm đoạt tài sản trị giá từ 50.000.000 đồng đến dưới 200.000.000 đồng thì bị phạt tù từ 02 năm đến 07 năm.

Điều 174. Tội lừa đảo chiếm đoạt tài sản
1. Người nào bằng thủ đoạn gian dối chiếm đoạt tài sản của người khác trị giá từ 2.000.000 đồng đến dưới 50.000.000 đồng thì bị phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06 tháng đến 03 năm.
2. Phạm tội lừa đảo chiếm đoạt tài sản trị giá từ 50.000.000 đồng đến dưới 200.000.000 đồng hoặc lợi dụng chức vụ, quyền hạn thì bị phạt tù từ 02 năm đến 07 năm.

Điều 175. Tội lạm dụng tín nhiệm chiếm đoạt tài sản
1. Người nào vay, mượn, thuê tài sản của người khác hoặc nhận được tài sản của người khác bằng hình thức hợp đồng rồi dùng thủ đoạn gian dối hoặc bỏ trốn để chiếm đoạt tài sản đó hoặc đến thời hạn trả lại tài sản mặc dù có điều kiện, khả năng nhưng cố tình không trả trị giá từ 4.000.000 đồng trở lên, thì bị phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06 tháng đến 03 năm.

Chương XVII. CÁC TỘI XÂM PHẠM CHẾ ĐỘ HÔN NHÂN VÀ GIA ĐÌNH

Điều 182. Tội vi phạm chế độ một vợ, một chồng
1. Người nào đang có vợ, có chồng mà kết hôn hoặc chung sống như vợ chồng với người khác hoặc người chưa có vợ, chưa có chồng mà kết hôn hoặc chung sống như vợ chồng với người mà mình biết rõ là đang có chồng, có vợ thuộc một trong các trường hợp làm cho quan hệ hôn nhân của một hoặc hai bên dẫn đến ly hôn hoặc đã bị xử phạt vi phạm hành chính về hành vi này mà còn vi phạm, thì bị phạt cảnh cáo, phạt cải tạo không giam giữ đến 01 năm hoặc phạt tù từ 03 tháng đến 01 năm.
2. Phạm tội thuộc một trong các trường hợp làm cho vợ, chồng hoặc con của một trong hai bên tự sát hoặc đã có quyết định của Tòa án hủy việc kết hôn hoặc buộc phải chấm dứt việc chung sống như vợ chồng trái với chế độ một vợ, một chồng mà vẫn duy trì quan hệ đó, thì bị phạt tù từ 01 năm đến 03 năm.

Chương XVIII. CÁC TỘI XÂM PHẠM TRẬT TỰ QUẢN LÝ KINH TẾ

Điều 201. Tội cho vay lãi nặng trong giao dịch dân sự
1. Người nào trong giao dịch dân sự mà cho vay với lãi suất gấp 05 lần trở lên của mức lãi suất cao nhất quy định trong Bộ luật Dân sự, thu lợi bất chính từ 30.000.000 đồng đến dưới 100.000.000 đồng hoặc đã bị xử phạt vi phạm hành chính về hành vi này mà còn vi phạm, thì bị phạt tiền từ 50.000.000 đồng đến 200.000.000 đồng hoặc phạt cải tạo không giam giữ đến 03 năm.
2. Phạm tội thu lợi bất chính 100.000.000 đồng trở lên thì bị phạt tiền từ 200.000.000 đồng đến 1.000.000.000 đồng hoặc phạt tù từ 06 tháng đến 03 năm.

Chương XX. CÁC TỘI PHẠM VỀ MA TÚY VÀ TRẬT TỰ CÔNG CỘNG, THAM NHŨNG

Điều 249. Tội tàng trữ trái phép chất ma túy
1. Người nào tàng trữ trái phép chất ma túy mà không nhằm mục đích mua bán, vận chuyển, sản xuất trái phép chất ma túy (ví dụ: Heroine, Cocaine, Methamphetamine có khối lượng từ 0,1 gam đến dưới 05 gam) thì bị phạt tù từ 01 năm đến 05 năm.
2. Phạm tội thuộc một trong các trường hợp có tổ chức, tái phạm nguy hiểm hoặc Heroine, Methamphetamine có khối lượng từ 05 gam đến dưới 30 gam thì bị phạt tù từ 05 năm đến 10 năm theo quy định tại Điều này.

Điều 251. Tội mua bán trái phép chất ma túy
1. Người nào mua bán trái phép chất ma túy, thì bị phạt tù từ 02 năm đến 07 năm; phạm tội có tổ chức, phạm tội 02 lần trở lên, đối với 02 người trở lên hoặc sử dụng người dưới 16 tuổi vào việc phạm tội thì bị phạt tù từ 07 năm đến 15 năm; khối lượng đặc biệt lớn có thể bị phạt tù 20 năm, tù chung thân hoặc tử hình.

Điều 255. Tội tổ chức sử dụng trái phép chất ma túy
1. Người nào tổ chức sử dụng trái phép chất ma túy dưới bất kỳ hình thức nào (cung cấp chất ma túy, địa điểm, dụng cụ để đưa chất ma túy vào cơ thể người khác) thì bị phạt tù từ 02 năm đến 07 năm.
2. Phạm tội đối với 02 người trở lên, đối với người từ đủ 13 tuổi đến dưới 18 tuổi, phụ nữ mà biết là có thai hoặc gây tổn hại cho sức khỏe của người sử dụng ma túy thì bị phạt tù từ 07 năm đến 15 năm.

Điều 256. Tội chứa chấp việc sử dụng trái phép chất ma túy
1. Người nào cho thuê, cho mượn địa điểm hoặc có bất kỳ hành vi nào khác chứa chấp việc sử dụng trái phép chất ma túy thì bị phạt tù từ 02 năm đến 07 năm.
2. Phạm tội đối với 02 người trở lên hoặc lợi dụng chức vụ, quyền hạn hoặc phạm tội 02 lần trở lên thì bị phạt tù từ 07 năm đến 15 năm.

Điều 260. Tội vi phạm quy định về tham gia giao thông đường bộ
1. Người nào tham gia giao thông đường bộ mà vi phạm quy định về an toàn giao thông đường bộ gây thiệt hại cho người khác làm chết người hoặc gây thương tích từ 61% trở lên, thì bị phạt tiền từ 30.000.000 đồng đến 100.000.000 đồng, phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 01 năm đến 05 năm.
2. Phạm tội trong trường hợp không có giấy phép lái xe, trong tình trạng có sử dụng rượu, bia mà trong máu hoặc hơi thở có nồng độ cồn vượt quá mức quy định, có sử dụng chất ma túy, hoặc bỏ chạy để trốn tránh trách nhiệm hoặc cố ý không cứu giúp người bị nạn, thì bị phạt tù từ 03 năm đến 10 năm.

Điều 318. Tội gây rối trật tự công cộng
1. Người nào gây rối trật tự công cộng gây ảnh hưởng xấu đến an ninh, trật tự, an toàn xã hội, thì bị phạt tiền từ 5.000.000 đồng đến 50.000.000 đồng, phạt cải tạo không giam giữ đến 02 năm hoặc phạt tù từ 03 tháng đến 02 năm; phạm tội có tổ chức hoặc dùng vũ khí, hung khí thì bị phạt tù từ 02 năm đến 07 năm.

Điều 321. Tội đánh bạc
1. Người nào đánh bạc trái phép dưới bất kỳ hình thức nào được thua bằng tiền hay hiện vật trị giá từ 5.000.000 đồng đến dưới 50.000.000 đồng, thì bị phạt tiền từ 20.000.000 đồng đến 100.000.000 đồng, phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06 tháng đến 03 năm; đánh bạc trị giá 50.000.000 đồng trở lên hoặc sử dụng mạng internet, mạng máy tính, mạng viễn thông, phương tiện điện tử để phạm tội thì bị phạt tù từ 03 năm đến 07 năm.

Điều 353. Tội tham ô tài sản
1. Người nào lợi dụng chức vụ, quyền hạn chiếm đoạt tài sản mà mình có trách nhiệm quản lý trị giá từ 2.000.000 đồng đến dưới 100.000.000 đồng, thì bị phạt tù từ 02 năm đến 07 năm; chiếm đoạt tài sản trị giá 1.000.000.000 đồng trở lên thì bị phạt tù 20 năm, tù chung thân hoặc tử hình.

Điều 354. Tội nhận hối lộ
1. Người nào lợi dụng chức vụ, quyền hạn trực tiếp hoặc qua trung gian nhận hoặc sẽ nhận bất kỳ lợi ích nào cho chính bản thân người đó hoặc cho người hoặc tổ chức khác để làm hoặc không làm một việc vì lợi ích hoặc theo yêu cầu của người đưa hối lộ, thì bị phạt tù từ 02 năm đến 07 năm; của hối lộ trị giá 1.000.000.000 đồng trở lên thì bị phạt tù 20 năm, tù chung thân hoặc tử hình.
""",
    },
    {
        "doc_number": "52/2014/QH13",
        "title": "Luật Hôn nhân và gia đình năm 2014",
        "doc_type": "Luật",
        "field_sector": "Hôn nhân - Gia đình",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2014, 6, 19),
        "effective_date": date(2015, 1, 1),
        "gazette_number": "Số 685 + 686",
        "gazette_date": date(2014, 7, 18),
        "status": "Còn hiệu lực",
        "replaced_documents": ["22/2000/QH10"],
        "related_documents": ["82/2020/NĐ-CP", "100/2015/QH13"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Quyen-dan-su/Luat-Hon-nhan-va-gia-dinh-2014-238640.aspx",
        "summary": "Quy định chế độ hôn nhân và gia đình; nguyên tắc hôn nhân tự nguyện, tiến bộ, một vợ một chồng, vợ chồng bình đẳng; điều kiện kết hôn, giải quyết ly hôn, chia tài sản chung và quyền nuôi con.",
        "raw_text": """
Chương I. NHỮNG QUY ĐỊNH CHUNG VỀ CHẾ ĐỘ HÔN NHÂN VÀ GIA ĐÌNH

Điều 2. Những nguyên tắc cơ bản của chế độ hôn nhân và gia đình
1. Hôn nhân tự nguyện, tiến bộ, một vợ một chồng, vợ chồng bình đẳng; tôn trọng và bảo vệ chế độ hôn nhân một vợ một chồng.
2. Xây dựng gia đình ấm no, tiến bộ, hạnh phúc; không phân biệt đối xử giữa các con và bảo vệ quyền lợi hợp pháp của bà mẹ, trẻ em.

Điều 5. Bảo vệ chế độ hôn nhân và gia đình và các hành vi bị cấm
1. Quan hệ hôn nhân và gia đình được xác lập, thực hiện theo quy định của Luật này được tôn trọng và được pháp luật bảo vệ.
2. Cấm các hành vi sau đây: kết hôn giả tạo, ly hôn giả tạo; tảo hôn, cưỡng ép kết hôn, lừa dối kết hôn; người đang có vợ, có chồng mà kết hôn hoặc chung sống như vợ chồng với người khác hoặc chưa có vợ, chưa có chồng mà kết hôn hoặc chung sống như vợ chồng với người đang có chồng, có vợ (hành vi ngoại tình, vi phạm chế độ hôn nhân một vợ một chồng).

Chương II. KẾT HÔN VÀ Chương IV. CHẤM DỨT HÔN NHÂN

Điều 8. Điều kiện kết hôn
1. Nam, nữ kết hôn với nhau phải tuân theo các điều kiện: nam từ đủ 20 tuổi trở lên, nữ từ đủ 18 tuổi trở lên; việc kết hôn do nam và nữ tự nguyện quyết định; không bị mất năng lực hành vi dân sự và không thuộc một trong các trường hợp cấm kết hôn quy định tại khoản 2 Điều 5.
2. Nhà nước không thừa nhận hôn nhân giữa những người cùng giới tính.

Điều 56. Ly hôn theo yêu cầu của một bên (Đơn phương ly hôn)
1. Khi vợ hoặc chồng yêu cầu ly hôn mà hòa giải tại Tòa án không thành thì Tòa án giải quyết cho ly hôn nếu có căn cứ về việc vợ, chồng có hành vi bạo lực gia đình hoặc vi phạm nghiêm trọng quyền, nghĩa vụ của vợ, chồng (như ngoại tình, vi phạm chế độ một vợ một chồng tại Điều 5) làm cho hôn nhân lâm vào tình trạng trầm trọng, đời sống chung không thể kéo dài, mục đích của hôn nhân không đạt được.
2. Trong trường hợp vợ hoặc chồng của người bị Tòa án tuyên bố mất tích yêu cầu ly hôn thì Tòa án giải quyết cho ly hôn; chồng không có quyền yêu cầu ly hôn trong trường hợp vợ đang có thai, sinh con hoặc đang nuôi con dưới 12 tháng tuổi.

Điều 59. Nguyên tắc giải quyết tài sản của vợ chồng khi ly hôn
1. Tài sản chung của vợ chồng được chia đôi nhưng có tính đến các yếu tố: hoàn cảnh của gia đình và của vợ, chồng; công sức đóng góp của vợ, chồng vào việc tạo lập, duy trì và phát triển khối tài sản chung; lao động của vợ, chồng trong gia đình được coi như lao động có thu nhập.
2. Khi chia tài sản chung khi ly hôn, Tòa án xem xét yếu tố lỗi của mỗi bên trong vi phạm quyền, nghĩa vụ của vợ chồng (ví dụ: bên ngoại tình, vi phạm chế độ hôn nhân một vợ một chồng tại Điều 5 hoặc có hành vi bạo lực gia đình).

Điều 81. Việc trông nom, chăm sóc, nuôi dưỡng, giáo dục con sau khi ly hôn
1. Sau khi ly hôn, cha mẹ vẫn có quyền, nghĩa vụ trông nom, chăm sóc, nuôi dưỡng, giáo dục con chưa thành niên; vợ, chồng thỏa thuận về người trực tiếp nuôi con, trường hợp không thỏa thuận được thì Tòa án quyết định giao con cho một bên trực tiếp nuôi căn cứ vào quyền lợi về mọi mặt của con; nếu con từ đủ 07 tuổi trở lên thì phải xem xét nguyện vọng của con.
2. Con dưới 36 tháng tuổi được giao cho mẹ trực tiếp nuôi, trừ trường hợp người mẹ không đủ điều kiện để trực tiếp trông nom, chăm sóc, nuôi dưỡng, giáo dục con hoặc cha mẹ có thỏa thuận khác phù hợp với lợi ích của con.
""",
    },
    {
        "doc_number": "82/2020/NĐ-CP",
        "title": "Nghị định quy định xử phạt vi phạm hành chính trong lĩnh vực bổ trợ tư pháp; hành chính tư pháp; hôn nhân và gia đình; thi hành án dân sự; phá sản doanh nghiệp, hợp tác xã",
        "doc_type": "Nghị định",
        "field_sector": "Hôn nhân - Gia đình - Tư pháp",
        "issuing_body": "Chính phủ",
        "signer_name": "Nguyễn Xuân Phúc",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2020, 7, 15),
        "effective_date": date(2020, 9, 1),
        "gazette_number": "Số 735 + 736",
        "gazette_date": date(2020, 7, 29),
        "status": "Còn hiệu lực",
        "replaced_documents": ["110/2013/NĐ-CP", "67/2015/NĐ-CP"],
        "related_documents": ["52/2014/QH13", "100/2015/QH13"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Vi-pham-hanh-chinh/Nghi-dinh-82-2020-ND-CP-xu-phat-vi-pham-hanh-chinh-linh-vuc-bo-tro-tu-phap-hanh-chinh-tu-phap-447435.aspx",
        "summary": "Quy định mức xử phạt hành chính đối với hành vi vi phạm chế độ hôn nhân một vợ, một chồng (ngoại tình, chung sống như vợ chồng với người khác khi đang có vợ hoặc có chồng), tảo hôn, cưỡng ép kết hôn.",
        "raw_text": """
Chương IV. HÀNH VI VI PHẠM HÀNH CHÍNH TRONG LĨNH VỰC HÔN NHÂN VÀ GIA ĐÌNH

Điều 58. Hành vi tảo hôn, tổ chức tảo hôn
1. Phạt tiền từ 1.000.000 đồng đến 3.000.000 đồng đối với hành vi tổ chức lấy vợ, lấy chồng cho người chưa đủ tuổi kết hôn.
2. Phạt tiền từ 3.000.000 đồng đến 5.000.000 đồng đối với hành vi duy trì quan hệ vợ chồng trái pháp luật với người chưa đủ tuổi kết hôn mặc dù đã có bản án, quyết định đã có hiệu lực pháp luật của Tòa án.

Điều 59. Hành vi vi phạm quy định về kết hôn, ly hôn và vi phạm chế độ hôn nhân một vợ, một chồng
1. Phạt tiền từ 3.000.000 đồng đến 5.000.000 đồng đối với một trong các hành vi vi phạm chế độ hôn nhân một vợ, một chồng sau đây:
a) Đang có vợ hoặc đang có chồng mà kết hôn với người khác, chưa có vợ hoặc chưa có chồng mà kết hôn với người mà mình biết rõ là đang có chồng hoặc đang có vợ;
b) Đang có vợ hoặc đang có chồng mà chung sống như vợ chồng với người khác (ngoại tình);
c) Chưa có vợ hoặc chưa có chồng mà chung sống như vợ chồng với người mà mình biết rõ là đang có chồng hoặc đang có vợ.
2. Phạt tiền từ 10.000.000 đồng đến 20.000.000 đồng đối với hành vi kết hôn hoặc chung sống như vợ chồng giữa những người cùng dòng máu về trực hệ hoặc giữa những người có họ trong phạm vi ba đời, hoặc cưỡng ép kết hôn, lừa dối kết hôn, cưỡng ép ly hôn.
""",
    },
    {
        "doc_number": "91/2015/QH13",
        "title": "Bộ luật Dân sự năm 2015",
        "doc_type": "Bộ luật",
        "field_sector": "Dân sự - Hợp đồng - Thừa kế",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2015, 11, 24),
        "effective_date": date(2017, 1, 1),
        "gazette_number": "Số 1243 + 1244",
        "gazette_date": date(2015, 12, 28),
        "status": "Còn hiệu lực",
        "replaced_documents": ["33/2005/QH11"],
        "related_documents": ["52/2014/QH13", "31/2024/QH15"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Quyen-dan-su/Bo-luat-dan-su-2015-296215.aspx",
        "summary": "Quy định địa vị pháp lý, chuẩn mực pháp lý về cách ứng xử của cá nhân, pháp nhân; quyền sở hữu, hợp đồng dân sự, đặt cọc, vay tiền và lãi suất vay, bồi thường thiệt hại và thừa kế di sản.",
        "raw_text": """
Chương XV. BẢO ĐẢM THỰC HIỆN NGHĨA VỤ VÀ HỢP ĐỒNG DÂN SỰ

Điều 328. Đặt cọc
1. Đặt cọc là việc một bên (bên đặt cọc) giao cho bên kia (bên nhận đặt cọc) một khoản tiền hoặc kim khí quý, đá quý hoặc vật có giá trị khác trong một thời hạn để bảo đảm giao kết hoặc thực hiện hợp đồng.
2. Trường hợp hợp đồng được giao kết, thực hiện thì tài sản đặt cọc được trả lại cho bên đặt cọc hoặc được trừ để thực hiện nghĩa vụ trả tiền; nếu bên đặt cọc từ chối việc giao kết, thực hiện hợp đồng thì tài sản đặt cọc thuộc về bên nhận đặt cọc; nếu bên nhận đặt cọc từ chối việc giao kết, thực hiện hợp đồng thì phải trả cho bên đặt cọc tài sản đặt cọc và một khoản tiền tương đương giá trị tài sản đặt cọc (phạt cọc gấp đôi), trừ trường hợp có thỏa thuận khác.

Điều 468. Lãi suất vay tài sản
1. Lãi suất vay do các bên thỏa thuận. Trường hợp các bên có thỏa thuận về lãi suất thì lãi suất theo thỏa thuận không được vượt quá 20%/năm của khoản tiền vay, trừ trường hợp luật khác có liên quan quy định khác. Trường hợp lãi suất theo thỏa thuận vượt quá lãi suất giới hạn được quy định tại khoản này thì mức lãi suất vượt quá không có hiệu lực.
2. Trường hợp các bên có thoả thuận về việc trả lãi, nhưng không xác định rõ lãi suất và có tranh chấp về lãi suất thì lãi suất được xác định bằng 50% mức lãi suất giới hạn quy định tại khoản 1 Điều này (tức 10%/năm) tại thời điểm trả nợ.

Chương XX. TRÁCH NHIỆM BỒI THƯỜNG THIỆT HẠI NGOÀI HỢP ĐỒNG VÀ THỪA KẾ

Điều 584. Căn cứ phát sinh trách nhiệm bồi thường thiệt hại
1. Người nào có hành vi xâm phạm tính mạng, sức khỏe, danh dự, nhân phẩm, uy tín, tài sản, quyền, lợi ích hợp pháp khác của người khác mà gây thiệt hại thì phải bồi thường, trừ trường hợp Bộ luật này, luật khác có liên quan quy định khác.
2. Người gây thiệt hại không phải chịu trách nhiệm bồi thường thiệt hại trong trường hợp thiệt hại phát sinh là do sự kiện bất khả kháng hoặc hoàn toàn do lỗi của bên bị thiệt hại.

Điều 651. Người thừa kế theo pháp luật
1. Những người thừa kế theo pháp luật được quy định theo thứ tự sau đây:
a) Hàng thừa kế thứ nhất gồm: vợ, chồng, cha đẻ, mẹ đẻ, cha nuôi, mẹ nuôi, con đẻ, con nuôi của người chết;
b) Hàng thừa kế thứ hai gồm: ông nội, bà nội, ông ngoại, bà ngoại, anh ruột, chị ruột, em ruột của người chết; cháu ruột của người chết mà người chết là ông nội, bà nội, ông ngoại, bà ngoại.
2. Những người thừa kế cùng hàng được hưởng phần di sản bằng nhau; những người ở hàng thừa kế sau chỉ được hưởng thừa kế, nếu không còn ai ở hàng thừa kế trước do đã chết, không có quyền hưởng di sản, bị truất quyền hưởng di sản hoặc từ chối nhận di sản.
""",
    },
    {
        "doc_number": "HP-2013/QH13",
        "title": "Hiến pháp nước Cộng hòa xã hội chủ nghĩa Việt Nam năm 2013",
        "doc_type": "Hiến pháp",
        "field_sector": "Bộ máy Nhà nước - Quyền con người",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2013, 11, 28),
        "effective_date": date(2014, 1, 1),
        "gazette_number": "Số 1003 + 1004",
        "gazette_date": date(2013, 12, 25),
        "status": "Còn hiệu lực",
        "replaced_documents": ["HP-1992/QH8"],
        "related_documents": ["91/2015/QH13", "100/2015/QH13"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Bo-may-hanh-chinh/Hien-phap-nam-2013-215627.aspx",
        "summary": "Đạo luật cơ bản có hiệu lực pháp lý cao nhất của nước Cộng hòa xã hội chủ nghĩa Việt Nam, quy định về chế độ chính trị, quyền con người, quyền và nghĩa vụ cơ bản của công dân, tổ chức bộ máy nhà nước.",
        "raw_text": """
Chương II. QUYỀN CON NGƯỜI, QUYỀN VÀ NGHĨA VỤ CƠ BẢN CỦA CÔNG DÂN

Điều 14. Nguyên tắc công nhận, tôn trọng, bảo vệ và bảo đảm quyền con người, quyền công dân
1. Ở nước Cộng hòa xã hội chủ nghĩa Việt Nam, các quyền con người, quyền công dân về chính trị, dân sự, kinh tế, văn hóa, xã hội được công nhận, tôn trọng, bảo vệ, bảo đảm theo Hiến pháp và pháp luật.
2. Quyền con người, quyền công dân chỉ có thể bị hạn chế theo quy định của luật trong trường hợp cần thiết vì lý do quốc phòng, an ninh quốc gia, trật tự, an toàn xã hội, đạo đức xã hội, sức khỏe của cộng đồng.

Điều 20. Quyền bất khả xâm phạm về thân thể và bảo hộ sức khỏe, danh dự, nhân phẩm
1. Mọi người có quyền bất khả xâm phạm về thân thể, được pháp luật bảo hộ về sức khoẻ, danh dự và nhân phẩm; không bị tra tấn, bạo lực, truy bức, nhục hình hay bất kỳ hình thức đối xử nào khác xâm phạm thân thể, sức khỏe, xúc phạm danh dự, nhân phẩm.
2. Không ai bị bắt nếu không có quyết định của Tòa án nhân dân, quyết định hoặc phê chuẩn của Viện kiểm sát nhân dân, trừ trường hợp phạm tội quả tang.

Điều 33. Quyền tự do kinh doanh
1. Mọi người có quyền tự do kinh doanh trong những ngành nghề mà pháp luật không cấm.
""",
    },
    {
        "doc_number": "59/2020/QH14",
        "title": "Luật Doanh nghiệp năm 2020",
        "doc_type": "Luật",
        "field_sector": "Doanh nghiệp - Đầu tư",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2020, 6, 17),
        "effective_date": date(2021, 1, 1),
        "gazette_number": "Số 689 + 690",
        "gazette_date": date(2020, 7, 15),
        "status": "Còn hiệu lực",
        "replaced_documents": ["68/2014/QH13"],
        "related_documents": ["01/2021/NĐ-CP", "47/2021/NĐ-CP"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Doanh-nghiep/Luat-Doanh-nghiep-so-59-2020-QH14-427301.aspx",
        "summary": "Quy định về việc thành lập, tổ chức quản lý, tổ chức lại, giải thể và hoạt động có liên quan của doanh nghiệp, bao gồm công ty trách nhiệm hữu hạn, công ty cổ phần, công ty hợp danh và doanh nghiệp tư nhân.",
        "raw_text": """
Chương I. NHỮNG QUY ĐỊNH CHUNG VỀ THÀNH LẬP VÀ QUẢN TRỊ DOANH NGHIỆP

Điều 12. Người đại diện theo pháp luật của doanh nghiệp
1. Người đại diện theo pháp luật của doanh nghiệp là cá nhân đại diện cho doanh nghiệp thực hiện các quyền và nghĩa vụ phát sinh từ giao dịch của doanh nghiệp, đại diện cho doanh nghiệp với tư cách người yêu cầu giải quyết việc dân sự, nguyên đơn, bị đơn, người có quyền lợi, nghĩa vụ liên quan trước Trọng tài, Tòa án.
2. Công ty trách nhiệm hữu hạn và công ty cổ phần có thể có một hoặc nhiều người đại diện theo pháp luật; doanh nghiệp phải bảo đảm luôn có ít nhất một người đại diện theo pháp luật cư trú tại Việt Nam.

Điều 47. Góp vốn thành lập công ty trách nhiệm hữu hạn hai thành viên trở lên
1. Thành viên phải góp vốn cho công ty đủ và đúng loại tài sản đã cam kết khi đăng ký thành lập doanh nghiệp trong thời hạn 90 ngày kể từ ngày được cấp Giấy chứng nhận đăng ký doanh nghiệp.
2. Sau thời hạn 90 ngày quy định tại khoản 1 Điều này mà vẫn có thành viên chưa góp vốn hoặc chưa góp đủ phần vốn góp đã cam kết thì công ty phải đăng ký thay đổi vốn điều lệ, tỷ lệ phần vốn góp của các thành viên bằng số vốn đã góp trong thời hạn 30 ngày kể từ ngày cuối cùng phải góp đủ phần vốn góp.
""",
    },
    {
        "doc_number": "02/2020/UBTVQH14",
        "title": "Pháp lệnh Ưu đãi người có công với cách mạng năm 2020",
        "doc_type": "Pháp lệnh",
        "field_sector": "Chính sách xã hội - Người có công",
        "issuing_body": "Ủy ban Thường vụ Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2020, 12, 9),
        "effective_date": date(2021, 7, 1),
        "gazette_number": "Số 1199 + 1200",
        "gazette_date": date(2020, 12, 29),
        "status": "Còn hiệu lực",
        "replaced_documents": ["26/2005/PL-UBTVQH11"],
        "related_documents": ["131/2021/NĐ-CP"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Van-hoa-Xa-hoi/Phap-lenh-Uu-dai-nguoi-co-cong-voi-cach-mang-2020-02-2020-UBTVQH14-460213.aspx",
        "summary": "Quy định về đối tượng, điều kiện, tiêu chuẩn và các chế độ ưu đãi của Nhà nước đối với người có công với cách mạng và thân nhân của người có công.",
        "raw_text": """
Chương I. ĐỐI TƯỢNG VÀ CHẾ ĐỘ ƯU ĐÃI NGƯỜI CÓ CÔNG VỚI CÁCH MẠNG

Điều 3. Đối tượng hưởng chế độ ưu đãi người có công với cách mạng
1. Người có công với cách mạng bao gồm: người hoạt động cách mạng trước ngày 01 tháng 01 năm 1945; Bà mẹ Việt Nam anh hùng; Anh hùng Lực lượng vũ trang nhân dân; Anh hùng Lao động trong thời kỳ kháng chiến; thương binh, người hưởng chính sách như thương binh; bệnh binh; người hoạt động kháng chiến bị nhiễm chất độc hóa học.
2. Thân nhân của người có công với cách mạng bao gồm cha đẻ, mẹ đẻ, vợ hoặc chồng, con (con đẻ, con nuôi) và người có công nuôi dưỡng liệt sĩ.

Điều 5. Các chế độ ưu đãi đối với người có công với cách mạng và thân nhân
1. Chế độ ưu đãi bao gồm trợ cấp hằng tháng, phụ cấp hằng tháng, trợ cấp một lần; bảo hiểm y tế; điều dưỡng phục hồi sức khỏe; hỗ trợ cải thiện nhà ở, miễn hoặc giảm tiền sử dụng đất; ưu tiên trong tuyển sinh, tạo việc làm và hỗ trợ giáo dục đào tạo.
""",
    },
    {
        "doc_number": "09/2008/NQLT-CP-UBTƯMTTQVN",
        "title": "Nghị quyết liên tịch hướng dẫn thi hành các điều 11, điều 14, điều 16, điều 22 và điều 26 của Pháp lệnh Thực hiện dân chủ ở xã, phường, thị trấn",
        "doc_type": "Nghị quyết liên tịch",
        "field_sector": "Bộ máy hành chính - Dân chủ cơ sở",
        "issuing_body": "Chính phủ, Đoàn Chủ tịch Ủy ban Trung ương Mặt trận Tổ quốc Việt Nam",
        "signer_name": "Nguyễn Tấn Dũng - Huỳnh Đảm",
        "signer_title": "Thủ tướng Chính phủ & Chủ tịch UBTƯ MTTQ Việt Nam",
        "issued_date": date(2008, 4, 17),
        "effective_date": date(2008, 5, 10),
        "gazette_number": "Số 255 + 256",
        "gazette_date": date(2008, 4, 28),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": [],
        "source_url": "https://thuvienphapluat.vn/van-ban/Bo-may-hanh-chinh/Nghi-quyet-lien-tich-09-2008-NQLT-CP-UBTUMTTQVN-65115.aspx",
        "summary": "Hướng dẫn quy trình tổ chức họp dân, phát phiếu lấy ý kiến nhân dân ở xã, phường, thị trấn để nhân dân bàn và quyết định trực tiếp hoặc biểu quyết để cấp có thẩm quyền quyết định.",
        "raw_text": """
Chương I. TỔ CHỨC ĐỂ NHÂN DÂN BÀN VÀ BIỂU QUYẾT TẠI CƠ SỞ

Điều 2. Các hình thức nhân dân bàn, quyết định trực tiếp và biểu quyết tại xã, phường, thị trấn
1. Nhân dân ở xã, phường, thị trấn bàn và quyết định trực tiếp hoặc biểu quyết về các công việc của cộng đồng dân cư thông qua hình thức tổ chức cuộc họp cử tri hoặc cử tri đại diện hộ gia đình theo địa bàn từng thôn, tổ dân phố, hoặc hình thức phát phiếu lấy ý kiến tới cử tri đại diện hộ gia đình.
""",
    },
    {
        "doc_number": "101/2015/QH13",
        "title": "Bộ luật Tố tụng hình sự năm 2015",
        "doc_type": "Bộ luật",
        "field_sector": "Tố tụng - Hình sự",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2015, 11, 27),
        "effective_date": date(2018, 1, 1),
        "gazette_number": "Số 1255 + 1256",
        "gazette_date": date(2015, 12, 30),
        "status": "Còn hiệu lực",
        "replaced_documents": ["19/2003/QH11"],
        "related_documents": ["100/2015/QH13"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Trach-nhiem-hinh-su/Bo-luat-to-tung-hinh-su-2015-296884.aspx",
        "summary": "Quy định trình tự, thủ tục tiếp nhận, giải quyết nguồn tin về tội phạm, khởi tố, điều tra, truy tố, xét xử và một số thủ tục thi hành án hình sự.",
        "raw_text": """
Chương VII. BIỆN PHÁP NGĂN CHẶN, BIỆN PHÁP CƯỠNG CHẾ

Điều 111. Bắt người phạm tội quả tang
1. Đối với người đang thực hiện tội phạm hoặc ngay sau khi thực hiện tội phạm thì bị phát hiện hoặc bị đuổi bắt thì bất kỳ người nào cũng có quyền bắt và giải ngay người bị bắt đến cơ quan Công an, Viện kiểm sát hoặc Ủy ban nhân dân nơi gần nhất.

Điều 119. Tạm giam
1. Tạm giam có thể áp dụng đối với bị can, bị cáo về tội đặc biệt nghiêm trọng, tội rất nghiêm trọng; hoặc tội nghiêm trọng, tội ít nghiêm trọng mà Bộ luật Hình sự quy định hình phạt tù trên 02 năm khi có căn cứ xác định người đó bỏ trốn, tiếp tục phạm tội hoặc cản trở điều tra.
""",
    },
    {
        "doc_number": "92/2015/QH13",
        "title": "Bộ luật Tố tụng dân sự năm 2015",
        "doc_type": "Bộ luật",
        "field_sector": "Tố tụng - Tòa án",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2015, 11, 25),
        "effective_date": date(2016, 7, 1),
        "gazette_number": "Số 1249 + 1250",
        "gazette_date": date(2015, 12, 29),
        "status": "Còn hiệu lực",
        "replaced_documents": ["24/2004/QH11"],
        "related_documents": ["91/2015/QH13", "52/2014/QH13"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Thu-tuc-To-tung/Bo-luat-to-tung-dan-su-2015-296861.aspx",
        "summary": "Quy định những nguyên tắc cơ bản trong tố tụng dân sự; trình tự, thủ tục khởi kiện để Tòa án nhân dân giải quyết các vụ án về tranh chấp dân sự, hôn nhân và gia đình, kinh doanh, thương mại, lao động.",
        "raw_text": """
Chương III. THẨM QUYỀN CỦA TÒA ÁN VÀ CHỨNG MINH TRONG TỐ TỤNG DÂN SỰ

Điều 35. Thẩm quyền của Tòa án nhân dân cấp huyện
1. Tòa án nhân dân cấp huyện có thẩm quyền giải quyết theo thủ tục sơ thẩm những tranh chấp về dân sự, hôn nhân và gia đình, kinh doanh, thương mại và tranh chấp về lao động, trừ tranh chấp có đương sự hoặc tài sản ở nước ngoài.

Điều 91. Nghĩa vụ chứng minh
1. Đương sự có yêu cầu Tòa án bảo vệ quyền và lợi ích hợp pháp của mình phải thu thập, cung cấp, giao nộp cho Tòa án tài liệu, chứng cứ để chứng minh cho yêu cầu đó là có căn cứ và hợp pháp.
2. Đương sự phản đối yêu cầu của người khác đối với mình phải thể hiện bằng văn bản và phải thu thập, cung cấp, giao nộp cho Tòa án tài liệu, chứng cứ để chứng minh cho sự phản đối đó.
""",
    },
    {
        "doc_number": "15/2012/QH13",
        "title": "Luật Xử lý vi phạm hành chính năm 2012 (sửa đổi, bổ sung năm 2020)",
        "doc_type": "Luật",
        "field_sector": "An ninh - Trật tự - Hành chính",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Sinh Hùng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2012, 6, 20),
        "effective_date": date(2013, 7, 1),
        "gazette_number": "Số 459 + 460",
        "gazette_date": date(2012, 7, 25),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["67/2020/QH14", "168/2024/NĐ-CP", "144/2021/NĐ-CP"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Vi-pham-hanh-chinh/Luat-xu-ly-vi-pham-hanh-chinh-2012-142766.aspx",
        "summary": "Quy định về xử phạt vi phạm hành chính và các biện pháp xử lý hành chính; nguyên tắc, thẩm quyền, thủ tục, thời hiệu xử phạt vi phạm hành chính.",
        "raw_text": """
Chương I. NHỮNG QUY ĐỊNH CHUNG VỀ XỬ PHẠT VI PHẠM HÀNH CHÍNH

Điều 6. Thời hiệu xử phạt vi phạm hành chính
1. Thời hiệu xử phạt vi phạm hành chính là 01 năm, trừ các trường hợp vi phạm hành chính về kế toán, hóa đơn, thuế, bảo hiểm, chứng khoán, sở hữu trí tuệ, xây dựng, đất đai, môi trường thì thời hiệu xử phạt vi phạm hành chính là 02 năm.

Điều 58. Lập biên bản vi phạm hành chính
1. Khi phát hiện hành vi vi phạm hành chính thuộc lĩnh vực quản lý của mình, người có thẩm quyền đang thi hành công vụ phải kịp thời lập biên bản vi phạm hành chính, trừ trường hợp xử phạt không lập biên bản đối với hành vi phạt cảnh cáo hoặc phạt tiền đến 250.000 đồng đối với cá nhân.
""",
    },
    {
        "doc_number": "36/2024/QH15",
        "title": "Luật Trật tự, an toàn giao thông đường bộ năm 2024",
        "doc_type": "Luật",
        "field_sector": "Giao thông - Vận tải",
        "issuing_body": "Quốc hội",
        "signer_name": "Trần Thanh Mẫn",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2024, 6, 27),
        "effective_date": date(2025, 1, 1),
        "gazette_number": "Số 851 + 852",
        "gazette_date": date(2024, 8, 2),
        "status": "Còn hiệu lực",
        "replaced_documents": ["23/2008/QH12"],
        "related_documents": ["168/2024/NĐ-CP", "73/2024/TT-BCA"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Luat-Trat-tu-an-toan-giao-thong-duong-bo-2024-36-2024-QH15-588811.aspx",
        "summary": "Quy định về quy tắc giao thông đường bộ, phương tiện, người điều khiển phương tiện tham gia giao thông đường bộ, điểm của giấy phép lái xe (12 điểm) và giải quyết tai nạn giao thông.",
        "raw_text": """
Chương I. QUY TẮC VÀ HÀNH VI BỊ NGHIÊM CẤM TRONG GIAO THÔNG ĐƯỜNG BỘ

Điều 9. Các hành vi bị nghiêm cấm
1. Điều khiển phương tiện tham gia giao thông đường bộ mà trong máu hoặc hơi thở có nồng độ cồn; điều khiển phương tiện tham gia giao thông đường bộ mà trong cơ thể có chất ma túy hoặc chất kích thích khác mà pháp luật cấm sử dụng.
2. Điều khiển xe cơ giới chạy quá tốc độ quy định, giành đường, vượt ẩu; dùng tay cầm và sử dụng điện thoại hoặc thiết bị điện tử khác khi điều khiển phương tiện đang di chuyển trên đường bộ.

Điều 58. Điểm của giấy phép lái xe
1. Điểm của giấy phép lái xe được dùng để quản lý việc chấp hành pháp luật về trật tự, an toàn giao thông đường bộ của người lái xe trên hệ thống cơ sở dữ liệu, bao gồm 12 điểm.
2. Giấy phép lái xe chưa bị trừ hết điểm và không bị trừ điểm trong thời hạn 12 tháng từ ngày bị trừ điểm gần nhất thì được phục hồi đủ 12 điểm.
""",
    },
    {
        "doc_number": "27/2023/QH15",
        "title": "Luật Nhà ở năm 2023",
        "doc_type": "Luật",
        "field_sector": "Đất đai - Nhà ở",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2023, 11, 27),
        "effective_date": date(2024, 8, 1),
        "gazette_number": "Số 14 + 15",
        "gazette_date": date(2024, 1, 4),
        "status": "Còn hiệu lực",
        "replaced_documents": ["65/2014/QH13"],
        "related_documents": ["31/2024/QH15", "29/2023/QH15", "338/QĐ-TTg"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Bat-dong-san/Luat-Nha-o-2023-27-2023-QH15-523640.aspx",
        "summary": "Quy định về sở hữu, phát triển, quản lý vận hành, sử dụng nhà ở, giao dịch về nhà ở và quản lý nhà nước về nhà ở tại Việt Nam, bao gồm chung cư mini và nhà ở xã hội.",
        "raw_text": """
Chương VI. CHÍNH SÁCH VỀ NHÀ Ở XÃ HỘI

Điều 76. Đối tượng được hưởng chính sách hỗ trợ về nhà ở xã hội
1. Người có công với cách mạng, thân nhân liệt sĩ thuộc trường hợp được hỗ trợ cải thiện nhà ở; hộ gia đình nghèo, cận nghèo tại khu vực nông thôn và khu vực đô thị.
2. Người thu nhập thấp tại khu vực đô thị; công nhân, người lao động đang làm việc tại doanh nghiệp, hợp tác xã, liên hiệp hợp tác xã trong và ngoài khu công nghiệp; sĩ quan, quân nhân chuyên nghiệp, cán bộ, công chức, viên chức.

Điều 78. Điều kiện được hưởng chính sách hỗ trợ về nhà ở xã hội
1. Để được mua, thuê mua nhà ở xã hội thì đối tượng quy định tại Điều 76 phải đáp ứng điều kiện chưa có nhà ở thuộc sở hữu của mình tại tỉnh, thành phố trực thuộc trung ương nơi có dự án nhà ở xã hội và đáp ứng điều kiện về mức thu nhập theo quy định của Chính phủ.
""",
    },
    {
        "doc_number": "29/2023/QH15",
        "title": "Luật Kinh doanh bất động sản năm 2023",
        "doc_type": "Luật",
        "field_sector": "Đất đai - Nhà ở",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2023, 11, 28),
        "effective_date": date(2024, 8, 1),
        "gazette_number": "Số 25 + 26",
        "gazette_date": date(2024, 1, 6),
        "status": "Còn hiệu lực",
        "replaced_documents": ["66/2014/QH13"],
        "related_documents": ["31/2024/QH15", "27/2023/QH15"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Bat-dong-san/Luat-Kinh-doanh-bat-dong-san-2023-29-2023-QH15-523641.aspx",
        "summary": "Quy định về kinh doanh bất động sản, quyền và nghĩa vụ của tổ chức, cá nhân trong kinh doanh bất động sản, giới hạn mức tiền đặt cọc mua nhà ở hình thành trong tương lai tối đa 5%.",
        "raw_text": """
Chương III. KINH DOANH NHÀ Ở, CÔNG TRÌNH XÂY DỰNG HÌNH THÀNH TRONG TƯƠNG LAI

Điều 23. Nguyên tắc kinh doanh nhà ở, công trình xây dựng hình thành trong tương lai
1. Chủ đầu tư dự án bất động sản chỉ được thu tiền đặt cọc không quá 05% giá bán, cho thuê mua nhà ở, công trình xây dựng từ bên đặt cọc để mua, thuê mua khi nhà ở, công trình xây dựng đã có đủ các điều kiện đưa vào kinh doanh theo quy định của Luật này.
2. Thỏa thuận đặt cọc phải ghi rõ giá bán, cho thuê mua nhà ở, công trình xây dựng, phần diện tích sàn xây dựng trong công trình xây dựng.
""",
    },
    {
        "doc_number": "19/2023/QH15",
        "title": "Luật Bảo vệ quyền lợi người tiêu dùng năm 2023",
        "doc_type": "Luật",
        "field_sector": "Thương mại - Tiêu dùng",
        "issuing_body": "Quốc hội",
        "signer_name": "Vương Đình Huệ",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2023, 6, 20),
        "effective_date": date(2024, 7, 1),
        "gazette_number": "Số 847 + 848",
        "gazette_date": date(2023, 7, 25),
        "status": "Còn hiệu lực",
        "replaced_documents": ["59/2010/QH12"],
        "related_documents": ["91/2015/QH13"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Thuong-mai/Luat-Bao-ve-quyen-loi-nguoi-tieu-dung-2023-19-2023-QH15-513615.aspx",
        "summary": "Quy định về nguyên tắc, chính sách bảo vệ quyền lợi người tiêu dùng; quyền và nghĩa vụ của người tiêu dùng; trách nhiệm bảo hành, đổi trả hàng hóa bị lỗi và bảo vệ thông tin người tiêu dùng.",
        "raw_text": """
Chương II. TRÁCH NHIỆM CỦA TỔ CHỨC, CÁ NHÂN KINH DOANH ĐỐI VỚI NGƯỜI TIÊU DÙNG

Điều 30. Trách nhiệm bảo hành sản phẩm, hàng hóa, linh kiện, phụ kiện
1. Sản phẩm, hàng hóa, linh kiện, phụ kiện được bảo hành theo thỏa thuận của các bên hoặc bắt buộc bảo hành theo quy định của pháp luật.
2. Trong thời gian bảo hành, tổ chức, cá nhân kinh doanh phải thực hiện đổi sản phẩm, hàng hóa mới tương tự hoặc thu hồi sản phẩm, hàng hóa và trả lại tiền cho người tiêu dùng trong trường hợp đã thực hiện bảo hành sản phẩm, hàng hóa từ 03 lần trở lên trong thời hạn bảo hành mà vẫn không khắc phục được lỗi.
""",
    },
    {
        "doc_number": "38/2019/QH14",
        "title": "Luật Quản lý thuế năm 2019",
        "doc_type": "Luật",
        "field_sector": "Thuế - Phí - Lệ phí",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2019, 6, 13),
        "effective_date": date(2020, 7, 1),
        "gazette_number": "Số 559 + 560",
        "gazette_date": date(2019, 7, 16),
        "status": "Còn hiệu lực",
        "replaced_documents": ["78/2006/QH11"],
        "related_documents": ["126/2020/NĐ-CP", "4567/TCT-CS"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Thue-Phi-Le-Phi/Luat-quan-ly-thue-2019-38-2019-QH14-387595.aspx",
        "summary": "Quy định việc quản lý các loại thuế, các khoản thu khác thuộc ngân sách nhà nước; thời hạn nộp hồ sơ khai thuế, nộp thuế, hoàn thuế và mức tính tiền chậm nộp thuế.",
        "raw_text": """
Chương IV. KHAI THUẾ, TÍNH THUẾ VÀ NỘP THUẾ

Điều 44. Thời hạn nộp hồ sơ khai thuế
1. Thời hạn nộp hồ sơ khai thuế đối với loại thuế khai theo tháng chậm nhất là ngày thứ 20 của tháng tiếp theo tháng phát sinh nghĩa vụ thuế; đối với loại thuế khai theo quý chậm nhất là ngày cuối cùng của tháng đầu của quý tiếp theo quý phát sinh nghĩa vụ thuế.
2. Thời hạn nộp hồ sơ quyết toán thuế năm chậm nhất là ngày cuối cùng của tháng thứ 03 kể từ ngày kết thúc năm dương lịch đối với hồ sơ quyết toán thuế năm của doanh nghiệp; chậm nhất là ngày cuối cùng của tháng thứ 04 kể từ ngày kết thúc năm dương lịch đối với hồ sơ quyết toán thuế thu nhập cá nhân của cá nhân trực tiếp quyết toán thuế.

Điều 59. Xử lý đối với việc chậm nộp tiền thuế
1. Người nộp thuế chậm nộp tiền thuế so với thời hạn quy định thì phải nộp đủ tiền thuế và tiền chậm nộp theo mức bằng 0,03%/ngày tính trên số tiền thuế chậm nộp.
""",
    },
    {
        "doc_number": "04/2007/QH12",
        "title": "Luật Thuế thu nhập cá nhân năm 2007 (sửa đổi, bổ sung năm 2012, 2014)",
        "doc_type": "Luật",
        "field_sector": "Thuế - Phí - Lệ phí",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Phú Trọng",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2007, 11, 21),
        "effective_date": date(2009, 1, 1),
        "gazette_number": "Số 821 + 822",
        "gazette_date": date(2007, 12, 18),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["38/2019/QH14", "4567/TCT-CS"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Thue-Phi-Le-Phi/Luat-thue-thu-nhap-ca-nhan-2007-04-2007-QH12-59652.aspx",
        "summary": "Quy định về đối tượng nộp thuế, thu nhập chịu thuế, thu nhập được miễn thuế, giảm thuế và căn cứ tính thuế thu nhập cá nhân, mức giảm trừ gia cảnh cho người nộp thuế và người phụ thuộc.",
        "raw_text": """
Chương II. CĂN CỨ TÍNH THUẾ THU NHẬP CÁ NHÂN

Điều 19. Giảm trừ gia cảnh
1. Giảm trừ gia cảnh là số tiền được trừ vào thu nhập chịu thuế trước khi tính thuế đối với thu nhập từ kinh doanh, tiền lương, tiền công của đối tượng nộp thuế là cá nhân cư trú (hiện áp dụng mức giảm trừ đối với đối tượng nộp thuế là 11 triệu đồng/tháng, 132 triệu đồng/năm và mức giảm trừ đối với mỗi người phụ thuộc là 4,4 triệu đồng/tháng).
2. Người phụ thuộc là người mà đối tượng nộp thuế có trách nhiệm nuôi dưỡng, bao gồm con chưa thành niên, con bị khuyết tật không có khả năng lao động, vợ hoặc chồng hoặc cha mẹ ngoài độ tuổi lao động không có thu nhập hoặc có thu nhập bình quân tháng không vượt quá 1.000.000 đồng.
""",
    },
    {
        "doc_number": "36/2005/QH11",
        "title": "Luật Thương mại năm 2005",
        "doc_type": "Luật",
        "field_sector": "Doanh nghiệp - Thương mại",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Văn An",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2005, 6, 14),
        "effective_date": date(2006, 1, 1),
        "gazette_number": "Số 17 + 18",
        "gazette_date": date(2005, 7, 10),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["91/2015/QH13", "59/2020/QH14"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Thuong-mai/Luat-Thuong-mai-2005-36-2005-QH11-2633.aspx",
        "summary": "Quy định về hoạt động thương mại, mua bán hàng hóa, cung ứng dịch vụ, xúc tiến thương mại và các chế tài trong thương mại (phạt vi phạm hợp đồng tối đa 8%, bồi thường thiệt hại).",
        "raw_text": """
Chương VII. CHẾ TÀI TRONG THƯƠNG MẠI VÀ GIẢI QUYẾT TRANH CHẤP

Điều 301. Mức phạt vi phạm hợp đồng thương mại
1. Mức phạt đối với vi phạm nghĩa vụ hợp đồng hoặc tổng mức phạt đối với nhiều vi phạm do các bên thỏa thuận trong hợp đồng, nhưng không quá 08% giá trị phần nghĩa vụ hợp đồng bị vi phạm, trừ trường hợp phạt vi phạm đối với kết quả giám định sai.
""",
    },
    {
        "doc_number": "61/2020/QH14",
        "title": "Luật Đầu tư năm 2020",
        "doc_type": "Luật",
        "field_sector": "Doanh nghiệp - Đầu tư",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2020, 6, 17),
        "effective_date": date(2021, 1, 1),
        "gazette_number": "Số 691 + 692",
        "gazette_date": date(2020, 7, 16),
        "status": "Còn hiệu lực",
        "replaced_documents": ["67/2014/QH13"],
        "related_documents": ["59/2020/QH14"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Dau-tu/Luat-Dau-tu-so-61-2020-QH14-321051.aspx",
        "summary": "Quy định về hoạt động đầu tư kinh doanh tại Việt Nam và hoạt động đầu tư kinh doanh từ Việt Nam ra nước ngoài; ngành nghề cấm đầu tư kinh doanh (bao gồm kinh doanh dịch vụ đòi nợ, ma túy, pháo nổ) và ngành nghề đầu tư kinh doanh có điều kiện.",
        "raw_text": """
Chương I. NGÀNH, NGHỀ CẤM ĐẦU TƯ KINH DOANH VÀ KINH DOANH CÓ ĐIỀU KIỆN

Điều 6. Ngành, nghề cấm đầu tư kinh doanh
1. Cấm các hoạt động đầu tư kinh doanh sau đây: kinh doanh các chất ma túy; kinh doanh các loại hóa chất, khoáng vật độc hại; kinh doanh mẫu vật các loài thực vật, động vật hoang dã nguy cấp; kinh doanh mại dâm; mua, bán người, mô, xác, bộ phận cơ thể người, bào thai người; hoạt động kinh doanh liên quan đến sinh sản vô tính trên người; kinh doanh pháo nổ; kinh doanh dịch vụ đòi nợ.
""",
    },
    {
        "doc_number": "24/2018/QH14",
        "title": "Luật An ninh mạng năm 2018",
        "doc_type": "Luật",
        "field_sector": "Công nghệ thông tin - An ninh",
        "issuing_body": "Quốc hội",
        "signer_name": "Nguyễn Thị Kim Ngân",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2018, 6, 12),
        "effective_date": date(2019, 1, 1),
        "gazette_number": "Số 785 + 786",
        "gazette_date": date(2018, 7, 16),
        "status": "Còn hiệu lực",
        "replaced_documents": [],
        "related_documents": ["100/2015/QH13"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Cong-nghe-thong-tin/Luat-an-ninh-mang-2018-351416.aspx",
        "summary": "Quy định về hoạt động bảo vệ an ninh quốc gia và bảo đảm trật tự, an toàn xã hội trên không gian mạng; nghiêm cấm đăng tải thông tin sai sự thật, vu khống, xúc phạm danh dự nhân phẩm hoặc lừa đảo chiếm đoạt tài sản trên mạng.",
        "raw_text": """
Chương I. NHỮNG QUY ĐỊNH CHUNG VỀ AN NINH MẠNG

Điều 8. Các hành vi bị nghiêm cấm về an ninh mạng
1. Nghiêm cấm sử dụng không gian mạng để thực hiện hành vi thông tin sai sự thật gây hoang mang trong Nhân dân, gây thiệt hại cho hoạt động kinh tế - xã hội, gây khó khăn cho hoạt động của cơ quan nhà nước hoặc người thi hành công vụ, xâm phạm quyền và lợi ích hợp pháp của cơ quan, tổ chức, cá nhân khác.
2. Nghiêm cấm hành vi chiếm đoạt tài sản, tổ chức đánh bạc, đánh bạc qua mạng Internet, trộm cắp thông tin thẻ tín dụng, tài khoản ngân hàng hoặc xúc phạm nghiêm trọng danh dự, uy tín, nhân phẩm của người khác trên mạng xã hội.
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
        "gazette_number": "Số 10 + 11",
        "gazette_date": date(2024, 1, 3),
        "status": "Còn hiệu lực",
        "replaced_documents": ["59/2014/QH13"],
        "related_documents": ["73/2024/TT-BCA"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Quyen-dan-su/Luat-Can-cuoc-2023-26-2023-QH15-555511.aspx",
        "summary": "Quy định về Cơ sở dữ liệu quốc gia về dân cư, Cơ sở dữ liệu căn cước; thẻ căn cước, căn cước điện tử (VNeID); độ tuổi cấp đổi thẻ căn cước khi đủ 14 tuổi, 25 tuổi, 40 tuổi và 60 tuổi.",
        "raw_text": """
Chương III. THẺ CĂN CƯỚC VÀ CĂN CƯỚC ĐIỆN TỬ

Điều 21. Độ tuổi cấp đổi thẻ căn cước
1. Công dân Việt Nam đã được cấp thẻ căn cước phải thực hiện thủ tục cấp đổi thẻ căn cước khi đủ 14 tuổi, 25 tuổi, 40 tuổi và 60 tuổi.
2. Thẻ căn cước đã được cấp, cấp đổi, cấp lại trong thời hạn 02 năm trước độ tuổi cấp đổi thẻ căn cước quy định tại khoản 1 Điều này có giá trị sử dụng đến tuổi cấp đổi thẻ căn cước tiếp theo.

Điều 31. Căn cước điện tử
1. Mỗi công dân Việt Nam được cấp 01 căn cước điện tử thông qua tài khoản định danh điện tử trên ứng dụng định danh quốc gia (VNeID); căn cước điện tử có giá trị chứng minh về căn cước và thông tin khác đã được tích hợp vào căn cước điện tử để thực hiện thủ tục hành chính, dịch vụ công và các giao dịch dân sự.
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
        "gazette_number": "Số 915 + 916",
        "gazette_date": date(2022, 12, 15),
        "status": "Còn hiệu lực",
        "replaced_documents": ["02/2007/QH12"],
        "related_documents": ["52/2014/QH13", "144/2021/NĐ-CP"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Van-hoa-Xa-hoi/Luat-Phong-chong-bao-luc-gia-dinh-2022-13-2022-QH15-505121.aspx",
        "summary": "Quy định về phòng ngừa, ngăn chặn, bảo vệ, hỗ trợ, xử lý vi phạm trong phòng, chống bạo lực gia đình; biện pháp cấm tiếp xúc và bảo vệ nạn nhân bạo lực gia đình.",
        "raw_text": """
Chương I. CÁC HÀNH VI BẠO LỰC GIA ĐÌNH VÀ BIỆN PHÁP NGĂN CHẶN

Điều 3. Hành vi bạo lực gia đình
1. Hành vi bạo lực gia đình bao gồm: hành hạ, ngược đãi, đánh đập, đe dọa hoặc hành vi cố ý khác xâm hại đến sức khỏe, tính mạng; lăng mạ, chì chiết hoặc hành vi cố ý khác xúc phạm danh dự, nhân phẩm; cưỡng ép quan hệ tình dục; kiểm soát tài sản, thu nhập nhằm tạo tình trạng lệ thuộc về mặt tài chính; cưỡng ép thành viên gia đình ra khỏi chỗ ở hợp pháp trái pháp luật.

Điều 25. Cấm tiếp xúc theo quyết định của Chủ tịch Ủy ban nhân dân cấp xã
1. Chủ tịch Ủy ban nhân dân cấp xã nơi xảy ra hành vi bạo lực gia đình quyết định áp dụng biện pháp cấm tiếp xúc trong thời hạn không quá 03 ngày khi có yêu cầu của người bị bạo lực gia đình và hành vi bạo lực gia đình gây tổn hại hoặc đe dọa gây tổn hại đến sức khỏe, tính mạng của người bị bạo lực.
""",
    },
    {
        "doc_number": "126/2020/NĐ-CP",
        "title": "Nghị định quy định chi tiết một số điều của Luật Quản lý thuế",
        "doc_type": "Nghị định",
        "field_sector": "Thuế - Phí - Lệ phí",
        "issuing_body": "Chính phủ",
        "signer_name": "Nguyễn Xuân Phúc",
        "signer_title": "Thủ tướng Chính phủ",
        "issued_date": date(2020, 10, 19),
        "effective_date": date(2020, 12, 5),
        "gazette_number": "Số 1021 + 1022",
        "gazette_date": date(2020, 11, 2),
        "status": "Còn hiệu lực",
        "replaced_documents": ["83/2013/NĐ-CP"],
        "related_documents": ["38/2019/QH14", "4567/TCT-CS"],
        "source_url": "https://thuvienphapluat.vn/van-ban/Thue-Phi-Le-Phi/Nghi-dinh-126-2020-ND-CP-huong-dan-Luat-Quan-ly-thue-455733.aspx",
        "summary": "Quy định chi tiết về đăng ký thuế, khai thuế theo tháng và theo quý đối với thuế giá trị gia tăng và thuế thu nhập cá nhân, ấn định thuế và cưỡng chế thi hành quyết định hành chính về quản lý thuế.",
        "raw_text": """
Chương II. KHAI THUẾ, TÍNH THUẾ

Điều 9. Tiêu chí khai thuế theo quý đối với thuế giá trị gia tăng và thuế thu nhập cá nhân
1. Người nộp thuế thuộc diện khai thuế giá trị gia tăng theo tháng nếu có tổng doanh thu bán hàng hóa và cung cấp dịch vụ của năm trước liền kề từ 50 tỷ đồng trở xuống thì được khai thuế giá trị gia tăng theo quý.
2. Người nộp thuế thuộc diện khai thuế thu nhập cá nhân theo tháng nếu đủ điều kiện khai thuế giá trị gia tăng theo quý tại khoản 1 Điều này thì được lựa chọn khai thuế thu nhập cá nhân theo quý.
""",
    },
    {
        "doc_number": "26/2026/TT-BNV",
        "title": "Thông tư số 26/2026/TT-BNV Quy định về tạo lập dữ liệu và quản lý, sử dụng cơ sở dữ liệu về người có công với cách mạng",
        "doc_type": "Thông tư",
        "field_sector": "Lao động - Thương binh và Xã hội",
        "issuing_body": "Bộ Nội vụ",
        "signer_name": "Phạm Thị Thanh Trà",
        "signer_title": "Bộ trưởng",
        "issued_date": date(2026, 10, 15),
        "effective_date": date(2026, 12, 29),
        "gazette_number": "CSDL Quốc gia",
        "gazette_date": date(2026, 10, 25),
        "status": "Chưa có hiệu lực",
        "replaced_documents": [],
        "related_documents": ["02/2020/UBTVQH14", "131/2021/NĐ-CP"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=188101",
        "summary": "Quy định chi tiết về việc tạo lập, chuẩn hóa, cập nhật, kết nối, chia sẻ và quản lý, sử dụng cơ sở dữ liệu quốc gia về người có công với cách mạng.",
        "raw_text": """
Chương I. QUY ĐỊNH CHUNG

Điều 1. Phạm vi điều chỉnh và đối tượng áp dụng
1. Thông tư này quy định về việc tạo lập dữ liệu, cập nhật, khai thác, kết nối, chia sẻ và quản lý, sử dụng cơ sở dữ liệu về người có công với cách mạng trên phạm vi toàn quốc.
2. Thông tư này áp dụng đối với cơ quan quản lý nhà nước, cán bộ, công chức thực hiện công tác quản lý hồ sơ người có công với cách mạng và các cơ quan, tổ chức, cá nhân có liên quan.

Điều 4. Tạo lập và chuẩn hóa dữ liệu hồ sơ người có công
1. Dữ liệu hồ sơ điện tử của người có công với cách mạng được tạo lập từ hồ sơ gốc đang quản lý tại địa phương, bảo đảm đồng bộ với Cơ sở dữ liệu quốc gia về dân cư và định danh điện tử.
2. Mỗi hồ sơ người có công được gắn mã định danh duy nhất phục vụ tra cứu chế độ ưu đãi, trợ cấp hằng tháng và điều dưỡng phục hồi sức khỏe.
""",
    },
    {
        "doc_number": "389/2026/NĐ-CP",
        "title": "Nghị định số 389/2026/NĐ-CP Quy định về xử phạt vi phạm hành chính trong lĩnh vực kinh doanh xổ số",
        "doc_type": "Nghị định",
        "field_sector": "Tài chính - Ngân hàng",
        "issuing_body": "Chính phủ",
        "signer_name": "Hồ Đức Phớc",
        "signer_title": "Phó Thủ tướng Chính phủ",
        "issued_date": date(2026, 10, 14),
        "effective_date": date(2026, 12, 30),
        "gazette_number": "CSDL Quốc gia",
        "gazette_date": date(2026, 10, 26),
        "status": "Chưa có hiệu lực",
        "replaced_documents": ["98/2013/NĐ-CP"],
        "related_documents": ["30/2007/NĐ-CP", "122/2021/NĐ-CP"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=188102",
        "summary": "Quy định hành vi vi phạm hành chính, hình thức xử phạt, mức xử phạt, biện pháp khắc phục hậu quả và thẩm quyền xử phạt vi phạm hành chính trong lĩnh vực kinh doanh xổ số.",
        "raw_text": """
Chương I. HÀNH VI VI PHẠM HÀNH CHÍNH, HÌNH THỨC VÀ MỨC XỬ PHẠT

Điều 5. Vi phạm quy định về phát hành và phân phối vé xổ số
1. Phạt tiền từ 20.000.000 đồng đến 40.000.000 đồng đối với hành vi phân phối vé xổ số không đúng địa bàn, khu vực hoặc bán vé xổ số qua mạng Internet, ứng dụng trung gian khi chưa được cơ quan nhà nước có thẩm quyền cấp phép.
2. Phạt tiền từ 60.000.000 đồng đến 100.000.000 đồng đối với hành vi in, phát hành vé xổ số vượt hạn mức doanh số phát hành hoặc làm sai lệch kết quả quay số mở thưởng.

Điều 9. Vi phạm quy định về trả thưởng xổ số
1. Phạt tiền từ 30.000.000 đồng đến 50.000.000 đồng đối với doanh nghiệp kinh doanh xổ số kéo dài thời gian trả thưởng quá thời hạn quy định hoặc tiết lộ thông tin bí mật của người trúng thưởng khi chưa được sự đồng ý của người đó.
""",
    },
    {
        "doc_number": "131/2026/TT-BQP",
        "title": "Thông tư số 131/2026/TT-BQP Quy định về đào tạo, sát hạch, cấp giấy phép lái xe quân sự; bồi dưỡng kiến thức pháp luật về giao thông đường bộ cho người điều khiển xe máy chuyên dùng thuộc phạm vi quản lý của Bộ Quốc phòng",
        "doc_type": "Thông tư",
        "field_sector": "Giao thông - Quốc phòng",
        "issuing_body": "Bộ Quốc phòng",
        "signer_name": "Phan Văn Giang",
        "signer_title": "Bộ trưởng Bộ Quốc phòng",
        "issued_date": date(2026, 9, 14),
        "effective_date": date(2026, 12, 30),
        "gazette_number": "CSDL Quốc gia",
        "gazette_date": date(2026, 9, 28),
        "status": "Chưa có hiệu lực",
        "replaced_documents": ["170/2021/TT-BQP"],
        "related_documents": ["36/2024/QH15", "168/2024/NĐ-CP"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=188103",
        "summary": "Quy định tiêu chuẩn, chương trình đào tạo, quy trình sát hạch, cấp, đổi, thu hồi giấy phép lái xe quân sự và chứng chỉ bồi dưỡng kiến thức pháp luật về giao thông đường bộ cho người điều khiển xe máy chuyên dùng trong Quân đội.",
        "raw_text": """
Chương I. QUY ĐỊNH CHUNG VÀ HẠNG GIẤY PHÉP LÁI XE QUÂN SỰ

Điều 3. Phân hạng giấy phép lái xe quân sự
1. Giấy phép lái xe quân sự được cấp cho quân nhân, công nhân và viên chức quốc phòng điều khiển xe cơ giới quân sự tham gia giao thông đường bộ phù hợp với phân hạng phương tiện theo Luật Trật tự, an toàn giao thông đường bộ.
2. Người điều khiển xe máy chuyên dùng thuộc phạm vi quản lý của Bộ Quốc phòng phải có chứng chỉ bồi dưỡng kiến thức pháp luật về giao thông đường bộ và bằng hoặc chứng chỉ điều khiển xe máy chuyên dùng.

Điều 12. Cấp, đổi và quản lý giấy phép lái xe quân sự
1. Quân nhân có giấy phép lái xe quân sự còn thời hạn sử dụng khi phục viên, xuất ngũ, chuyển ngành được làm thủ tục đổi sang giấy phép lái xe dân sự tương ứng theo quy định của pháp luật về trật tự, an toàn giao thông đường bộ.
""",
    },
    {
        "doc_number": "73/2025/QH15",
        "title": "Luật Nhà giáo",
        "doc_type": "Luật",
        "field_sector": "Giáo dục - Đào tạo",
        "issuing_body": "Quốc hội",
        "signer_name": "Trần Thanh Mẫn",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2026, 6, 16),
        "effective_date": date(2027, 1, 1),
        "gazette_number": "Số 812 + 813",
        "gazette_date": date(2026, 7, 10),
        "status": "Chưa có hiệu lực",
        "replaced_documents": [],
        "related_documents": ["43/2019/QH14", "45/2019/QH14"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=188104",
        "summary": "Quy định về vị trí, vai trò, quyền, nghĩa vụ của nhà giáo; chức danh, chuẩn nghề nghiệp nhà giáo; tuyển dụng, sử dụng, chế độ tiền lương, phụ cấp và chính sách tôn vinh, bảo vệ nhà giáo.",
        "raw_text": """
Chương I. NHỮNG QUY ĐỊNH CHUNG VỀ NHÀ GIÁO

Điều 8. Quyền của nhà giáo và bảo vệ danh dự, nhân phẩm nhà giáo
1. Nhà giáo được giảng dạy theo chuyên môn đào tạo, được bảo đảm điều kiện làm việc, an toàn nghề nghiệp và được tôn trọng, bảo vệ nhân phẩm, danh dự, thân thể trong hoạt động nghề nghiệp.
2. Nghiêm cấm tổ chức, cá nhân có hành vi xúc phạm danh dự, nhân phẩm, xâm phạm thân thể nhà giáo hoặc đăng tải, phát tán thông tin sai sự thật ảnh hưởng đến uy tín của nhà giáo khi chưa có kết luận chính thức của cơ quan có thẩm quyền.

Điều 27. Tiền lương và chính sách đãi ngộ đối với nhà giáo
1. Lương của nhà giáo trong cơ sở giáo dục công lập được xếp cao nhất trong hệ thống thang bậc lương hành chính sự nghiệp; nhà giáo được hưởng phụ cấp ưu đãi nghề và các phụ cấp khác theo tính chất công việc, theo vùng.
2. Nhà giáo giáo dục mầm non nếu có nguyện vọng thì có thể nghỉ hưu ở tuổi thấp hơn tuổi nghỉ hưu của người lao động trong điều kiện bình thường nhưng không quá 05 tuổi và không bị trừ tỷ lệ lương hưu do nghỉ hưu trước tuổi khi đã đóng bảo hiểm xã hội đủ 20 năm trở lên.
""",
    },
    {
        "doc_number": "71/2025/QH15",
        "title": "Luật Công nghiệp công nghệ số",
        "doc_type": "Luật",
        "field_sector": "Công nghệ thông tin - Chuyển đổi số",
        "issuing_body": "Quốc hội",
        "signer_name": "Trần Thanh Mẫn",
        "signer_title": "Chủ tịch Quốc hội",
        "issued_date": date(2026, 6, 14),
        "effective_date": date(2027, 1, 1),
        "gazette_number": "Số 820 + 821",
        "gazette_date": date(2026, 7, 12),
        "status": "Chưa có hiệu lực",
        "replaced_documents": [],
        "related_documents": ["20/2023/QH15", "60/2024/QH15"],
        "source_url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=188105",
        "summary": "Quy định về phát triển công nghiệp công nghệ số, công nghiệp bán dẫn, hệ thống trí tuệ nhân tạo (AI), tài sản số, khu công nghệ số tập trung và cơ chế thử nghiệm có kiểm soát (Sandbox).",
        "raw_text": """
Chương II. TÀI SẢN SỐ VÀ TRÍ TUỆ NHÂN TẠO

Điều 14. Quản lý tài sản số và tài sản mã hóa
1. Tài sản số là tài sản theo quy định của Bộ luật Dân sự, được thể hiện dưới dạng dữ liệu số do hệ thống thông tin tạo ra, phát hành, lưu trữ, chuyển giao và xác thực quyền sở hữu trên môi trường điện tử.
2. Tổ chức cung cấp dịch vụ tài sản số tại Việt Nam phải tuân thủ quy định về an toàn thông tin mạng, phòng chống rửa tiền, bảo vệ quyền lợi người tiêu dùng và nghĩa vụ thuế theo quy định của pháp luật.

Điều 22. Phát triển và ứng dụng hệ thống trí tuệ nhân tạo có trách nhiệm
1. Hệ thống trí tuệ nhân tạo có mức độ rủi ro cao ảnh hưởng đến quyền, lợi ích hợp pháp của tổ chức, cá nhân phải được đánh giá sự phù hợp và gắn nhãn nhận diện nội dung do trí tuệ nhân tạo tạo ra trước khi đưa vào lưu thông.
""",
    },
]


async def ensure_tvpl_schema_columns(conn: asyncpg.Connection) -> None:
    """Đảm bảo bảng legal_documents và các chỉ mục hiệu năng cao cho kho dữ liệu lớn đã sẵn sàng."""
    alter_statements = [
        "ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS field_sector VARCHAR(150) DEFAULT 'Tổng hợp';",
        "ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS signer_name VARCHAR(150);",
        "ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS signer_title VARCHAR(150);",
        "ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS expiration_date DATE;",
        "ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS gazette_number VARCHAR(100);",
        "ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS gazette_date DATE;",
        "ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS replaced_documents TEXT[] NOT NULL DEFAULT '{}';",
        "ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS related_documents TEXT[] NOT NULL DEFAULT '{}';",
        "ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS source_url TEXT;",
        "CREATE INDEX IF NOT EXISTS idx_legal_clauses_doc_id ON legal_clauses (document_id);",
        "CREATE INDEX IF NOT EXISTS idx_legal_clauses_null_embedding ON legal_clauses (id) WHERE embedding IS NULL;",
        "ALTER TABLE legal_documents ADD COLUMN IF NOT EXISTS title_tsv tsvector;",
        """
        CREATE OR REPLACE FUNCTION update_legal_documents_title_tsv()
        RETURNS trigger AS $$
        BEGIN
            NEW.title_tsv := to_tsvector('simple', unaccent(coalesce(NEW.title, '') || ' ' || coalesce(NEW.doc_number, '')));
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """,
        "DROP TRIGGER IF EXISTS trg_legal_documents_title_tsv ON legal_documents;",
        """
        CREATE TRIGGER trg_legal_documents_title_tsv
        BEFORE INSERT OR UPDATE OF title, doc_number
        ON legal_documents
        FOR EACH ROW
        EXECUTE FUNCTION update_legal_documents_title_tsv();
        """,
        "CREATE INDEX IF NOT EXISTS idx_legal_documents_title_tsv ON legal_documents USING GIN (title_tsv);",
        "CREATE INDEX IF NOT EXISTS idx_legal_documents_doc_type_status ON legal_documents (doc_type, status);",
    ]
    for stmt in alter_statements:
        await conn.execute(stmt)
    await conn.execute(
        """
        UPDATE legal_documents
        SET title_tsv = to_tsvector('simple', unaccent(coalesce(title, '') || ' ' || coalesce(doc_number, '')))
        WHERE title_tsv IS NULL;
        """
    )


async def insert_document_and_clauses(
    conn: asyncpg.Connection,
    doc_meta: Dict[str, object],
    parsed_clauses: List[ParsedClause],
    embeddings: List[List[float]] | None = None,
) -> int:
    """
    Lưu thông tin thuộc tính văn bản và ghi hàng loạt (Bulk Insert executemany) toàn bộ danh sách Khoản vào PostgreSQL.
    Hỗ trợ chế độ Nạp Siêu Tốc 2 Pha:
    - Pha 1 (`embeddings=None`): Nạp tức thì 100% toàn văn Điều/Khoản + thẻ dẫn chiếu + chỉ mục từ khóa `tsvector` (tra cứu được ngay lập tức).
    - Pha 2: Tiến trình ngầm điền vector `BAAI/bge-m3` 1024 chiều cho các khoản `embedding IS NULL` mà không làm nghẽn luồng nạp.
    """
    safe_doc_number = str(doc_meta.get("doc_number") or "VBPL-UNKNOWN").strip()[:100]
    safe_title = str(doc_meta.get("title") or safe_doc_number).strip()
    safe_doc_type = str(doc_meta.get("doc_type") or "Văn bản pháp luật").strip()[:50]
    safe_field_sector = str(doc_meta.get("field_sector") or "Tổng hợp").strip()[:150]
    safe_issuing_body = str(doc_meta.get("issuing_body") or "Cơ quan Nhà nước").strip()[:255]
    safe_signer_name = (
        str(doc_meta["signer_name"]).strip()[:150]
        if doc_meta.get("signer_name")
        else None
    )
    safe_signer_title = (
        str(doc_meta["signer_title"]).strip()[:150]
        if doc_meta.get("signer_title")
        else None
    )
    safe_gazette_number = (
        str(doc_meta["gazette_number"]).strip()[:100]
        if doc_meta.get("gazette_number")
        else None
    )
    safe_status = str(doc_meta.get("status") or "Còn hiệu lực").strip()[:50]

    doc_id: int = await conn.fetchval(
        """
        INSERT INTO legal_documents (
            doc_number,
            title,
            doc_type,
            field_sector,
            issuing_body,
            signer_name,
            signer_title,
            issued_date,
            effective_date,
            expiration_date,
            gazette_number,
            gazette_date,
            status,
            replaced_documents,
            related_documents,
            source_url,
            summary
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17)
        ON CONFLICT (doc_number) DO UPDATE
        SET title = EXCLUDED.title,
            doc_type = EXCLUDED.doc_type,
            field_sector = COALESCE(NULLIF(EXCLUDED.field_sector, 'Tổng hợp'), legal_documents.field_sector),
            issuing_body = EXCLUDED.issuing_body,
            signer_name = COALESCE(EXCLUDED.signer_name, legal_documents.signer_name),
            signer_title = COALESCE(EXCLUDED.signer_title, legal_documents.signer_title),
            issued_date = EXCLUDED.issued_date,
            effective_date = EXCLUDED.effective_date,
            expiration_date = COALESCE(EXCLUDED.expiration_date, legal_documents.expiration_date),
            gazette_number = COALESCE(EXCLUDED.gazette_number, legal_documents.gazette_number),
            gazette_date = COALESCE(EXCLUDED.gazette_date, legal_documents.gazette_date),
            status = EXCLUDED.status,
            replaced_documents = CASE WHEN cardinality(EXCLUDED.replaced_documents) > 0 THEN EXCLUDED.replaced_documents ELSE legal_documents.replaced_documents END,
            related_documents = CASE WHEN cardinality(EXCLUDED.related_documents) > 0 THEN EXCLUDED.related_documents ELSE legal_documents.related_documents END,
            source_url = COALESCE(EXCLUDED.source_url, legal_documents.source_url),
            summary = EXCLUDED.summary
        RETURNING id;
        """,
        safe_doc_number,
        safe_title,
        safe_doc_type,
        safe_field_sector,
        safe_issuing_body,
        safe_signer_name,
        safe_signer_title,
        doc_meta["issued_date"],
        doc_meta["effective_date"],
        doc_meta.get("expiration_date"),
        safe_gazette_number,
        doc_meta.get("gazette_date"),
        safe_status,
        doc_meta.get("replaced_documents", []),
        doc_meta.get("related_documents", []),
        doc_meta.get("source_url"),
        str(doc_meta.get("summary") or safe_title),
    )

    # Bảo toàn lịch sử sửa đổi (previous_version_text) nếu văn bản trích lược cũ đang được nâng cấp lên bản toàn văn đầy đủ
    prev_rows = await conn.fetch(
        """
        SELECT article_number, clause_number, previous_version_text
        FROM legal_clauses
        WHERE document_id = $1 AND previous_version_text IS NOT NULL;
        """,
        doc_id,
    )
    preserved_prev_map: Dict[Tuple[int, int], str] = {
        (int(r["article_number"]), int(r["clause_number"])): str(r["previous_version_text"])
        for r in prev_rows
    }

    await conn.execute("DELETE FROM legal_clauses WHERE document_id = $1;", doc_id)

    batch_records = []
    for idx, clause in enumerate(parsed_clauses):
        vec = embeddings[idx] if (embeddings is not None and idx < len(embeddings)) else None
        vec_literal = vector_to_pg_literal(vec) if vec is not None else None
        safe_ch_num = str(clause.chapter_number or "Chương I").strip()[:50]
        safe_ch_title = str(clause.chapter_title or "Quy định chung").strip()
        safe_art_num = max(1, min(99999, int(clause.article_number)))
        safe_art_title = str(clause.article_title or f"Điều {safe_art_num}").strip()
        safe_clause_num = max(1, min(99999, int(clause.clause_number)))
        safe_content_raw = str(clause.content_raw or "").strip()[:30000]
        safe_content_html = str(clause.content_html or safe_content_raw).strip()[:45000]
        prev_text = clause.previous_version_text or preserved_prev_map.get((safe_art_num, safe_clause_num))
        batch_records.append(
            (
                doc_id,
                safe_ch_num,
                safe_ch_title,
                safe_art_num,
                safe_art_title,
                safe_clause_num,
                safe_content_raw,
                safe_content_html,
                prev_text,
                vec_literal,
            )
        )

    if batch_records:
        await conn.executemany(
            """
            INSERT INTO legal_clauses (
                document_id,
                chapter_number,
                chapter_title,
                article_number,
                article_title,
                clause_number,
                content_raw,
                content_html,
                previous_version_text,
                embedding
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, ($10::text)::vector(1024))
            ON CONFLICT (document_id, article_number, clause_number) DO UPDATE SET
                chapter_number = EXCLUDED.chapter_number,
                chapter_title = EXCLUDED.chapter_title,
                article_title = EXCLUDED.article_title,
                content_raw = EXCLUDED.content_raw,
                content_html = EXCLUDED.content_html,
                previous_version_text = COALESCE(EXCLUDED.previous_version_text, legal_clauses.previous_version_text),
                embedding = COALESCE(EXCLUDED.embedding, legal_clauses.embedding);
            """,
            batch_records,
        )

    return doc_id


async def seed_database() -> None:
    """Hàm chính thực thi toàn bộ quy trình bóc tách văn bản, sinh vector BAAI/bge-m3 và nạp vào PostgreSQL."""
    logger.info("Bắt đầu quy trình nạp dữ liệu mẫu cho Smart Legal Search & Research Platform...")

    # 1. Phân tích cú pháp 2 văn bản pháp luật qua parser.py
    labor_clauses = parse_legal_document_text(
        raw_document_text=LABOR_CODE_2019_TEXT,
        doc_number="45/2019/QH14",
        previous_versions_map=LABOR_CODE_PREVIOUS_VERSIONS,
    )
    decree_168_clauses = parse_legal_document_text(
        raw_document_text=DECREE_168_2024_TEXT,
        doc_number="168/2024/NĐ-CP",
        previous_versions_map=DECREE_168_PREVIOUS_VERSIONS,
    )

    logger.info(
        "Đã bóc tách thành công: Bộ luật Lao động 2019 (%d khoản), Nghị định 168/2024/NĐ-CP (%d khoản).",
        len(labor_clauses),
        len(decree_168_clauses),
    )

    # 2. Tạo chuỗi ngữ cảnh đầy đủ cho từng Khoản để sinh vector BAAI/bge-m3 chất lượng cao
    embedder = get_embedder()

    labor_texts_for_embed = [
        f"Bộ luật Lao động 2019 (45/2019/QH14) - {c.chapter_number} {c.chapter_title} - "
        f"Điều {c.article_number}. {c.article_title} - Khoản {c.clause_number}: {c.content_raw}"
        for c in labor_clauses
    ]
    decree_texts_for_embed = [
        f"Nghị định 168/2024/NĐ-CP xử phạt vi phạm giao thông đường bộ - {c.chapter_number} {c.chapter_title} - "
        f"Điều {c.article_number}. {c.article_title} - Khoản {c.clause_number}: {c.content_raw}"
        for c in decree_168_clauses
    ]

    logger.info("Đang sinh vector 1024 chiều bằng mô hình BAAI/bge-m3...")
    labor_embeddings = embedder.encode_batch(labor_texts_for_embed)
    decree_embeddings = embedder.encode_batch(decree_texts_for_embed)

    # 3. Kết nối PostgreSQL và nạp dữ liệu trong Transaction
    logger.info("Đang kết nối tới PostgreSQL tại %s...", DATABASE_URL)
    conn = await asyncpg.connect(dsn=DATABASE_URL)
    try:
        await ensure_tvpl_schema_columns(conn)
        async with conn.transaction():
            labor_doc_meta = {
                "doc_number": "45/2019/QH14",
                "title": "Bộ luật Lao động năm 2019",
                "doc_type": "Bộ luật",
                "field_sector": "Lao động - Tiền lương",
                "issuing_body": "Quốc hội",
                "signer_name": "Nguyễn Thị Kim Ngân",
                "signer_title": "Chủ tịch Quốc hội",
                "issued_date": date(2019, 11, 20),
                "effective_date": date(2021, 1, 1),
                "gazette_number": "Số 993 + 994",
                "gazette_date": date(2019, 12, 26),
                "status": "Còn hiệu lực",
                "replaced_documents": ["10/2012/QH13"],
                "related_documents": ["145/2020/NĐ-CP", "10/2020/TT-BLĐTBXH"],
                "source_url": "https://thuvienphapluat.vn/van-ban/Lao-dong-Tien-luong/Bo-Luat-lao-dong-2019-333670.aspx",
                "summary": (
                    "Quy định tiêu chuẩn lao động; quyền, nghĩa vụ, trách nhiệm của người lao động, "
                    "người sử dụng lao động, giao kết hợp đồng lao động, thử việc, đơn phương chấm dứt hợp đồng "
                    "và xử lý kỷ luật lao động."
                ),
            }
            labor_doc_id = await insert_document_and_clauses(
                conn, labor_doc_meta, labor_clauses, labor_embeddings
            )

            decree_doc_meta = {
                "doc_number": "168/2024/NĐ-CP",
                "title": (
                    "Nghị định quy định xử phạt vi phạm hành chính về trật tự, an toàn giao thông "
                    "trong lĩnh vực giao thông đường bộ; trừ điểm, phục hồi điểm giấy phép lái xe"
                ),
                "doc_type": "Nghị định",
                "field_sector": "Giao thông - Vận tải",
                "issuing_body": "Chính phủ",
                "signer_name": "Trần Hồng Hà",
                "signer_title": "Phó Thủ tướng Chính phủ",
                "issued_date": date(2024, 12, 26),
                "effective_date": date(2025, 1, 1),
                "gazette_number": "Số 1345 + 1346",
                "gazette_date": date(2024, 12, 30),
                "status": "Còn hiệu lực",
                "replaced_documents": ["100/2019/NĐ-CP", "123/2021/NĐ-CP"],
                "related_documents": ["73/2024/TT-BCA", "36/2024/QH15"],
                "source_url": "https://thuvienphapluat.vn/van-ban/Giao-thong-Van-tai/Nghi-dinh-168-2024-ND-CP-xu-phat-vi-pham-hanh-chinh-ve-trat-tu-an-toan-giao-thong-duong-bo-634125.aspx",
                "summary": (
                    "Quy định chi tiết mức phạt tiền, hình thức tước quyền sử dụng giấy phép lái xe "
                    "và cơ chế trừ điểm, phục hồi điểm giấy phép lái xe (12 điểm/năm) đối với người điều khiển "
                    "xe ô tô, xe mô tô, xe gắn máy vi phạm quy tắc giao thông đường bộ."
                ),
            }
            decree_doc_id = await insert_document_and_clauses(
                conn, decree_doc_meta, decree_168_clauses, decree_embeddings
            )

            # 3b. Nạp thêm 8 văn bản pháp luật đa loại (Luật, Nghị định, Thông tư, Nghị quyết, Quyết định, Công văn)
            total_clauses_count = len(labor_clauses) + len(decree_168_clauses)
            for extra_doc in ADDITIONAL_DOCUMENTS_DATA:
                extra_clauses = parse_legal_document_text(
                    raw_document_text=str(extra_doc["raw_text"]),
                    doc_number=str(extra_doc["doc_number"]),
                )
                extra_texts = [
                    f"{extra_doc['title']} ({extra_doc['doc_number']}) - Lĩnh vực {extra_doc['field_sector']} - "
                    f"Điều {c.article_number}. {c.article_title} - Khoản {c.clause_number}: {c.content_raw}"
                    for c in extra_clauses
                ]
                extra_embeddings = embedder.encode_batch(extra_texts)
                await insert_document_and_clauses(
                    conn, extra_doc, extra_clauses, extra_embeddings
                )
                total_clauses_count += len(extra_clauses)
                logger.info(
                    "Đã nạp văn bản [%s] (%s - %s) với %d khoản.",
                    extra_doc["doc_number"],
                    extra_doc["doc_type"],
                    extra_doc["issuing_body"],
                    len(extra_clauses),
                )

            # 4. Tạo sẵn 2 ghi chú mẫu trong Workspace để người dùng trải nghiệm ngay tính năng Xuất Word (.docx)
            existing_notes_count = await conn.fetchval(
                "SELECT COUNT(*) FROM workspace_notes WHERE user_id = 1;"
            )
            if existing_notes_count == 0:
                sample_clause_1 = await conn.fetchrow(
                    """
                    SELECT id, content_raw FROM legal_clauses
                    WHERE document_id = $1 AND article_number = 6 AND clause_number = 3;
                    """,
                    decree_doc_id,
                )
                sample_clause_2 = await conn.fetchrow(
                    """
                    SELECT id, content_raw FROM legal_clauses
                    WHERE document_id = $1 AND article_number = 35 AND clause_number = 2;
                    """,
                    labor_doc_id,
                )

                if sample_clause_1:
                    await conn.execute(
                        """
                        INSERT INTO workspace_notes (
                            user_id, clause_id, doc_number, article_label, clause_excerpt, user_note, tags
                        ) VALUES ($1, $2, $3, $4, $5, $6, $7);
                        """,
                        1,
                        sample_clause_1["id"],
                        "168/2024/NĐ-CP",
                        "Khoản 3 Điều 6 - Xử phạt ô tô vượt đèn đỏ & đi ngược chiều",
                        sample_clause_1["content_raw"],
                        (
                            "Từ ngày 01/01/2025, mức phạt đối với ô tô vượt đèn đỏ tăng mạnh từ 4-6 triệu đồng "
                            "(theo Nghị định 100/2019/NĐ-CP) lên 18-20 triệu đồng, đồng thời áp dụng trừ 04 điểm GPLX "
                            "(hoặc phạt 30-40 triệu đồng và trừ 10 điểm nếu gây tai nạn theo điểm b khoản 5 Điều 6)."
                        ),
                        ["Giao thông", "Vượt đèn đỏ", "Trừ điểm GPLX"],
                    )

                if sample_clause_2:
                    await conn.execute(
                        """
                        INSERT INTO workspace_notes (
                            user_id, clause_id, doc_number, article_label, clause_excerpt, user_note, tags
                        ) VALUES ($1, $2, $3, $4, $5, $6, $7);
                        """,
                        1,
                        sample_clause_2["id"],
                        "45/2019/QH14",
                        "Khoản 2 Điều 35 - Người lao động nghỉ việc không cần báo trước",
                        sample_clause_2["content_raw"],
                        (
                            "Điểm mới quan trọng của Bộ luật Lao động 2019 so với Bộ luật 2012: Khi bị nợ lương, "
                            "bố trí sai công việc hoặc bị quấy rối/ngược đãi, người lao động được quyền nghỉ ngay lập tức "
                            "mà không cần báo trước 03 ngày làm việc."
                        ),
                        ["Lao động", "Chấm dứt HĐLĐ", "Bảo vệ NLĐ"],
                    )

        logger.info(
            "HOÀN TẤT SEED DATA! Đã nạp tổng cộng %d văn bản pháp luật với %d điều khoản.",
            2 + len(ADDITIONAL_DOCUMENTS_DATA),
            total_clauses_count,
        )
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(seed_database())
