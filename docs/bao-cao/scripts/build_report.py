"""Dung bao cao 'Xay dung he thong quan ly thu vien theo kien truc microservice'.

python build_report.py <template.docx> <png_dir> <out.docx>
"""
import sys
from pathlib import Path

from docbuild import Report

TPL, PNG, OUT = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
R = Report(TPL)
doc = R.doc
TITLE = "XÂY DỰNG HỆ THỐNG QUẢN LÝ THƯ VIỆN THEO KIẾN TRÚC MICROSERVICE"
TITLE_LOWER = "Xây dựng hệ thống quản lý thư viện theo kiến trúc microservice"


def fig(name, caption, landscape=None):
    R.figure(str(PNG / f"{name}.png"), caption, landscape)


# =============================================================================
# 0. Giu bia + trang nhan xet, xoa phan con lai cua file mau
# =============================================================================
body = R.body
children = list(body.iterchildren())
start = None
for i, el in enumerate(children):
    if el.tag.endswith("}p") and "LỜI CAM ĐOAN" in "".join(t.text or "" for t in el.iter() if t.tag.endswith("}t")):
        start = i
        break
assert start is not None
for el in children[start:]:
    if el.tag.endswith("}sectPr"):
        continue
    body.remove(el)

cover_map = {
    "X1BỘ GIÁO DỤC": "BỘ GIÁO DỤC VÀ ĐÀO TẠO",
    "XÂY DỰNG HỆ THỐNG": TITLE,
    "CHUYÊN NGÀNH:": "CHUYÊN NGÀNH: [TÊN CHUYÊN NGÀNH]",
    "HƯỚNG CHUYÊN SÂU:": "HƯỚNG CHUYÊN SÂU: [TÊN HƯỚNG CHUYÊN SÂU]",
    "SINH VIÊN:": "SINH VIÊN: [HỌ VÀ TÊN SINH VIÊN]",
    "MÃ LỚP:": "MÃ LỚP: [MÃ LỚP]",
    "HƯỚNG DẪN:": "HƯỚNG DẪN: [HỌC VỊ, HỌ TÊN GIẢNG VIÊN]",
}
for para in doc.paragraphs:
    t = para.text.strip()
    for key, val in cover_map.items():
        if t.startswith(key):
            R.replace_in_paragraph(para, val)
            break
# ten de tai dai xuong 2 dong: bo bot 2 dong trong sau ten de tai de bia van 1 trang
for i, para in enumerate(doc.paragraphs):
    if para.text.strip() == TITLE:
        removed = 0
        nxt = para._p.getnext()
        while nxt is not None and removed < 2 and not "".join(x.text or "" for x in nxt.iter() if x.tag.endswith("}t")).strip():
            after = nxt.getnext()
            nxt.getparent().remove(nxt)
            nxt = after
            removed += 1
        break
for sec in doc.sections:
    for part in (sec.header, sec.first_page_header):
        for para in part.paragraphs:
            if "bất động sản" in para.text:
                R.replace_in_paragraph(para, TITLE_LOWER)

# =============================================================================
# Loi cam doan, loi cam on, muc luc, danh muc
# =============================================================================
R.front("LỜI CAM ĐOAN")
R.p(f"Em xin cam đoan đồ án “{TITLE_LOWER}” là kết quả thực hiện của bản thân em dưới sự hướng dẫn của "
    "[học vị, họ tên giảng viên hướng dẫn]. Mã nguồn, cơ sở dữ liệu, các biểu đồ và số liệu kiểm thử trình bày "
    "trong báo cáo do em tự xây dựng và thu thập từ chính hệ thống của đề tài.")
R.p("Những phần sử dụng tài liệu tham khảo trong đồ án đã được nêu rõ trong phần tài liệu tham khảo. Các kết quả "
    "trình bày trong báo cáo là trung thực, chưa từng được công bố trong bất kỳ công trình nào khác.")
R.p("Nếu vi phạm lời cam đoan này, em xin chịu hoàn toàn trách nhiệm trước khoa và nhà trường.")
R.p("Hưng Yên, ngày … tháng … năm …..", indent=False, align="right")
R.p("Sinh viên", indent=False, align="center")
R.p("[Họ và tên sinh viên]", indent=False, align="center")

R.front("LỜI CẢM ƠN")
R.p("Để có thể hoàn thành bài tập lớn này, lời đầu tiên em xin gửi lời cảm ơn tới bộ môn Công nghệ phần mềm, "
    "Khoa Công nghệ Thông tin – Trường Đại học Công nghệ Kỹ thuật Hưng Yên đã tạo điều kiện để em thực hiện đề tài.")
R.p("Đặc biệt em xin chân thành cảm ơn [học vị, họ tên giảng viên hướng dẫn] đã tận tình hướng dẫn, góp ý cho em "
    "trong suốt quá trình phân tích, thiết kế và xây dựng hệ thống.")
R.p("Em cũng xin cảm ơn các Thầy, các Cô trong Trường đã trang bị cho em những kiến thức nền tảng về lập trình, "
    "cơ sở dữ liệu, phân tích thiết kế hướng đối tượng và kiến trúc phần mềm – những kiến thức được vận dụng trực "
    "tiếp trong đề tài này.")
R.p("Mặc dù đã cố gắng, nhưng với trình độ còn hạn chế, đề tài không tránh khỏi những thiếu sót. Em rất mong nhận "
    "được ý kiến đóng góp của các Thầy, Cô để hoàn thiện hơn.")
R.p("Em xin trân trọng cảm ơn!")

R.front("MỤC LỤC")
R.toc('TOC \\o "1-3" \\h \\z \\u', "Nhấn chuột phải vào đây → Update Field (hoặc Ctrl+A rồi F9) để tạo mục lục.")

R.h1("DANH MỤC CÁC THUẬT NGỮ")
terms = [
    ("API", "Application Programming Interface", "Giao diện lập trình ứng dụng; ở đây là các endpoint HTTP"),
    ("REST", "Representational State Transfer", "Phong cách thiết kế API dựa trên tài nguyên và phương thức HTTP"),
    ("JWT", "JSON Web Token", "Chuỗi token có chữ ký số chứa thông tin người dùng (RFC 7519)"),
    ("RS256", "RSA Signature with SHA-256", "Thuật toán ký JWT bằng cặp khóa bất đối xứng RSA"),
    ("RBAC", "Role-Based Access Control", "Phân quyền theo vai trò: ADMIN, LIBRARIAN, READER"),
    ("SQL", "Structured Query Language", "Ngôn ngữ truy vấn cơ sở dữ liệu quan hệ"),
    ("ORM", "Object-Relational Mapping", "Ánh xạ đối tượng – quan hệ; đề tài không sử dụng"),
    ("ACID", "Atomicity, Consistency, Isolation, Durability", "Bốn tính chất của giao dịch cơ sở dữ liệu"),
    ("AMQP", "Advanced Message Queuing Protocol", "Giao thức hàng đợi thông điệp mà RabbitMQ sử dụng"),
    ("DLQ", "Dead-Letter Queue", "Hàng đợi chứa thông điệp xử lý lỗi"),
    ("UC", "Use Case", "Ca sử dụng – một chức năng tác nhân dùng được"),
    ("UML", "Unified Modeling Language", "Ngôn ngữ mô hình hóa thống nhất"),
    ("UTC", "Coordinated Universal Time", "Giờ phối hợp quốc tế; hệ thống lưu mọi thời điểm theo UTC"),
    ("ISBN", "International Standard Book Number", "Mã số sách tiêu chuẩn quốc tế (13 chữ số)"),
    ("UUID", "Universally Unique Identifier", "Mã định danh duy nhất, dùng làm event_id"),
    ("JSON", "JavaScript Object Notation", "Định dạng dữ liệu trao đổi giữa client và API"),
]
R.table(None, ["STT", "Từ viết tắt", "Cụm từ tiếng Anh", "Diễn giải"],
        [(str(i + 1), a, b, c) for i, (a, b, c) in enumerate(terms)], [700, 1400, 3000, 3971], center_cols=(0, 1))

R.h1("DANH MỤC CÁC BẢNG")
R.toc('TOC \\h \\z \\t "Table Caption,1"', "Nhấn chuột phải → Update Field để tạo danh mục bảng.")
R.h1("DANH MỤC CÁC HÌNH VẼ, ĐỒ THỊ")
R.toc('TOC \\h \\z \\t "Figure Caption,1"', "Nhấn chuột phải → Update Field để tạo danh mục hình.")

# =============================================================================
# CHUONG 1
# =============================================================================
R.h1("CHƯƠNG 1: TỔNG QUAN VỀ ĐỀ TÀI")
R.h2("1.1. Lý do chọn đề tài")
R.p("Thư viện là nơi lưu giữ và phục vụ tri thức cho số lượng lớn bạn đọc. Một thư viện cỡ vừa có thể quản lý "
    "hàng chục nghìn cuốn sách vật lý, hàng nghìn bạn đọc với các loại thẻ khác nhau (sinh viên, giảng viên, cán bộ, "
    "bạn đọc tự do), và mỗi ngày phát sinh nhiều lượt mượn, trả, gia hạn, đặt chỗ cùng các khoản tiền phạt. Khi các "
    "nghiệp vụ này còn làm thủ công hoặc bằng bảng tính rời rạc, thư viện thường gặp những bất cập sau:")
R.bullets([
    "Không biết chính xác một cuốn sách cụ thể đang ở đâu: trên kệ, đang được mượn, đang giữ cho người đặt hay đã mất.",
    "Hai thủ thư có thể cho mượn cùng một cuốn, hoặc một bạn đọc mượn vượt số cuốn được phép theo nội quy.",
    "Bạn đọc phải đến quầy mới biết sách còn hay hết, không thể tự xếp hàng chờ khi sách đang được người khác mượn.",
    "Tiền phạt trễ hạn, mất sách tính tay dễ sai; bạn đọc còn nợ phạt vẫn tiếp tục mượn được.",
    "Thông tin thẻ thư viện (còn hạn, bị khóa, báo mất) không được kiểm tra nhất quán lúc cho mượn.",
])
R.p(f"Đề tài “{TITLE_LOWER}” giải quyết các bất cập trên bằng một hệ thống backend gồm năm dịch vụ độc lập, "
    "giao tiếp qua REST API và hàng đợi thông điệp. Cách tổ chức theo microservice cho phép mỗi nhóm nghiệp vụ "
    "(tài khoản, kho sách, bạn đọc, lưu thông, tiền phạt) được phát triển, kiểm thử và triển khai riêng, đồng thời "
    "là dịp để vận dụng các kỹ thuật thiết kế hệ thống phân tán vào một bài toán thực tế.")

R.h2("1.2. Mục tiêu của đề tài")
R.h3("1.2.1 Mục tiêu tổng quát")
R.p("Xây dựng backend REST API cho hệ thống quản lý thư viện theo kiến trúc microservice, phục vụ ba vai trò "
    "Admin, Thủ thư và Người đọc, hỗ trợ trọn vẹn vòng đời từ nhập sách vào kho, cấp thẻ bạn đọc, cho mượn, trả, "
    "gia hạn, đặt chỗ đến lập và thu tiền phạt, bảo đảm dữ liệu nhất quán khi nhiều người thao tác đồng thời.")
R.h3("1.2.2 Mục tiêu cụ thể")
R.bullets([
    "Quản lý kho sách đến từng bản sao vật lý có mã vạch; trạng thái bản sao luôn phản ánh đúng vị trí thực tế.",
    "Quản lý hồ sơ bạn đọc và thẻ thư viện; mỗi bạn đọc có tối đa một thẻ đang hoạt động.",
    "Cho mượn chỉ khi thẻ còn hiệu lực, không nợ phạt và không vượt số cuốn theo chính sách của loại bạn đọc.",
    "Cho phép người đọc tự tra cứu sách, đặt chỗ khi sách hết, theo dõi phiếu mượn và khoản phạt của chính mình.",
    "Tự động lập phạt khi trả trễ hoặc làm mất sách, không lập trùng kể cả khi thông điệp bị gửi lại.",
    "Tách hệ thống thành năm service có ranh giới dữ liệu rõ ràng, xác thực bằng JWT RS256, có kiểm thử tự động và đóng gói bằng Docker.",
])

R.h2("1.3. Giới hạn và phạm vi của đề tài")
R.h3("1.3.1 Đối tượng nghiên cứu")
R.p("Đối tượng nghiên cứu là quy trình nghiệp vụ của một thư viện (quản lý kho, bạn đọc, lưu thông sách, tiền "
    "phạt) và các kỹ thuật xây dựng hệ thống microservice: thiết kế REST API, phân chia quyền sở hữu dữ liệu, giao "
    "tiếp đồng bộ và bất đồng bộ, xác thực không trạng thái, kiểm soát truy cập đồng thời.")
R.p("Khách thể nghiên cứu là ba nhóm người dùng: **Admin** (ban quản trị), **Thủ thư** (nhân viên phục vụ tại quầy) "
    "và **Người đọc** (bạn đọc có tài khoản).")
R.h3("1.3.2 Phạm vi nghiên cứu")
R.bullets([
    "Phạm vi chức năng: chỉ xây dựng backend (cơ sở dữ liệu và REST API). Không xây dựng giao diện người dùng; việc thử nghiệm thực hiện qua Swagger và Postman.",
    "Phạm vi kỹ thuật: Python 3.12, FastAPI, SQLAlchemy 2.0 (chỉ làm connection pool), MySQL 8, RabbitMQ, Nginx, Docker Compose.",
    "Phạm vi thời gian: thực hiện và kiểm thử trong năm 2026; số liệu kiểm thử trong báo cáo thu thập ngày 27/11/2026.",
    "Ngoài phạm vi: thanh toán trực tuyến, gửi email/SMS nhắc hạn, mượn liên thư viện, sách điện tử.",
])

R.h2("1.4. Nội dung thực hiện")
R.numbered([
    "Khảo sát nghiệp vụ thư viện, xác định tác nhân, quy tắc nghiệp vụ và yêu cầu phi chức năng.",
    "Nghiên cứu cơ sở lý thuyết: kiến trúc microservice, REST, FastAPI, MySQL, JWT, RabbitMQ, Docker.",
    "Phân tích và thiết kế: biểu đồ ca sử dụng, biểu đồ lớp, biểu đồ trạng thái, biểu đồ tuần tự, thiết kế API và cơ sở dữ liệu.",
    "Cài đặt năm service: auth, catalog, reader, circulation, billing; thư viện dùng chung và API gateway.",
    "Kiểm thử tự động bằng pytest, kiểm thử API bằng Postman; đóng gói và hướng dẫn triển khai bằng Docker Compose.",
])

R.h2("1.5. Phương pháp tiếp cận")
R.p("Đề tài tiếp cận theo hướng bắt đầu từ nghiệp vụ: trước hết liệt kê các quy tắc của thư viện (ví dụ: không "
    "cho mượn khi còn nợ phạt, một bản sao không thể nằm trong hai phiếu mượn đang mở, sách đang có người chờ thì "
    "không được gia hạn), sau đó chọn ranh giới service sao cho mỗi quy tắc nằm trọn trong một service hoặc được "
    "phối hợp rõ ràng giữa các service. Mỗi quy tắc quan trọng đều được chốt ở hai tầng: tầng dữ liệu (ràng buộc "
    "UNIQUE, khóa ngoại, CHECK, câu UPDATE có điều kiện) và tầng nghiệp vụ (kiểm tra sớm, trả mã lỗi rõ ràng).")
R.p("Quá trình phát triển chia thành năm giai đoạn lặp: khung dự án và thư viện dùng chung; auth-service; catalog "
    "và reader-service; circulation và billing cùng luồng mượn – trả – đặt chỗ; cuối cùng là báo cáo, kiểm thử toàn "
    "hệ thống và tài liệu. Sau mỗi giai đoạn, phần đã làm được kiểm thử tự động trước khi sang giai đoạn kế tiếp.")

# =============================================================================
# CHUONG 2
# =============================================================================
R.h1("CHƯƠNG 2: CƠ SỞ LÝ THUYẾT")
R.h2("2.1. Quy trình phát triển phần mềm")
R.p("Quy trình phát triển phần mềm là tập hợp các hoạt động có tổ chức để biến yêu cầu thành sản phẩm chạy được, "
    "gồm: xác định yêu cầu, phân tích – thiết kế, cài đặt, kiểm thử, triển khai và bảo trì. Bảng 2.1 so sánh ba mô "
    "hình thường gặp.")
R.table("So sánh một số mô hình quy trình phát triển phần mềm", ["Mô hình", "Đặc điểm", "Phù hợp khi"], [
    ("Thác nước", "Các giai đoạn nối tiếp, giai đoạn sau chỉ bắt đầu khi giai đoạn trước hoàn tất", "Yêu cầu ổn định, ít thay đổi"),
    ("Lặp và tăng dần", "Chia hệ thống thành nhiều phần; mỗi vòng lặp hoàn thiện và kiểm thử một phần", "Yêu cầu đã rõ ở mức tổng thể, cần sớm có sản phẩm chạy được"),
    ("Agile (Scrum)", "Chu kỳ ngắn, ưu tiên phản hồi liên tục, chấp nhận thay đổi", "Nhóm nhiều người, yêu cầu biến động"),
], [2000, 4300, 2771])
R.p("Đề tài chọn mô hình lặp và tăng dần: nghiệp vụ thư viện đã khá rõ, nhưng năm service phụ thuộc nhau theo thứ "
    "tự (auth → catalog, reader → circulation → billing), nên làm và kiểm thử lần lượt từng service giúp phát hiện lỗi sớm.")

R.h2("2.2. Kiến trúc microservice")
R.h3("2.2.1 RESTful API")
R.p("REST (Roy Fielding, 2000) [1] coi mọi thứ là tài nguyên có địa chỉ URL; client thao tác lên tài nguyên bằng các "
    "phương thức HTTP chuẩn và nhận về biểu diễn JSON. Máy chủ không lưu trạng thái phiên giữa các request: mọi thông "
    "tin cần thiết (bao gồm danh tính người gọi) nằm trong chính request. Bảng 2.2 tóm tắt cách dùng phương thức HTTP.")
R.table("Các phương thức HTTP và cách dùng trong đề tài", ["Phương thức", "Ý nghĩa", "Ví dụ trong đề tài"], [
    ("GET", "Đọc tài nguyên, không làm thay đổi dữ liệu", "`GET /api/catalog/books?q=python`"),
    ("POST", "Tạo mới hoặc thực hiện một hành động nghiệp vụ", "`POST /api/circulation/loans`, `POST /reservations/{id}/cancel`"),
    ("PATCH", "Sửa một phần: chỉ các trường gửi lên", "`PATCH /api/catalog/books/{id}`"),
    ("DELETE", "Xóa tài nguyên", "`DELETE /api/catalog/authors/{id}`"),
], [1500, 3300, 4271])
R.p("Mã trạng thái cho biết kết quả: 2xx thành công (200, 201, 204), 401 chưa xác thực, 403 không đủ quyền, 404 không "
    "tìm thấy, 409 vi phạm quy tắc nghiệp vụ, 422 dữ liệu không hợp lệ, 503 service phụ thuộc không phản hồi.")

R.h3("2.2.2 Microservice và monolith")
R.p("Kiến trúc monolith đóng gói toàn bộ hệ thống thành một ứng dụng. Kiến trúc microservice [2], [3] chia hệ thống "
    "thành nhiều dịch vụ nhỏ, mỗi dịch vụ phụ trách một nhóm nghiệp vụ (bounded context), chạy thành tiến trình riêng "
    "và giao tiếp qua mạng. Bảng 2.3 so sánh hai cách tiếp cận.")
R.table("So sánh monolith và microservice", ["Tiêu chí", "Monolith", "Microservice"], [
    ("Triển khai", "Một khối, sửa nhỏ cũng phải triển khai lại toàn bộ", "Từng service triển khai độc lập"),
    ("Dữ liệu", "Một cơ sở dữ liệu, mọi module truy cập mọi bảng", "Mỗi service sở hữu dữ liệu của mình"),
    ("Giao tiếp", "Gọi hàm trong cùng tiến trình", "HTTP, hàng đợi thông điệp; phải xử lý lỗi mạng"),
    ("Giao dịch", "Một transaction bao trùm mọi thay đổi", "Mỗi service một transaction; cần bước bù và idempotent"),
    ("Độ phức tạp vận hành", "Thấp", "Cao hơn: gateway, broker, nhiều tiến trình"),
], [2000, 3500, 3571])
R.p("Hình 2.1 là kiến trúc tổng thể của đề tài. Client chỉ biết một địa chỉ là API Gateway; gateway định tuyến theo "
    "tiền tố đường dẫn tới năm service. circulation-service điều phối luồng mượn – trả: gọi đồng bộ (HTTP) tới "
    "reader, billing và catalog, và phát sự kiện bất đồng bộ qua RabbitMQ để billing tự lập phạt.")
fig("kien_truc", "Kiến trúc tổng thể của hệ thống")

R.h3("2.2.3 API Gateway và quyền sở hữu dữ liệu")
R.p("API Gateway là cổng vào duy nhất: che giấu địa chỉ nội bộ của các service, gom tài liệu Swagger, trả lỗi 502/503 "
    "thống nhất khi service phía sau không chạy. Đề tài dùng Nginx làm gateway, định tuyến `/api/auth`, `/api/catalog`, "
    "`/api/readers`, `/api/circulation`, `/api/billing` tới các cổng 8001–8005.")
R.p("Nguyên tắc cốt lõi của microservice là **mỗi bảng chỉ có một service sở hữu**. Vì giới hạn tài nguyên của một đồ "
    "án, năm service dùng chung một máy chủ MySQL (`library_db`) nhưng ranh giới vẫn được giữ chặt: service cần dữ "
    "liệu của service khác phải gọi API của service đó. Một bài kiểm thử tự động (`test_table_ownership`) quét mọi câu "
    "SQL trong mã nguồn và báo lỗi nếu service truy vấn bảng không thuộc mình.")

R.h3("2.2.4 Giao tiếp đồng bộ, bất đồng bộ và nhất quán dữ liệu")
R.bullets([
    "**Đồng bộ (HTTP)**: dùng khi cần câu trả lời ngay để quyết định, ví dụ circulation hỏi reader-service “thẻ còn hiệu lực không” trước khi cho mượn. Token JWT của người gọi được chuyển tiếp nguyên vẹn để service đích tự kiểm quyền.",
    "**Bất đồng bộ (message broker)**: dùng khi bên gửi không cần chờ kết quả, ví dụ circulation phát sự kiện `loan.returned_late` để billing lập phạt. Hai service không phụ thuộc thời gian chạy của nhau.",
    "**Bước bù (compensation)**: khi một chuỗi thao tác trải qua nhiều service bị lỗi giữa chừng, các thao tác đã thành công được hoàn tác bằng lời gọi ngược lại. Ví dụ: đã checkout bản sao ở catalog nhưng ghi phiếu mượn lỗi thì gọi `release` để trả bản sao về kệ.",
    "**Idempotent consumer**: broker đảm bảo giao “ít nhất một lần”, nên bên nhận phải ghi nhận mã sự kiện đã xử lý để không xử lý trùng.",
])

R.h2("2.3. Nền tảng FastAPI")
R.p("FastAPI [4] là framework web Python hiện đại, chạy trên chuẩn ASGI và hỗ trợ lập trình bất đồng bộ (`async/await`). "
    "Đề tài khai thác các đặc điểm sau:")
R.bullets([
    "Khai báo kiểu dữ liệu bằng Pydantic: body request được kiểm tra tự động, sai thì trả 422 kèm danh sách trường lỗi.",
    "Dependency Injection qua `Depends`: kết nối cơ sở dữ liệu, người dùng hiện tại (đọc từ JWT) và kiểm tra vai trò được tiêm vào từng endpoint, ví dụ `StaffUser = Depends(require_roles(ADMIN, LIBRARIAN))`.",
    "Sinh tài liệu OpenAPI/Swagger tự động từ mã nguồn; gateway gom tài liệu của năm service vào một trang.",
    "Chạy trên Uvicorn; mọi thao tác I/O (cơ sở dữ liệu qua aiomysql, HTTP qua httpx, RabbitMQ qua aio-pika) đều bất đồng bộ.",
])
R.p("Mỗi service được tổ chức thành ba tầng: **router** (nhận request, kiểm quyền, validate), **service** (quy tắc "
    "nghiệp vụ, quyết định commit hoặc rollback) và **repository** (chứa các câu SQL). Tầng router không chứa nghiệp vụ; "
    "tầng repository không chứa nghiệp vụ và không ném lỗi HTTP.")

R.h2("2.4. Lưu trữ và truy cập dữ liệu")
R.h3("2.4.1 MySQL 8")
R.p("MySQL 8 [5] với engine InnoDB bảo đảm tính chất ACID của giao dịch, hỗ trợ khóa ngoại, ràng buộc CHECK, khóa "
    "dòng `SELECT … FOR UPDATE` và khóa có tên `GET_LOCK`. Đề tài khai thác thêm **cột sinh (generated column)** để tạo "
    "ràng buộc duy nhất có điều kiện, vốn MySQL không hỗ trợ trực tiếp: ví dụ cột `loan_items.copy_id_if_open` bằng "
    "`copy_id` khi cuốn sách chưa trả và bằng NULL khi đã trả; chỉ mục UNIQUE trên cột này chặn một bản sao nằm trong "
    "hai phiếu mượn đang mở, trong khi vẫn cho phép nhiều dòng lịch sử đã trả.")
R.h3("2.4.2 SQL thuần và ORM")
R.p("ORM (như SQLAlchemy ORM) ánh xạ lớp sang bảng và tự sinh câu SQL. SQL thuần là viết tay câu lệnh, truyền tham số "
    "qua tên `:ten`. Bảng 2.4 so sánh hai cách.")
R.table("So sánh SQL thuần và ORM", ["Tiêu chí", "ORM", "SQL thuần (đề tài chọn)"], [
    ("Viết mã", "Nhanh với thao tác CRUD đơn giản", "Dài hơn, phải tự viết từng câu"),
    ("Kiểm soát câu lệnh", "Câu SQL do thư viện sinh, khó tối ưu", "Biết chính xác câu nào chạy, dễ tối ưu và khóa dòng"),
    ("Câu UPDATE có điều kiện", "Thường phải đọc rồi ghi", "Một câu `UPDATE … WHERE status IN (…)`, kiểm tra số dòng khớp"),
    ("Ranh giới dữ liệu", "Quan hệ giữa model dễ vô tình nối bảng của service khác", "Kiểm tra tự động được bằng cách quét chuỗi SQL"),
], [2000, 3300, 3771])
R.p("Cả năm service không dùng ORM: SQLAlchemy chỉ đóng vai trò connection pool và gắn tham số, kết quả trả về dạng "
    "`dict`. Lớp `SqlDb` dùng chung có sáu hàm: `fetch_all`, `fetch_one`, `fetch_value`, `execute`, `insert`, "
    "`commit/rollback`. Tham số luôn đi qua `:ten`, không nối chuỗi giá trị vào câu SQL, nên tránh được SQL injection.")
R.h3("2.4.3 Kiểm soát truy cập đồng thời")
R.p("Đề tài áp dụng ba kỹ thuật. (1) **Cập nhật có điều kiện**: đổi trạng thái bằng một câu `UPDATE … WHERE status IN (…)` "
    "rồi kiểm tra số dòng khớp; hai request đồng thời thì đúng một request thắng. (2) **Khóa dòng** `SELECT … FOR UPDATE` "
    "khi phải đọc rồi mới quyết định (nhận trả sách, thu tiền phạt). (3) **Khóa có tên** `GET_LOCK('circulation:reader:<id>')` "
    "để hai quầy cùng phục vụ một bạn đọc phải xếp hàng, tránh cùng vượt giới hạn số cuốn.")

R.h2("2.5. Xác thực và phân quyền")
R.bullets([
    "**JWT** (RFC 7519) [6]: token gồm header, payload và chữ ký. Access token sống 15 phút, chứa `sub` (mã tài khoản), `roles` và `reader_id`.",
    "**RS256**: auth-service ký token bằng khóa bí mật RSA; bốn service còn lại chỉ giữ khóa công khai để kiểm chữ ký, không phải gọi lại auth-service ở mỗi request (xác thực không trạng thái).",
    "**Refresh token xoay vòng**: refresh token sống 7 ngày, chỉ dùng được một lần; cơ sở dữ liệu chỉ lưu giá trị băm SHA-256. Nếu một token đã thu hồi bị dùng lại, hệ thống coi như bị đánh cắp và thu hồi mọi phiên của tài khoản.",
    "**Băm mật khẩu bằng Argon2** [7]: thuật toán thắng cuộc thi Password Hashing Competition, chống tấn công bằng GPU.",
    "**RBAC**: ba vai trò ADMIN, LIBRARIAN, READER. Quyền “chỉ của mình” của READER được kiểm ở tầng service bằng cách so `reader_id` trong token với tài nguyên.",
])

R.h2("2.6. Hàng đợi thông điệp RabbitMQ")
R.p("RabbitMQ [8] là message broker cài đặt giao thức AMQP. Bên gửi publish thông điệp tới một **exchange**; exchange "
    "kiểu topic định tuyến thông điệp tới các **queue** theo routing key; bên nhận consume từ queue và xác nhận (ack) sau "
    "khi xử lý xong. Thông điệp xử lý lỗi được chuyển vào **dead-letter queue** để xem xét sau. Trong đề tài, "
    "circulation publish lên exchange `library.events`; billing consume từ queue `billing.loan-events` với hai routing key "
    "`loan.returned_late` và `loan.item_lost`. Sự kiện chỉ được publish **sau khi** transaction của circulation đã commit.")

R.h2("2.7. Container hóa với Docker và Nginx")
R.p("Docker [9] đóng gói ứng dụng cùng môi trường chạy thành image; Docker Compose mô tả nhiều container cùng mạng nội "
    "bộ trong một tệp YAML. Đề tài dùng Compose cho RabbitMQ, Nginx gateway và năm service; MySQL chạy trên máy host. "
    "Nginx [10] đóng vai trò reverse proxy: nhận request ở cổng 8000 và chuyển tiếp tới service tương ứng.")

R.h2("2.8. Kiểm thử phần mềm")
R.bullets([
    "**pytest**: khung kiểm thử Python; kết hợp `httpx.AsyncClient` gọi thẳng ứng dụng FastAPI trong tiến trình, chạy với cơ sở dữ liệu kiểm thử thật `library_test_db`.",
    "**Giả lập service phụ thuộc**: khi kiểm thử circulation, các service reader, catalog, billing được thay bằng đối tượng giả có trạng thái, nhờ đó kiểm thử được cả nhánh lỗi mạng và bước bù.",
    "**Kiểm thử kiến trúc**: kiểm tra quyền sở hữu bảng (`test_table_ownership`) và quy tắc không dùng ORM (`test_no_orm`).",
    "**Postman**: mỗi service một collection để chạy thử toàn luồng qua gateway.",
])
R.p("Ca kiểm thử được thiết kế theo kỹ thuật phân lớp tương đương và giá trị biên: ví dụ giới hạn số cuốn được mượn "
    "(đúng bằng, vượt một), ngày hết hạn thẻ (hôm nay, hôm qua), số tiền nộp (bằng, vượt số còn nợ).")

# =============================================================================
# CHUONG 3
# =============================================================================
R.h1("CHƯƠNG 3: PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG")
R.h2("3.1 Phát biểu bài toán")
R.p("Một thư viện phục vụ bốn loại bạn đọc: sinh viên, giảng viên, cán bộ và bạn đọc tự do. Mỗi loại có nội quy mượn "
    "riêng: số cuốn được giữ cùng lúc, số ngày mượn, số lần và số ngày gia hạn, tiền phạt mỗi ngày trễ, số lượt đặt chỗ. "
    "Kho sách gồm nhiều đầu sách; mỗi đầu sách có nhiều bản sao vật lý mang mã vạch riêng, đặt trên các kệ. Bạn đọc "
    "mượn sách tại quầy bằng thẻ thư viện; khi một đầu sách hết bản trên kệ, bạn đọc có thể đặt chỗ và được giữ sách "
    "3 ngày khi có bản trả về. Trả trễ hoặc làm mất sách phát sinh tiền phạt; còn nợ phạt thì không được mượn tiếp.")
R.table("Mục tiêu nghiệp vụ của hệ thống", ["Mã", "Mục tiêu", "Cách đo"], [
    ("BO-01", "Trạng thái từng bản sao luôn đúng thực tế", "Không có bản sao nằm trong hai phiếu đang mở; kiểm thử đồng thời"),
    ("BO-02", "Cho mượn đúng nội quy", "Chặn được thẻ hết hạn, nợ phạt, vượt số cuốn"),
    ("BO-03", "Người đọc tự phục vụ được", "Tự tra cứu, đặt chỗ, xem phiếu mượn và phạt của mình"),
    ("BO-04", "Phạt tự động, chính xác, không trùng", "Một sự kiện gửi hai lần chỉ sinh một khoản phạt"),
    ("BO-05", "Có số liệu quản lý tức thời", "Báo cáo sách quá hạn, đối soát tiền thu theo ngày"),
], [1100, 3700, 4271], center_cols=(0,))

R.h2("3.2 Đặc tả yêu cầu phần mềm")
R.h3("3.2.1 Các yêu cầu chức năng")
R.p("**Tác nhân và vai trò.** Hệ thống có ba vai trò đăng nhập. Admin kế thừa toàn bộ chức năng của Thủ thư và có thêm "
    "chức năng quản trị (Bảng 3.2).")
R.table("Các tác nhân của hệ thống", ["Tác nhân", "Vai trò trong hệ thống", "Mối quan tâm chính"], [
    ("Người đọc (READER)", "Bạn đọc có tài khoản, gắn với một hồ sơ bạn đọc", "Tìm sách, đặt chỗ, biết hạn trả và số tiền phạt"),
    ("Thủ thư (LIBRARIAN)", "Nhân viên phục vụ tại quầy và quản lý kho", "Cho mượn, nhận trả nhanh và đúng nội quy; kho chính xác"),
    ("Admin (ADMIN)", "Ban quản trị thư viện", "Quản lý tài khoản, phân quyền, chính sách mượn, miễn phạt"),
    ("Hệ thống (billing consumer)", "Tác nhân tự động nhận sự kiện", "Lập phạt khi trả trễ hoặc mất sách"),
], [2300, 3300, 3471])
R.table("Ma trận quyền ở mức nghiệp vụ", ["Khả năng", "Admin", "Thủ thư", "Người đọc"], [
    ("Tra cứu sách, tác giả, NXB, danh mục", "✓", "✓", "✓"),
    ("Thêm, sửa, xóa sách; quản lý bản sao, kệ", "✓", "✓", "—"),
    ("Lập, sửa hồ sơ bạn đọc; cấp, khóa thẻ", "✓", "✓", "—"),
    ("Xem hồ sơ, thẻ, phiếu mượn, khoản phạt", "✓ mọi người", "✓ mọi người", "✓ chỉ của mình"),
    ("Cho mượn, nhận trả, gia hạn", "✓", "✓", "—"),
    ("Đặt chỗ / hủy đặt chỗ", "✓ hộ bạn đọc", "✓ hộ bạn đọc", "✓ của mình (PENDING)"),
    ("Thu tiền phạt, lập phạt thủ công", "✓", "✓", "—"),
    ("Miễn phạt, sửa chính sách mượn, quản trị tài khoản", "✓", "—", "—"),
], [3900, 1700, 1700, 1771], center_cols=(1, 2, 3))
R.p("**Biểu đồ ca sử dụng tổng quát.** Hình 3.1 tổng hợp các ca sử dụng chính. Tác nhân trừu tượng “Người dùng” đại "
    "diện cho mọi người có tài khoản và sử dụng chức năng đăng nhập, đăng xuất; Người đọc và Thủ thư kế thừa từ tác "
    "nhân này, Admin kế thừa từ Thủ thư.")
fig("uc_tong_quat", "Biểu đồ ca sử dụng tổng quát của hệ thống", landscape=False)

R.p("**Phân hệ Người đọc.** Người đọc tự đăng ký tài khoản; sau khi thủ thư lập hồ sơ và gắn tài khoản, token của "
    "người đọc chứa `reader_id` và các chức năng “của mình” mới dùng được. Ca “Đặt chỗ” bao gồm (include) bước kiểm tra "
    "tư cách mượn; ca “Hủy đặt chỗ” mở rộng (extend) ca đặt chỗ (Hình 3.2).")
fig("uc_nguoi_doc", "Biểu đồ ca sử dụng phân hệ Người đọc", landscape=False)
R.uc_table("Mô tả ca sử dụng “Đặt chỗ đầu sách”", [
    ("Tác nhân", "Người đọc (đặt cho chính mình); Thủ thư (đặt hộ)"),
    ("Mục đích", "Xếp hàng chờ một đầu sách đang hết bản trên kệ"),
    ("Tiền điều kiện", "Đã đăng nhập; tài khoản gắn hồ sơ bạn đọc; thẻ còn hiệu lực"),
    ("Luồng chính", "1. Người đọc gửi mã đầu sách.\n2. Hệ thống kiểm tra thẻ qua reader-service.\n3. Hệ thống hỏi catalog-service số bản còn trên kệ.\n4. Hệ thống kiểm tra số lượt đặt đang hoạt động so với chính sách.\n5. Ghi lượt đặt trạng thái PENDING, trả về vị trí trong hàng chờ."),
    ("Luồng thay thế", "2a. Thẻ hết hạn/khóa/mất → 409 card_invalid.\n3a. Còn bản trên kệ → 409 book_available (đến quầy mượn).\n4a. Vượt số lượt → 409 reservation_limit_reached.\n5a. Đã đặt đầu sách này → 409 already_reserved."),
    ("Hậu điều kiện", "Có một lượt đặt PENDING; khi có bản trả về, lượt sớm nhất chuyển READY và được giữ sách 3 ngày"),
])
R.uc_table("Mô tả ca sử dụng “Hủy đặt chỗ”", [
    ("Tác nhân", "Người đọc (lượt PENDING của mình); Thủ thư (mọi lượt)"),
    ("Tiền điều kiện", "Lượt đặt đang ở trạng thái PENDING hoặc READY"),
    ("Luồng chính", "1. Gửi yêu cầu hủy.\n2. Hệ thống khóa dòng đặt chỗ, kiểm tra chủ sở hữu và trạng thái.\n3. Chuyển trạng thái sang CANCELLED."),
    ("Luồng thay thế", "2a. Không phải của mình → 404.\n2b. Lượt READY (sách đang giữ ở quầy) và người gọi là Người đọc → 403.\n3a. Thủ thư hủy lượt READY → bản sao được giao cho người chờ kế tiếp hoặc trả về kệ."),
    ("Hậu điều kiện", "Lượt đặt ở trạng thái CANCELLED"),
])
R.uc_table("Mô tả ca sử dụng “Tra cứu sách”", [
    ("Tác nhân", "Mọi người dùng đã đăng nhập"),
    ("Luồng chính", "1. Nhập từ khóa (tên sách, ISBN, tên tác giả) và bộ lọc (danh mục, NXB, ngôn ngữ, chỉ sách còn).\n2. Hệ thống trả danh sách phân trang, mỗi sách kèm tác giả, tổng số bản và số bản còn trên kệ.\n3. (Mở rộng) Chọn một sách để xem chi tiết số bản theo từng trạng thái."),
    ("Ghi chú", "Lọc theo danh mục bao gồm cả danh mục con, cháu (cây tối đa 3 cấp)"),
])

R.p("**Phân hệ Thủ thư.** Thủ thư quản lý kho sách, bạn đọc và toàn bộ nghiệp vụ tại quầy. Ca “Cho mượn sách” luôn bao "
    "gồm hai bước kiểm tra tư cách mượn và công nợ; ca “Nhận trả sách” có thể mở rộng bằng việc giữ sách cho người đặt "
    "và lập phạt tự động (Hình 3.3).")
fig("uc_thu_thu", "Biểu đồ ca sử dụng phân hệ Thủ thư", landscape=False)
R.uc_table("Mô tả ca sử dụng “Cho mượn sách”", [
    ("Tác nhân", "Thủ thư, Admin"),
    ("Tiền điều kiện", "Bạn đọc có mặt tại quầy cùng các cuốn sách muốn mượn"),
    ("Luồng chính", "1. Thủ thư nhập mã bạn đọc và quét mã vạch các bản sao.\n2. Hệ thống kiểm tra thẻ (reader-service) và công nợ (billing-service).\n3. Tra chính sách theo loại bạn đọc, khóa theo bạn đọc, đếm số cuốn đang mượn.\n4. Với từng bản sao: checkout ở catalog-service (AVAILABLE → ON_LOAN).\n5. Ghi phiếu mượn và các dòng chi tiết, hạn trả = hôm nay + số ngày mượn."),
    ("Luồng thay thế", "2a. Thẻ không hợp lệ → 409 card_invalid; còn nợ → 409 outstanding_fines.\n3a. Vượt số cuốn → 409 loan_limit_reached.\n4a. Bản sao không sẵn → 409; các bản đã checkout được trả về kệ (bước bù)."),
    ("Hậu điều kiện", "Phiếu OPEN; bản sao ON_LOAN; lượt đặt READY của chính bạn đọc (nếu có) chuyển FULFILLED"),
])
R.uc_table("Mô tả ca sử dụng “Nhận trả sách”", [
    ("Tác nhân", "Thủ thư, Admin"),
    ("Luồng chính", "1. Thủ thư quét mã vạch bản sao, chọn tình trạng GOOD/DAMAGED/LOST.\n2. Hệ thống khóa dòng mượn chưa trả của bản sao.\n3. Nếu sách tốt và có người đặt chờ: giữ sách cho người đặt sớm nhất.\n4. Checkin ở catalog-service, ghi ngày trả, tính lại trạng thái phiếu.\n5. Tính số ngày trễ; nếu trễ hoặc mất, phát sự kiện để billing lập phạt."),
    ("Luồng thay thế", "2a. Bản sao không nằm trong phiếu nào đang mở → 404 no_open_loan."),
    ("Hậu điều kiện", "Phiếu CLOSED (trả đủ) hoặc PARTIAL; bản sao AVAILABLE/RESERVED/DAMAGED/LOST; có thể phát sinh khoản phạt UNPAID"),
])

R.p("**Phân hệ Quản trị.** Admin kế thừa mọi chức năng của Thủ thư và có thêm quản lý tài khoản, miễn phạt, sửa chính "
    "sách mượn. Mọi thay đổi tài khoản đều được ghi nhật ký kiểm toán (Hình 3.4).")
fig("uc_admin", "Biểu đồ ca sử dụng phân hệ Quản trị", landscape=False)
R.uc_table("Mô tả ca sử dụng “Quản lý tài khoản”", [
    ("Tác nhân", "Admin"),
    ("Luồng chính", "1. Admin tạo tài khoản thủ thư/admin hoặc sửa thông tin, vai trò, trạng thái khóa.\n2. Hệ thống đọc lại tài khoản của chính Admin để chắc quyền còn hiệu lực.\n3. Ghi thay đổi; nếu khóa tài khoản thì thu hồi mọi refresh token của tài khoản đó.\n4. Ghi audit_logs gồm giá trị trước và sau (không chứa mật khẩu)."),
    ("Luồng thay thế", "1a. Trùng tên đăng nhập/email → 409.\n2a. Admin tự khóa hoặc tự bỏ quyền ADMIN của mình → 409 cannot_modify_self."),
])
R.uc_table("Mô tả ca sử dụng “Miễn phạt”", [
    ("Tác nhân", "Admin"),
    ("Luồng chính", "1. Admin chọn khoản phạt chưa thanh toán, nhập lý do.\n2. Hệ thống khóa dòng khoản phạt, chuyển trạng thái WAIVED, nối lý do và mã người miễn vào ghi chú."),
    ("Luồng thay thế", "2a. Khoản phạt đã PAID hoặc WAIVED → 409 fine_closed."),
])

R.p("**Vòng đời trạng thái.** Hai đối tượng có vòng đời phức tạp nhất là bản sao sách và lượt đặt chỗ. Trạng thái bản "
    "sao do catalog-service quản lý và chỉ đổi qua bốn API `checkout`, `checkin`, `hold`, `release` mà circulation gọi, "
    "cộng với một số chuyển đổi thủ công của thủ thư (Hình 3.5). Lượt đặt chỗ đi từ PENDING tới READY rồi FULFILLED, "
    "hoặc dừng ở CANCELLED, EXPIRED (Hình 3.6).")
fig("st_ban_sao", "Biểu đồ trạng thái của bản sao sách")
fig("st_dat_cho", "Biểu đồ trạng thái của lượt đặt chỗ")
R.table("Các quy tắc nghiệp vụ chính", ["Mã", "Quy tắc"], [
    ("BR-01", "Mỗi bạn đọc có tối đa một thẻ ACTIVE; thẻ còn hiệu lực khi ACTIVE và chưa quá ngày hết hạn"),
    ("BR-02", "Chỉ cho mượn khi thẻ còn hiệu lực và bạn đọc không còn khoản phạt UNPAID"),
    ("BR-03", "Số cuốn đang mượn + số cuốn mượn thêm không vượt max_loan_items của loại bạn đọc"),
    ("BR-04", "Một bản sao không nằm trong hai phiếu mượn đang mở"),
    ("BR-05", "Hạn trả = ngày mượn + loan_period_days; mỗi phiếu chốt chính sách tại thời điểm mượn"),
    ("BR-06", "Không gia hạn khi đã quá hạn, đã hết số lần gia hạn hoặc đầu sách đang có người đặt chờ"),
    ("BR-07", "Chỉ đặt chỗ khi đầu sách hết bản trên kệ; không đặt trùng một đầu sách"),
    ("BR-08", "Sách trả về còn tốt được giữ 3 ngày cho người đặt sớm nhất; quá hạn thì chuyển người kế tiếp"),
    ("BR-09", "Phạt trễ = số ngày trễ × fine_per_day; phạt mất sách = giá bản sao"),
    ("BR-10", "Khoản phạt nộp được nhiều lần; nộp đủ thì PAID; chỉ Admin được miễn phạt"),
    ("BR-11", "Người đọc chỉ xem được dữ liệu của chính mình; chỉ hủy được lượt đặt PENDING"),
], [1100, 7971], center_cols=(0,))

R.h3("3.2.2 Biểu đồ lớp")
R.p("Mỗi service sở hữu một nhóm lớp thực thể riêng; các lớp màu xám trong biểu đồ là lớp thuộc service khác, chỉ "
    "được tham chiếu qua giá trị khóa (không có khóa ngoại xuyên service ở tầng nghiệp vụ) và truy cập qua API. Kiểu dữ "
    "liệu ghi theo kiểu cột MySQL; tiền dùng DECIMAL; trạng thái là VARCHAR kèm ràng buộc CHECK.")
R.p("**auth-service** (Hình 3.7) quản lý tài khoản, vai trò, refresh token và nhật ký kiểm toán. Một tài khoản có thể "
    "giữ nhiều vai trò thông qua bảng nối UserRole.")
fig("cls_auth", "Biểu đồ lớp thực thể của auth-service")
R.p("**catalog-service** (Hình 3.8) quản lý đầu sách và bản sao. Book quan hệ nhiều – nhiều với Author qua BookAuthor "
    "(kèm thứ tự và vai trò tác giả); Category là cây tự tham chiếu tối đa ba cấp.")
fig("cls_catalog", "Biểu đồ lớp thực thể của catalog-service", landscape=False)
R.p("**reader-service** (Hình 3.9) quản lý hồ sơ bạn đọc và thẻ thư viện. Cột sinh `reader_id_if_active` cùng chỉ mục "
    "UNIQUE bảo đảm quy tắc BR-01.")
fig("cls_reader", "Biểu đồ lớp thực thể của reader-service")
R.p("**circulation-service** (Hình 3.10) quản lý chính sách mượn, phiếu mượn, chi tiết từng cuốn, lịch sử gia hạn và "
    "đặt chỗ. Hạn trả, ngày trả, gia hạn và phạt đều tính trên từng cuốn (LoanItem), nhờ đó diễn tả được việc trả một "
    "phần hay gia hạn riêng một cuốn.")
fig("cls_circulation", "Biểu đồ lớp thực thể của circulation-service", landscape=False)
R.p("**billing-service** (Hình 3.11) quản lý khoản phạt, các lần nộp tiền và bảng ProcessedEvent dùng để chống xử lý "
    "trùng sự kiện. Số tiền còn nợ luôn được tính bằng `amount − tổng payments`, không lưu thành cột riêng.")
fig("cls_billing", "Biểu đồ lớp thực thể của billing-service")
R.p("**Biểu đồ lớp thiết kế.** Hình 3.12 thể hiện các lớp xử lý của circulation-service theo ba tầng. LoanService phụ "
    "thuộc vào hai repository (truy cập bảng của chính service), vào Upstreams (các client HTTP gọi service khác) và vào "
    "EventBus (phát sự kiện). Các service khác có cấu trúc tương tự nhưng đơn giản hơn.")
fig("cls_design_circulation", "Biểu đồ lớp thiết kế của circulation-service")
R.table("Các ràng buộc dữ liệu chính", ["Ràng buộc", "Cách bảo đảm"], [
    ("Một thẻ ACTIVE mỗi bạn đọc", "Cột sinh `library_cards.reader_id_if_active` + UNIQUE"),
    ("Bản sao không nằm trong hai phiếu mở", "Cột sinh `loan_items.copy_id_if_open` + UNIQUE `ux_items_open_copy`"),
    ("Không đặt trùng đầu sách", "UNIQUE(`reader_id_if_active`, `book_id_if_active`) trên reservations"),
    ("Mã vạch, ISBN, số thẻ, tên đăng nhập duy nhất", "Chỉ mục UNIQUE; service dịch tên ràng buộc thành mã lỗi 409"),
    ("Năm xuất bản ≤ năm hiện tại, ngày sinh < hôm nay", "Trigger BEFORE INSERT/UPDATE (CHECK của MySQL không dùng được CURRENT_DATE)"),
    ("Không xóa thứ đang được dùng", "Khóa ngoại RESTRICT; xóa có điều kiện `NOT EXISTS`"),
    ("Không phạt trùng một sự kiện", "Khóa chính (consumer, event_id) của processed_events, ghi cùng transaction với fines"),
], [3600, 5471])

R.h3("3.2.3 Các yêu cầu phi chức năng")
R.table("Các yêu cầu phi chức năng", ["Mã", "Yêu cầu", "Mức đáp ứng"], [
    ("NFR-01", "Bảo mật: mật khẩu băm Argon2, JWT RS256, phân quyền theo vai trò", "Đạt"),
    ("NFR-02", "Toàn vẹn dữ liệu khi truy cập đồng thời", "Đạt; kiểm thử 5 request đồng thời cho mượn một cuốn: đúng 1 thành công"),
    ("NFR-03", "Độc lập triển khai: mỗi service một tiến trình, một Dockerfile", "Đạt"),
    ("NFR-04", "Chịu lỗi: service phụ thuộc không phản hồi thì trả 503, không treo", "Đạt; timeout HTTP 5 giây"),
    ("NFR-05", "Thông báo lỗi thống nhất `{detail, code}`; lỗi 422 liệt kê trường sai", "Đạt"),
    ("NFR-06", "Thời gian lưu theo UTC, API trả ISO 8601", "Đạt"),
    ("NFR-07", "Có kiểm thử tự động cho cả năm service", "Đạt; 391 ca kiểm thử"),
    ("NFR-08", "Hiệu năng dưới tải lớn", "Chưa đo"),
], [1100, 5000, 2971], center_cols=(0,))

R.h2("3.3 Thiết kế kiến trúc, API và cơ sở dữ liệu")
R.h3("3.3.1 Thành phần và quyền sở hữu dữ liệu")
R.table("Các service và bảng sở hữu", ["Service (cổng)", "Bảng sở hữu", "Dùng dữ liệu service khác qua"], [
    ("auth-service (8001)", "users, roles, user_roles, refresh_tokens, audit_logs", "Ngoại lệ duy nhất: đọc readers.id theo user_id khi đăng nhập để đưa reader_id vào JWT"),
    ("catalog-service (8002)", "books, authors, book_authors, publishers, categories, shelves, book_copies", "—"),
    ("reader-service (8003)", "readers, library_cards", "—"),
    ("circulation-service (8004)", "loan_policies, loans, loan_items, loan_renewals, reservations", "HTTP: reader /eligibility, billing /outstanding, catalog /copies/*"),
    ("billing-service (8005)", "fines, payments, processed_events", "Sự kiện RabbitMQ từ circulation"),
], [2400, 3600, 3071])
R.h3("3.3.2 Nguyên tắc thiết kế API")
R.bullets([
    "Địa chỉ dạng `/api/<service>/<tài nguyên>`; dữ liệu trao đổi bằng JSON; hành động nghiệp vụ dùng POST trên tài nguyên con, ví dụ `/reservations/{id}/cancel`, `/copies/{id}/checkout`.",
    "Mọi endpoint yêu cầu JWT, trừ đăng nhập, đăng ký và làm mới token. Vai trò được kiểm bằng dependency `AnyUser`, `StaffUser`, `AdminUser`.",
    "Danh sách hỗ trợ `page`, `size` và trả về `{items, total, page, size}`.",
    "Lỗi luôn có dạng `{\"detail\": \"…\", \"code\": \"…\"}`; mã `code` ổn định để client xử lý.",
    "Tiền trả về dạng chuỗi hai chữ số thập phân (\"45000.00\") để không mất chính xác.",
])
R.table("Các nhóm API chính", ["Nhóm", "Endpoint tiêu biểu", "Quyền"], [
    ("Xác thực", "`POST /api/auth/login`, `/refresh`, `/logout`, `/register`", "Công khai / đã đăng nhập"),
    ("Tài khoản", "`GET|POST /api/auth/users`, `PATCH /api/auth/users/{id}`", "ADMIN"),
    ("Sách", "`GET /api/catalog/books`, `POST|PATCH|DELETE /books`", "Xem: mọi người; ghi: thủ thư"),
    ("Bản sao", "`/api/catalog/copies/{id}/checkout|checkin|hold|release`", "Thủ thư (circulation gọi)"),
    ("Bạn đọc, thẻ", "`/api/readers`, `/api/readers/{id}/cards`, `/card.pdf`, `/eligibility`", "Thủ thư; READER chỉ của mình"),
    ("Mượn, trả", "`POST /api/circulation/loans`, `/returns`, `/loan-items/{id}/renew`", "Thủ thư"),
    ("Đặt chỗ", "`POST|GET /api/circulation/reservations`, `/{id}/cancel`", "Mọi người đã đăng nhập"),
    ("Chính sách, báo cáo", "`/api/circulation/policies`, `/reports/overdue`", "Xem: mọi người; sửa: ADMIN; báo cáo: thủ thư"),
    ("Tiền phạt", "`/api/billing/fines`, `/fines/{id}/payments`, `/fines/{id}/waive`, `/payments`", "Thủ thư; miễn phạt: ADMIN"),
], [2000, 4700, 2371])
R.table("Quy ước mã trạng thái lỗi", ["HTTP", "Ý nghĩa", "Mã lỗi ví dụ"], [
    ("401", "Chưa đăng nhập, token sai hoặc hết hạn", "not_authenticated, token_expired, token_reused"),
    ("403", "Sai vai trò hoặc xem dữ liệu của người khác", "forbidden, account_locked"),
    ("404", "Không có tài nguyên", "not_found, no_open_loan"),
    ("409", "Vi phạm quy tắc nghiệp vụ", "card_invalid, outstanding_fines, loan_limit_reached, copy_not_available"),
    ("422", "Dữ liệu gửi lên sai", "validation_error, category_too_deep"),
    ("503", "Service phụ thuộc không phản hồi", "upstream_unavailable"),
], [900, 3800, 4371], center_cols=(0,))
R.h3("3.3.3 Thiết kế cơ sở dữ liệu")
R.p("Cơ sở dữ liệu `library_db` gồm 22 bảng nghiệp vụ (Bảng 3.12) cùng bảng `schema_migrations` do công cụ migration "
    "quản lý. Quy ước chung: khóa chính BIGINT tự tăng (danh mục nhỏ dùng SMALLINT); trạng thái là VARCHAR kèm CHECK "
    "thay cho ENUM để dễ thay đổi bằng migration; mọi thời điểm lưu theo UTC. Ba view phục vụ tra cứu trực tiếp bằng "
    "SQL: `v_book_availability`, `v_overdue_loans`, `v_reader_debt`.")
R.p("Ngoài lời gọi HTTP, hai service trao đổi dữ liệu qua sự kiện. Bảng 3.13 liệt kê các sự kiện circulation phát ra.")
R.table("Các sự kiện trên exchange library.events", ["Routing key", "Khi nào", "Nội dung chính", "Bên nhận"], [
    ("loan.created", "Ghi phiếu mượn thành công", "loan_id, reader_id, items[]", "(dự phòng)"),
    ("loan.returned", "Mỗi lần nhận trả", "loan_item_id, copy_id, condition", "(dự phòng)"),
    ("loan.returned_late", "Trả trễ hạn", "reader_id, days_late, fine_per_day, amount", "billing → phạt OVERDUE"),
    ("loan.item_lost", "Báo mất khi trả", "reader_id, copy_id, amount = giá bản sao", "billing → phạt LOST"),
], [2100, 2100, 3000, 1871])

# =============================================================================
# CHUONG 4
# =============================================================================
R.h1("CHƯƠNG 4: TRIỂN KHAI BACKEND")
R.p("Phần này trình bày cách cài đặt các chức năng tiêu biểu của từng phân hệ. Mỗi chức năng được mô tả theo ba "
    "tầng (router – service – repository) kèm biểu đồ tuần tự thể hiện tương tác giữa tác nhân và các service. Trong "
    "biểu đồ, tên lifeline ghi kèm service sở hữu (ví dụ «circulation»), mũi tên liền là lời gọi, mũi tên nét đứt là giá "
    "trị trả về, mũi tên đầu mở là thông điệp bất đồng bộ.")

R.h2("4.1 Triển khai các chức năng cho phân hệ Người đọc")
R.h3("4.1.1 Đăng ký, đăng nhập và làm mới token")
R.p("a) Tầng router. `AuthRouter` ở tiền tố `/api/auth` có các endpoint công khai `register`, `login`, `refresh` và "
    "các endpoint cần đăng nhập `logout`, `me`. Đăng ký công khai chỉ tạo được tài khoản vai trò READER.")
R.p("b) Tầng nghiệp vụ. Phương thức `login` tìm tài khoản theo tên đăng nhập, kiểm tra mật khẩu bằng Argon2, ghi lần "
    "đăng nhập cuối, rồi ký cặp token. Khi không có tài khoản, hệ thống vẫn băm một mật khẩu giả để thời gian phản hồi "
    "không làm lộ tên đăng nhập nào tồn tại; lỗi “tài khoản bị khóa” chỉ báo khi mật khẩu đúng.")
R.code("Phương thức login trong AuthService", '''
async def login(self, username: str, password: str) -> TokenPair:
    user = await self.users.get_by_username(username.strip())
    if user is None:
        await passwords.verify_dummy(password)
        raise _invalid_credentials()
    if not await passwords.verify_password(password, user["password_hash"]):
        raise _invalid_credentials()
    if not user["is_active"]:
        raise AppError(403, "account_locked", "Tai khoan da bi khoa")
    await self.users.set_last_login(user["id"], naive_utc_now())
    pair, _ = await self._issue_pair(user)      # ky JWT RS256 + luu refresh token
    await self.db.commit()
    return pair
''')
R.p("c) Tầng dữ liệu. `_issue_pair` đọc `readers.id` theo `user_id` để đưa `reader_id` vào access token, rồi chèn "
    "một dòng `refresh_tokens` chỉ chứa giá trị băm SHA-256 của token. Hình 4.1 mô tả toàn bộ luồng đăng nhập.")
fig("sq_dang_nhap", "Biểu đồ tuần tự chức năng đăng nhập")
R.p("Làm mới token (Hình 4.2) dùng một câu `UPDATE … WHERE jti = :jti AND revoked_at IS NULL AND expires_at > :now`. "
    "Câu lệnh khớp đúng một dòng thì token hợp lệ và bị thu hồi ngay; hai request dùng cùng một token thì chỉ một "
    "request thành công. Nếu token đã thu hồi mà vẫn bị dùng lại, mọi phiên của tài khoản bị đăng xuất.")
fig("sq_refresh", "Biểu đồ tuần tự chức năng làm mới token")

R.h3("4.1.2 Tra cứu sách")
R.p("a) Tầng router. `GET /api/catalog/books` dùng dependency `AnyUser`: mọi vai trò đã đăng nhập đều gọi được. Tham số "
    "lọc gồm `q`, `category_id`, `author_id`, `publisher_id`, `language`, `available_only`, `page`, `size`.")
R.p("b) Tầng dữ liệu. Repository dựng điều kiện WHERE từ các tham số; ký tự `%` và `_` người dùng gõ được escape để không "
    "thành ký tự đại diện. Số bản sao được tính ngay trong câu truy vấn, tác giả của cả trang được nạp bằng một câu "
    "riêng để tránh vấn đề N+1.")
R.code("Câu truy vấn danh sách đầu sách (rút gọn)", '''
SELECT b.id, b.title, b.isbn13, c.name AS category_name, p.name AS publisher_name,
       (SELECT COUNT(*) FROM book_copies WHERE book_id = b.id
                                          AND status <> 'WITHDRAWN') AS total_copies,
       (SELECT COUNT(*) FROM book_copies WHERE book_id = b.id
                                          AND status = 'AVAILABLE')  AS available_copies
FROM books b
LEFT JOIN categories c ON c.id = b.category_id
LEFT JOIN publishers p ON p.id = b.publisher_id
WHERE (b.title LIKE :q ESCAPE '!' OR b.isbn13 LIKE :q
       OR EXISTS (SELECT 1 FROM book_authors ba JOIN authors a ON a.id = ba.author_id
                  WHERE ba.book_id = b.id AND a.full_name LIKE :q ESCAPE '!'))
ORDER BY b.title
LIMIT :limit OFFSET :offset
''')
fig("sq_tra_cuu", "Biểu đồ tuần tự chức năng tra cứu sách")

R.h3("4.1.3 Đặt chỗ và hủy đặt chỗ")
R.p("Đây là chức năng ghi phức tạp nhất mà người đọc tự gọi được: circulation-service phải hỏi reader-service về thẻ và "
    "catalog-service về số bản còn trên kệ trước khi ghi. Người đọc luôn đặt cho chính mình: `reader_id` lấy từ token, "
    "không lấy từ body.")
R.code("Phương thức create trong ReservationService (rút gọn)", '''
async def create(self, actor: CurrentUser, data: ReservationCreate) -> ReservationOut:
    reader_id = self._reader_for(actor, data.reader_id)   # READER: luon la JWT.reader_id
    eligibility = await self.up.reader.eligibility(actor, reader_id)
    if not eligibility["eligible"]:
        raise AppError(409, "card_invalid", "The thu vien khong con hieu luc")
    book = await self.up.catalog.get_book(actor, data.book_id)
    if book["available_copies"] > 0:
        raise AppError(409, "book_available", "Con ban tren ke - den quay muon truc tiep")
    policy = await self.policies.for_reader_type(eligibility["reader_type"])
    active = await self.reservations.count_active_of_reader(reader_id)
    if active >= policy["max_reservations"]:
        raise AppError(409, "reservation_limit_reached", "Vuot so luot dat cho")
    try:
        reservation_id = await self.reservations.insert(
            reader_id=reader_id, book_id=data.book_id)
    except IntegrityError as exc:
        await self.db.rollback()
        if violates(exc, "ux_reservations_active"):
            raise AppError(409, "already_reserved", "Ban doc da dat cho dau sach nay") from None
        raise
    await self.db.commit()
    return await self.get(actor, reservation_id)
''')
R.p("Việc chống đặt trùng không dựa vào một câu SELECT kiểm tra trước, mà dựa vào chỉ mục UNIQUE trên hai cột sinh "
    "của bảng `reservations`: hai request đặt cùng lúc thì cơ sở dữ liệu chặn request thứ hai, service dịch tên ràng "
    "buộc thành mã lỗi `already_reserved`. Hình 4.3 và Hình 4.4 mô tả luồng đặt chỗ và hủy đặt chỗ.")
fig("sq_dat_cho", "Biểu đồ tuần tự chức năng đặt chỗ đầu sách")
fig("sq_huy_dat_cho", "Biểu đồ tuần tự chức năng hủy đặt chỗ")

R.h3("4.1.4 Xem phiếu mượn, khoản phạt và công nợ")
R.p("Các endpoint danh sách `GET /api/circulation/loans`, `GET /api/circulation/reservations`, `GET /api/billing/fines` "
    "dùng chung một quy tắc: nếu người gọi là READER thì service ép điều kiện `reader_id = JWT.reader_id`, bất kể client "
    "gửi tham số gì. Xem chi tiết một bản ghi của người khác trả 404 (như không tồn tại) để người đọc không dò được "
    "mã nào có thật. Riêng công nợ `GET /api/billing/readers/{id}/outstanding` trả 403 khi xem của người khác (Hình 4.5).")
fig("sq_xem_phat", "Biểu đồ tuần tự chức năng xem khoản phạt và công nợ")

R.h2("4.2 Triển khai các chức năng cho phân hệ Thủ thư")
R.h3("4.2.1 Cho mượn sách")
R.p("Luồng cho mượn do circulation-service điều phối và trải qua bốn service. Thứ tự các bước được chọn để thất bại "
    "sớm và rẻ nhất: kiểm tra thẻ, kiểm tra nợ, tra chính sách, khóa theo bạn đọc, đếm số cuốn, rồi mới đổi trạng thái kho.")
R.code("Phương thức borrow trong LoanService (rút gọn)", '''
async def borrow(self, actor: CurrentUser, data: LoanCreate) -> LoanOut:
    eligibility = await self.up.reader.eligibility(actor, data.reader_id)
    if not eligibility["eligible"]:
        raise AppError(409, "card_invalid", "The khong hop le")
    debt = await self.up.billing.outstanding(actor, data.reader_id)
    if debt["has_outstanding"]:
        raise AppError(409, "outstanding_fines", "Ban doc con no phat")
    policy = await self._policy_for(eligibility["reader_type"])
    if not await self.loans.lock_reader(data.reader_id):         # GET_LOCK
        raise AppError(409, "reader_busy", "Ban doc dang duoc xu ly o quay khac")
    checked_out = []
    try:
        open_items = await self.loans.count_open_items(data.reader_id)
        if open_items + len(data.copy_ids) > policy["max_loan_items"]:
            raise AppError(409, "loan_limit_reached", "Vuot so cuon duoc muon")
        for copy_id in data.copy_ids:
            held = await self.reservations.ready_for(data.reader_id, copy_id)
            await self.up.catalog.checkout(actor, copy_id, allow_reserved=held is not None)
            checked_out.append(copy_id)
        loan_id = await self._write_loan(actor, data, eligibility, policy, ...)
    except BaseException:
        await self.db.rollback()
        await self._compensate(actor, checked_out)              # catalog release
        raise
    finally:
        await self.loans.unlock_reader(data.reader_id)
    await self.bus.publish(LOAN_CREATED, {...})
''')
R.p("Điểm đáng chú ý là **bước bù**: nếu đã checkout được một số bản sao ở catalog nhưng bản sau không sẵn hoặc ghi "
    "phiếu lỗi, transaction của circulation bị rollback và các bản đã checkout được gọi `release` để trả về kệ. Kết quả "
    "chạy thử thực tế: cho bạn đọc mượn hai bản trong đó một bản đang được người khác mượn → trả 409, bản còn lại vẫn "
    "AVAILABLE. Hình 4.6 mô tả luồng đầy đủ.")
fig("sq_muon_sach", "Biểu đồ tuần tự chức năng cho mượn sách")

R.h3("4.2.2 Nhận trả sách và lập phạt qua sự kiện")
R.p("Khi nhận trả, circulation khóa dòng mượn chưa trả của bản sao bằng `SELECT … FOR UPDATE OF li`, tìm người đặt chờ "
    "sớm nhất (nếu sách còn tốt), rồi **gọi catalog checkin trước mọi lệnh ghi** của mình. Thứ tự này được chọn sau khi "
    "phát hiện một lỗi khóa chéo khi chạy thử năm service thật: lệnh `UPDATE reservations SET copy_id = …` kiểm tra khóa "
    "ngoại tới `book_copies` nên giữ khóa đọc trên dòng bản sao tới lúc commit; nếu ghi trước rồi mới gọi catalog, catalog "
    "phải chờ circulation, còn circulation chờ catalog trả lời, dẫn tới treo tới khi hết thời gian chờ.")
R.code("Xử lý sự kiện lập phạt trong billing-service (rút gọn)", '''
FINE_BY_EVENT = {"loan.returned_late": FineType.OVERDUE,
                 "loan.item_lost":     FineType.LOST}

async def handle_fine_event(db: SqlDb, envelope: EventEnvelope) -> int | None:
    fine_type = FINE_BY_EVENT.get(envelope.type)
    try:
        await db.execute(_MARK_PROCESSED, {"consumer": CONSUMER,
                         "event_id": envelope.event_id, "event_type": envelope.type})
    except IntegrityError as exc:
        await db.rollback()
        if violates(exc, "PRIMARY"):      # da xu ly event nay roi -> bo qua
            return None
        raise
    amount = Decimal(str(envelope.payload.get("amount", "0")))
    fine_id = None
    if amount > 0:
        fine_id = await db.insert(_INSERT_FINE, {"reader_id": envelope.payload["reader_id"],
                                  "fine_type": fine_type, "amount": amount,
                                  "status": FineStatus.UNPAID, ...})
    await db.commit()                     # processed_events va fines cung mot transaction
    return fine_id
''')
R.p("Vì `processed_events` và `fines` được ghi trong cùng một transaction, việc RabbitMQ gửi lại cùng một sự kiện chỉ "
    "làm câu INSERT thứ hai vi phạm khóa chính và bị bỏ qua. Kết quả chạy thử: gửi sự kiện `loan.item_lost` hai lần → "
    "chỉ một khoản phạt LOST 100.000đ. Hình 4.7 mô tả toàn bộ luồng trả sách.")
fig("sq_tra_sach", "Biểu đồ tuần tự chức năng nhận trả sách và lập phạt tự động")

R.h3("4.2.3 Gia hạn sách")
R.p("Gia hạn được làm cho từng cuốn. Service khóa dòng `loan_items`, đếm số lần đã gia hạn, hỏi catalog mã đầu sách để "
    "kiểm tra có người đặt chờ hay không, rồi dời hạn bằng câu `UPDATE … WHERE due_date = :old AND returned_at IS NULL` "
    "và ghi lịch sử vào `loan_renewals` (Hình 4.8).")
fig("sq_gia_han", "Biểu đồ tuần tự chức năng gia hạn sách")

R.h3("4.2.4 Cấp thẻ thư viện")
R.p("Để hai yêu cầu cấp thẻ cho cùng một bạn đọc không gây deadlock, service khóa dòng `readers` trước, cho các thẻ ACTIVE "
    "đã quá hạn hết hiệu lực, rồi chèn thẻ mới. Số thẻ có dạng `TC-0011` sinh từ id nên phải cập nhật sau khi chèn (Hình 4.9). "
    "Thẻ có thể xuất ra PDF kích thước 85,6 × 54 mm kèm mã vạch Code128 bằng thư viện reportlab.")
fig("sq_cap_the", "Biểu đồ tuần tự chức năng cấp thẻ thư viện")

R.h3("4.2.5 Thu tiền phạt")
R.code("Phương thức pay trong FineService (rút gọn)", '''
async def pay(self, user: CurrentUser, fine_id: int, data: PaymentCreate) -> FineDetailOut:
    fine = await self._lock_unpaid(fine_id, "Khoan phat da thanh toan xong hoac da duoc mien")
    paid = await self.payments.paid_total(fine["id"])      # doc SAU khi da khoa dong
    remaining = fine["amount"] - paid
    if data.amount > remaining:
        raise AppError(409, "payment_exceeds_remaining", "So tien nop vuot qua so con no")
    await self.payments.insert(fine_id=fine["id"], amount=data.amount,
                               method=data.method, staff_id=user.id, notes=data.notes)
    if paid + data.amount >= fine["amount"]:
        await self.fines.set_status(fine["id"], FineStatus.PAID)
    await self.db.commit()
    return await self._detail(fine["id"])
''')
R.p("Tổng tiền đã nộp được đọc **sau khi** khóa dòng khoản phạt, nên hai thủ thư thu tiền cùng một khoản phải chạy nối "
    "tiếp và không thể thu vượt số còn nợ (Hình 4.10).")
fig("sq_nop_phat", "Biểu đồ tuần tự chức năng thu tiền phạt")

R.h2("4.3 Triển khai các chức năng cho phân hệ Quản trị")
R.h3("4.3.1 Quản trị tài khoản")
R.p("Các endpoint `/api/auth/users` dùng dependency `AdminUser`. Vì token có thể còn hạn sau khi admin bị khóa, service "
    "đọc lại tài khoản của chính admin từ cơ sở dữ liệu trước mỗi thao tác. Khi sửa, chỉ các cột thay đổi được ghi; vai "
    "trò được so sánh cũ/mới để chỉ xóa và chèn phần khác biệt; khóa tài khoản đồng thời thu hồi mọi refresh token. "
    "Nhật ký `audit_logs` lưu giá trị trước và sau dạng JSON, không bao giờ chứa mật khẩu (Hình 4.11).")
fig("sq_quan_tri_tk", "Biểu đồ tuần tự chức năng quản trị tài khoản")
R.h3("4.3.2 Miễn phạt")
R.p("Miễn phạt chỉ dành cho ADMIN. Khoản phạt được khóa dòng và chỉ chuyển sang WAIVED khi đang UNPAID; lý do và mã "
    "người miễn được nối vào ghi chú để truy vết (Hình 4.12).")
fig("sq_mien_phat", "Biểu đồ tuần tự chức năng miễn phạt")
R.h3("4.3.3 Sửa chính sách mượn")
R.p("Admin sửa các tham số của chính sách theo loại bạn đọc. Mỗi phiếu mượn đã chốt `policy_id` lúc mượn và hạn trả "
    "đã được tính sẵn, nên thay đổi chính sách chỉ ảnh hưởng tới phiếu mượn mới (Hình 4.13).")
fig("sq_chinh_sach", "Biểu đồ tuần tự chức năng sửa chính sách mượn")
R.table("Chính sách mượn mặc định", ["Loại bạn đọc", "Số cuốn", "Số ngày", "Gia hạn", "Ngày/lần", "Phạt/ngày", "Đặt chỗ"], [
    ("Sinh viên (STUDENT)", "5", "14", "2", "7", "2.000đ", "3"),
    ("Giảng viên (TEACHER)", "8", "30", "3", "14", "1.500đ", "5"),
    ("Cán bộ (STAFF)", "6", "21", "2", "10", "1.500đ", "4"),
    ("Bạn đọc tự do (PUBLIC)", "3", "10", "1", "5", "3.000đ", "2"),
], [2500, 1050, 1050, 1050, 1100, 1250, 1071], center_cols=(1, 2, 3, 4, 5, 6))

R.h2("4.4 Kiểm thử và triển khai ứng dụng")
R.h3("4.4.1 Kiểm thử")
R.p("Kiểm thử tự động chạy bằng lệnh `python task.py test`, lần lượt cho thư viện dùng chung và năm service, trên cơ sở "
    "dữ liệu kiểm thử `library_test_db` được tạo lại cho mỗi phiên. Bảng 4.2 là kết quả lần chạy ngày 27/11/2026.")
R.table("Kết quả kiểm thử tự động", ["Dự án kiểm thử", "Nội dung chính", "Đạt", "Lỗi"], [
    ("libs/common", "Kết nối, SqlDb, JWT, sự kiện, quyền sở hữu bảng, không ORM", "85", "0"),
    ("auth-service", "Đăng nhập, xoay vòng token, phát hiện token bị đánh cắp, quản trị tài khoản", "27", "0"),
    ("catalog-service", "Sách, danh mục 3 cấp, bản sao, đổi trạng thái đồng thời", "85", "0"),
    ("reader-service", "Hồ sơ, cấp/gia hạn/khóa thẻ, tư cách mượn, thẻ PDF", "63", "0"),
    ("circulation-service", "Mượn, trả, gia hạn, đặt chỗ, bước bù, báo cáo quá hạn", "59", "6"),
    ("billing-service", "Lập phạt từ sự kiện, chống trùng, nộp tiền, miễn phạt, đối soát", "66", "0"),
    ("Tổng", "", "385", "6"),
], [2300, 4771, 1000, 1000], center_cols=(2, 3))
R.p("Sáu ca lỗi của circulation-service (`test_muon_nhieu_cuon`, `test_giang_vien_han_30_ngay`, `test_tra_tre_phat_qua_event`, "
    "`test_tra_sach_co_nguoi_dat_thi_giu_cho_va_chi_nguoi_do_muon_duoc`, `test_gia_han_toi_da_so_lan`, "
    "`test_bao_cao_qua_han_khop_voi_db`) đều lệch đúng một ngày. Nguyên nhân nằm ở mã kiểm thử: giá trị mong đợi tính "
    "theo ngày giờ máy (UTC+7), trong khi service tính theo ngày UTC, nên khi chạy trong khoảng 0h–7h sáng giờ Việt Nam "
    "hai ngày khác nhau. Mã nghiệp vụ không sai; cách khắc phục là cho bộ kiểm thử lấy ngày theo UTC giống service.")
R.p("Ngoài kiểm thử tự động, hệ thống được chạy thử end-to-end qua gateway bằng năm collection Postman (một collection "
    "cho mỗi service). Bảng 4.3 là một số ca tiêu biểu.")
R.table("Một số ca kiểm thử tiêu biểu", ["ID", "Ca kiểm thử", "Đầu vào chính", "Mong đợi", "Thực tế"], [
    ("TC-01", "Đăng nhập sai mật khẩu", "username đúng, password sai", "401 invalid_credentials", "Đạt"),
    ("TC-02", "Dùng lại refresh token đã thu hồi", "refresh token cũ", "401 token_reused, mọi phiên bị thu hồi", "Đạt"),
    ("TC-03", "READER xem hồ sơ người khác", "GET /readers/{id khác}", "403 forbidden", "Đạt"),
    ("TC-04", "5 request cho mượn cùng một bản sao", "đồng thời", "1 thành công, 4 lỗi 409", "Đạt"),
    ("TC-05", "Cho mượn khi còn nợ phạt", "reader nợ 22.000đ", "409 outstanding_fines", "Đạt"),
    ("TC-06", "Mượn hai bản, một bản không sẵn", "copy_ids [4, 6]", "409; bản 4 trở về AVAILABLE", "Đạt"),
    ("TC-07", "Trả trễ 15 ngày, bạn đọc tự do", "3.000đ/ngày", "overdue_fine = 45.000đ, phạt UNPAID", "Đạt"),
    ("TC-08", "Sự kiện mất sách gửi hai lần", "cùng event_id", "Chỉ 1 khoản phạt LOST", "Đạt"),
    ("TC-09", "Đặt chỗ khi sách còn trên kệ", "available_copies > 0", "409 book_available", "Đạt"),
    ("TC-10", "READER hủy lượt READY", "reservation READY", "403", "Đạt"),
    ("TC-11", "Nộp vượt số còn nợ", "amount > remaining", "409 payment_exceeds_remaining", "Đạt"),
    ("TC-12", "Admin tự bỏ quyền ADMIN", "PATCH chính mình", "409 cannot_modify_self", "Đạt"),
], [800, 2500, 2100, 2771, 900], center_cols=(0, 4), font_sz=21)

R.h3("4.4.2 Đóng gói ứng dụng")
R.p("Mỗi service có một Dockerfile riêng, cài thư viện dùng chung `libs/common` và mã nguồn của service. Tệp "
    "`docker-compose.yml` mô tả RabbitMQ, Nginx gateway và năm service; khóa bí mật JWT chỉ được gắn vào container của "
    "auth-service, các service khác chỉ nhận khóa công khai.")
R.code("Một phần tệp docker-compose.yml", '''
rabbitmq:
  image: rabbitmq:4-management-alpine
  healthcheck:
    test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
gateway:
  image: nginx:1.27-alpine
  ports: ["${GATEWAY_PORT:-8000}:80"]
  volumes:
    - ./gateway/default.conf.template:/etc/nginx/templates/default.conf.template:ro
auth-service:
  build: { context: ., dockerfile: services/auth-service/Dockerfile }
  environment:
    JWT_PRIVATE_KEY_PATH: /run/keys/jwt_private.pem
    ACCESS_TTL_MINUTES: ${ACCESS_TTL_MINUTES:-15}
    REFRESH_TTL_DAYS: ${REFRESH_TTL_DAYS:-7}
  volumes:
    - ./keys/jwt_public.pem:/run/keys/jwt_public.pem:ro
    - ./keys/jwt_private.pem:/run/keys/jwt_private.pem:ro   # chi auth-service
''')
R.h3("4.4.3 Triển khai ứng dụng")
R.table("Yêu cầu môi trường triển khai", ["Hạng mục", "Yêu cầu"], [
    ("Hệ điều hành", "Windows 10/11, Linux hoặc macOS"),
    ("Python", "3.12 (chạy service trên máy phát triển)"),
    ("Cơ sở dữ liệu", "MySQL 8, cơ sở dữ liệu library_db và library_test_db"),
    ("Container", "Docker Desktop / Docker Engine kèm Docker Compose"),
    ("Cổng mạng", "8000 (gateway), 8001–8005 (service), 3306 (MySQL), 5672 và 15672 (RabbitMQ)"),
], [2300, 6771])
R.p("Các bước triển khai:")
R.numbered([
    "Chạy `python task.py setup` để tạo môi trường ảo và cài thư viện; `python task.py keys` để sinh cặp khóa RSA cho JWT.",
    "Sao chép `.env.example` thành `.env`, điền thông tin kết nối MySQL và RabbitMQ.",
    "Chạy `python task.py db-migrate` rồi `python task.py seed` để tạo bảng và dữ liệu mẫu.",
    "Chạy `python task.py dev` để khởi động năm service cùng RabbitMQ và gateway; mở `http://localhost:8000/docs` để xem tài liệu API.",
    "Import năm collection Postman trong thư mục `postman/` để chạy thử các luồng nghiệp vụ.",
])
fig("trien_khai", "Sơ đồ triển khai hệ thống")

# =============================================================================
# KET LUAN, TAI LIEU THAM KHAO
# =============================================================================
R.h1("KẾT LUẬN")
R.p("**Kết quả đạt được.**")
R.bullets([
    "Về kiến thức: nắm và vận dụng được kiến trúc microservice, thiết kế REST API, xác thực JWT RS256 không trạng thái, giao tiếp bất đồng bộ qua RabbitMQ, kỹ thuật bước bù và xử lý sự kiện idempotent, kiểm soát truy cập đồng thời ở tầng cơ sở dữ liệu.",
    "Về sản phẩm: hoàn thành năm service (auth, catalog, reader, circulation, billing) với cơ sở dữ liệu 22 bảng, API gateway Nginx, đóng gói bằng Docker Compose; hỗ trợ đầy đủ nghiệp vụ của ba vai trò Admin, Thủ thư và Người đọc.",
    "Về phân tích thiết kế: xây dựng bộ biểu đồ UML gồm biểu đồ ca sử dụng tổng quát và theo từng phân hệ, biểu đồ lớp cho từng service, biểu đồ trạng thái và mười bốn biểu đồ tuần tự cho các luồng chính.",
    "Về chất lượng: 391 ca kiểm thử tự động, 385 ca đạt; 6 ca lỗi đã xác định nguyên nhân do bộ kiểm thử tính ngày theo giờ địa phương.",
])
R.p("**Những hạn chế của đề tài.**")
R.bullets([
    "Chưa có giao diện người dùng; người đọc chưa nhận được thông báo khi sách được giữ hoặc sắp đến hạn trả.",
    "Năm service dùng chung một máy chủ MySQL; ranh giới dữ liệu được giữ bằng quy ước và kiểm thử, chưa tách vật lý.",
    "Chưa đo hiệu năng dưới tải và chưa có giám sát tập trung (log, metrics, tracing).",
    "Quét hết hạn giữ chỗ đang gọi thủ công qua API, chưa có bộ lập lịch chạy định kỳ.",
])
R.p("**Hướng phát triển.**")
R.bullets([
    "Xây dựng giao diện web cho ba vai trò, dùng chính bộ Postman làm hợp đồng giao tiếp.",
    "Thêm notification-service tiêu thụ các sự kiện sẵn có (`loan.created`, `loan.returned`) để gửi email nhắc hạn, báo sách đã về.",
    "Tách cơ sở dữ liệu theo service, bổ sung lập lịch định kỳ, giám sát tập trung và CI/CD.",
    "Đo và tối ưu hiệu năng; sửa bộ kiểm thử circulation để tính ngày theo UTC.",
])

R.h1("TÀI LIỆU THAM KHẢO")
refs = [
    "Roy T. Fielding (2000), Architectural Styles and the Design of Network-based Software Architectures, Doctoral dissertation, University of California, Irvine.",
    "Sam Newman (2021), Building Microservices, 2nd Edition, O’Reilly Media.",
    "Chris Richardson (2018), Microservices Patterns: With Examples in Java, Manning Publications.",
    "FastAPI Documentation, https://fastapi.tiangolo.com, truy cập tháng 11/2026.",
    "Oracle, MySQL 8.0 Reference Manual, https://dev.mysql.com/doc/refman/8.0/en/, truy cập tháng 11/2026.",
    "M. Jones, J. Bradley, N. Sakimura (2015), RFC 7519 – JSON Web Token (JWT), IETF.",
    "A. Biryukov, D. Dinu, D. Khovratovich, S. Josefsson (2021), RFC 9106 – Argon2 Memory-Hard Function for Password Hashing, IETF.",
    "RabbitMQ Documentation, https://www.rabbitmq.com/docs, truy cập tháng 11/2026.",
    "Docker Documentation, https://docs.docker.com, truy cập tháng 11/2026.",
    "NGINX Documentation, https://nginx.org/en/docs/, truy cập tháng 11/2026.",
    "SQLAlchemy 2.0 Documentation, https://docs.sqlalchemy.org/en/20/, truy cập tháng 11/2026.",
    "pytest Documentation, https://docs.pytest.org, truy cập tháng 11/2026.",
    "Object Management Group (2017), Unified Modeling Language Specification, Version 2.5.1.",
    "Visual Paradigm, Visual Paradigm User’s Guide, https://www.visual-paradigm.com/support/documents/, truy cập tháng 11/2026.",
]
R.table(None, None, [(f"[{i + 1}]", r) for i, r in enumerate(refs)], [700, 8371], center_cols=(0,))

R.save(OUT)
print("saved", OUT)
