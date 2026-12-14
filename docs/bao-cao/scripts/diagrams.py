"""Dinh nghia toan bo so do cua bao cao. Chay: python diagrams.py <out_dir>"""
from __future__ import annotations

import sys
from pathlib import Path

from vp import ClassDiagram, FreeDiagram, SequenceDiagram, UseCaseDiagram

D: dict[str, str] = {}

SYS = "Hệ thống quản lý thư viện (Backend API – Microservice)"

# =========================================================================
# USE CASE
# =========================================================================

# --- Tong quat ------------------------------------------------------------
u = UseCaseDiagram(SYS, 1340, 1010, (170, 120, 1000, 875))
u.actor("U", 75, 10, "Người dùng")
u.actor("R", 75, 470, "Người đọc")
u.actor("L", 1260, 380, "Thủ thư")
u.actor("A", 1260, 790, "Admin")
u.uc("login", 360, 180, "Đăng nhập, đăng xuất")
u.arc("R", [
    ("reg", "Đăng ký tài khoản"), ("search", "Tra cứu sách"), ("profile", "Xem hồ sơ, tải thẻ PDF"),
    ("resv", "Đặt chỗ, hủy đặt chỗ"), ("myloans", "Xem phiếu mượn của mình"),
    ("myfines", "Xem khoản phạt, công nợ"),
], 470, 300, 900, "right")
u.arc("L", [
    ("books", "Quản lý đầu sách, danh mục"), ("copies", "Quản lý bản sao"),
    ("readers", "Quản lý bạn đọc, thẻ"), ("borrow", "Cho mượn sách"), ("return", "Nhận trả sách"),
    ("renew", "Gia hạn sách"), ("pay", "Thu tiền phạt"), ("report", "Báo cáo quá hạn"),
], 480, 200, 760, "left")
u.uc("users", 930, 880, "Quản trị tài khoản")
u.uc("waive", 900, 950, "Miễn phạt, sửa chính sách")
u.general("R", "U")
u.general("A", "L")
u.links.append(("genpath", "L", "U", [(1260, 40), (100, 40)]))
u.assoc("U", "login")
for k in ["reg", "search", "profile", "resv", "myloans", "myfines"]:
    u.assoc("R", k)
for k in ["books", "copies", "readers", "borrow", "return", "renew", "pay", "report"]:
    u.assoc("L", k)
for k in ["users", "waive"]:
    u.assoc("A", k)
D["uc_tong_quat"] = u.render()

# --- Nguoi doc ------------------------------------------------------------
u = UseCaseDiagram("Phân hệ Người đọc", 1180, 860, (170, 20, 990, 820))
u.actor("R", 80, 390, "Người đọc")
u.arc("R", [
    ("reg", "Đăng ký tài khoản"), ("login", "Đăng nhập"), ("refresh", "Làm mới token"),
    ("logout", "Đăng xuất"), ("search", "Tra cứu sách"), ("profile", "Xem hồ sơ, thẻ thư viện"),
    ("resv", "Đặt chỗ đầu sách"), ("cancel", "Hủy đặt chỗ (PENDING)"),
    ("loans", "Xem phiếu mượn, nội quy"), ("fines", "Xem khoản phạt, công nợ"),
], 450, 75, 790, "right")
u.uc("detail", 990, 340, "Xem chi tiết đầu sách")
u.uc("pdf", 990, 440, "Tải thẻ thư viện PDF")
u.uc("elig", 990, 580, "Kiểm tra tư cách mượn")
for k in ["reg", "login", "refresh", "logout", "search", "profile", "loans", "fines", "resv", "cancel"]:
    u.assoc("R", k)
u.include("resv", "elig")
u.extend("cancel", "resv")
u.extend("detail", "search")
u.extend("pdf", "profile")
D["uc_nguoi_doc"] = u.render()

# --- Thu thu --------------------------------------------------------------
u = UseCaseDiagram("Phân hệ Thủ thư", 1300, 1120, (170, 20, 1110, 1080))
u.actor("L", 80, 520, "Thủ thư")
left = [
    ("books", "Quản lý đầu sách"), ("refs", "Quản lý tác giả, NXB,\ndanh mục, kệ"),
    ("copies", "Nhập bản sao,\nđổi trạng thái bản sao"), ("readers", "Lập, sửa hồ sơ bạn đọc"),
    ("cards", "Cấp, gia hạn, khóa thẻ"), ("resv", "Đặt chỗ hộ, hủy lượt READY"),
    ("borrow", "Cho mượn sách"), ("return", "Nhận trả sách"), ("renew", "Gia hạn sách"),
    ("expire", "Quét hết hạn giữ chỗ"), ("pay", "Thu tiền phạt"), ("manual", "Lập phạt thủ công"),
    ("report", "Báo cáo quá hạn, đối soát"),
]
u.arc("L", left, 560, 75, 1035, "right")
u.uc("elig", 1100, 500, "Kiểm tra tư cách mượn")
u.uc("debt", 1100, 600, "Kiểm tra công nợ phạt")
u.uc("hold", 1100, 710, "Giữ sách cho người đặt")
u.uc("autofine", 1100, 810, "Lập phạt tự động (event)")
for k, _ in left:
    u.assoc("L", k)
u.include("borrow", "elig")
u.include("borrow", "debt")
u.extend("hold", "return")
u.extend("autofine", "return")
D["uc_thu_thu"] = u.render()

# --- Admin ----------------------------------------------------------------
u = UseCaseDiagram("Phân hệ Quản trị", 1000, 640, (230, 20, 740, 600))
u.actor("A", 90, 340, "Admin")
u.actor("L", 90, 60, "Thủ thư")
u.general("A", "L")
for k, x, y, t in [
    ("users", 450, 110, "Quản lý tài khoản"),
    ("create", 790, 70, "Tạo tài khoản\nthủ thư, admin"),
    ("roles", 790, 180, "Gán, bỏ vai trò"),
    ("lock", 790, 290, "Khóa, mở khóa tài khoản"),
    ("audit", 790, 400, "Ghi nhật ký kiểm toán"),
    ("waive", 450, 330, "Miễn phạt"),
    ("policy", 450, 450, "Sửa chính sách mượn"),
    ("all", 450, 560, "Toàn bộ chức năng Thủ thư"),
]:
    u.uc(k, x, y, t)
for k in ["users", "waive", "policy"]:
    u.assoc("A", k)
u.extend("create", "users")
u.extend("roles", "users")
u.extend("lock", "users")
u.include("users", "audit")
u.ucs["all"] = (450, 560, u.ucs["all"][2], u.ucs["all"][3], u.ucs["all"][4])
u.assoc("A", "all")
D["uc_admin"] = u.render()

# =========================================================================
# CLASS (thuc the, theo service)
# =========================================================================

c = ClassDiagram(1180, 560)
c.package(10, 10, 760, 540, "auth-service")
c.default_stereo = "«entity»"
c.cls("User", 40, 60, "User", [
    "-id : bigint", "-username : varchar(50)", "-password_hash : varchar(255)",
    "-full_name : varchar(150)", "-email : varchar(150)", "-phone : varchar(20)",
    "-is_active : boolean", "-last_login_at : datetime", "-created_at : datetime",
], ["+isLocked() : boolean"])
c.cls("Role", 470, 60, "Role", ["-id : smallint", "-code : varchar(30)", "-name : varchar(100)", "-description : text"])
c.cls("UserRole", 470, 250, "UserRole", ["-user_id : bigint", "-role_id : smallint"])
c.cls("RefreshToken", 40, 370, "RefreshToken", [
    "-id : bigint", "-jti : char(32)", "-token_hash : char(64)",
    "-expires_at : datetime", "-revoked_at : datetime", "-replaced_by : bigint",
], ["+isActive(now) : boolean"])
c.cls("AuditLog", 470, 370, "AuditLog", [
    "-id : bigint", "-action : varchar(50)", "-table_name : varchar(50)",
    "-record_id : bigint", "-old_data : json", "-new_data : json",
])
c.cls("Reader", 860, 60, "Reader", ["-id : bigint", "-user_id : bigint"], stereo="«reader-service»", ghost=True)
c.rel("User", "UserRole", "comp", "1", "0..*", sa=("r", 0.55), sb=("l", 0.5))
c.rel("Role", "UserRole", "assoc", "1", "0..*", sa="b", sb="t")
c.rel("User", "RefreshToken", "comp", "1", "0..*", sa="b", sb="t")
c.rel("User", "AuditLog", "assoc", "0..1", "0..*", label="thực hiện", sa=("r", 0.9), sb=("l", 0.3))
c.rel("Reader", "User", "dep", "", "", label="user_id (đọc khi login)", sa="l", sb=("r", 0.15))
D["cls_auth"] = c.render()

c = ClassDiagram(1200, 760)
c.package(10, 10, 1180, 740, "catalog-service")
c.default_stereo = "«entity»"
c.cls("Book", 420, 50, "Book", [
    "-id : bigint", "-title : varchar(300)", "-subtitle : varchar(300)", "-isbn13 : varchar(20)",
    "-publish_year : smallint", "-edition : varchar(50)", "-language : varchar(50)",
    "-page_count : int", "-description : text", "-cover_image_url : varchar(500)",
], ["+availableCopies() : int"])
c.cls("Author", 40, 50, "Author", [
    "-id : bigint", "-full_name : varchar(150)", "-pen_name : varchar(150)",
    "-nationality : varchar(100)", "-birth_year : smallint", "-death_year : smallint",
])
c.cls("BookAuthor", 40, 330, "BookAuthor", ["-author_order : smallint", "-role : AuthorRole"])
c.cls("Publisher", 860, 50, "Publisher", ["-id : bigint", "-name : varchar(200)", "-address : varchar(300)", "-phone : varchar(20)", "-email : varchar(150)"])
c.cls("Category", 860, 290, "Category", ["-id : bigint", "-code : varchar(30)", "-name : varchar(150)", "-level : smallint {1..3}"])
c.cls("BookCopy", 420, 470, "BookCopy", [
    "-id : bigint", "-barcode : varchar(50)", "-status : CopyStatus",
    "-condition_note : varchar(300)", "-acquired_date : date", "-price : decimal(12,2)",
], ["+checkout(allowReserved)", "+checkin(condition, hold)", "+hold()", "+release()"])
c.cls("Shelf", 860, 520, "Shelf", ["-id : bigint", "-code : varchar(20)", "-location : varchar(200)", "-capacity : int"])
c.cls("CopyStatus", 40, 500, "CopyStatus", ["AVAILABLE", "ON_LOAN", "RESERVED", "DAMAGED", "LOST", "WITHDRAWN"], stereo="«enumeration»")
c.rel("Book", "BookAuthor", "comp", "1", "1..*", sa=("l", 0.75), sb=("r", 0.4))
c.rel("Author", "BookAuthor", "assoc", "1", "0..*", sa="b", sb="t")
c.rel("Publisher", "Book", "assoc", "0..1", "0..*", sa=("l", 0.5), sb=("r", 0.25))
c.rel("Category", "Book", "assoc", "0..1", "0..*", sa=("l", 0.4), sb=("r", 0.7))
c.rel("Category", "Category", "assoc", "0..1", "0..*", label="cha", sa=("r", 0.3), sb=("r", 0.75))
c.rel("Book", "BookCopy", "comp", "1", "0..*", sa="b", sb="t")
c.rel("Shelf", "BookCopy", "assoc", "0..1", "0..*", sa=("l", 0.4), sb=("r", 0.4))
c.rel("BookCopy", "CopyStatus", "dep", sa=("l", 0.3), sb=("r", 0.3))
D["cls_catalog"] = c.render()

c = ClassDiagram(1000, 520)
c.package(10, 10, 700, 500, "reader-service")
c.default_stereo = "«entity»"
c.cls("Reader", 40, 60, "Reader", [
    "-id : bigint", "-full_name : varchar(150)", "-date_of_birth : date", "-gender : Gender",
    "-id_number : varchar(30)", "-address : varchar(300)", "-phone : varchar(20)",
    "-email : varchar(150)", "-reader_type : ReaderType", "-user_id : bigint",
], ["+eligibility() : Eligibility"])
c.cls("LibraryCard", 400, 60, "LibraryCard", [
    "-id : bigint", "-card_number : varchar(30)", "-issue_date : date",
    "-expiry_date : date", "-status : CardStatus", "-notes : varchar(300)",
    "-reader_id_if_active : bigint «GEN»",
], ["+isValid() : boolean", "+renew(expiry)", "+setStatus(to)", "+toPdf() : bytes"])
c.cls("ReaderType", 40, 380, "ReaderType", ["STUDENT", "TEACHER", "STAFF", "PUBLIC"], stereo="«enumeration»")
c.cls("CardStatus", 400, 380, "CardStatus", ["ACTIVE", "EXPIRED", "LOCKED", "LOST"], stereo="«enumeration»")
c.cls("User", 790, 60, "User", ["-id : bigint", "-username"], stereo="«auth-service»", ghost=True)
c.rel("Reader", "LibraryCard", "comp", "1", "0..*  {tối đa 1 ACTIVE}", sa=("r", 0.35), sb=("l", 0.35))
c.rel("Reader", "User", "dep", "", "", label="user_id 0..1", sa=("t", 0.5), sb=("t", 0.5))
c.rel("Reader", "ReaderType", "dep", sa="b", sb="t")
c.rel("LibraryCard", "CardStatus", "dep", sa="b", sb="t")
D["cls_reader"] = c.render()
# sua duong dep Reader->User (di vong tren)
D["cls_reader"] = D["cls_reader"]

c = ClassDiagram(1240, 860)
c.package(10, 10, 860, 840, "circulation-service")
c.default_stereo = "«entity»"
c.cls("LoanPolicy", 40, 50, "LoanPolicy", [
    "-id : smallint", "-reader_type : ReaderType", "-max_loan_items : smallint",
    "-loan_period_days : smallint", "-max_renewals : smallint", "-renewal_period_days : smallint",
    "-fine_per_day : decimal(10,2)", "-max_reservations : smallint", "-is_active : boolean",
])
c.cls("Loan", 470, 50, "Loan", [
    "-id : bigint", "-reader_id : bigint", "-library_card_id : bigint", "-staff_id : bigint",
    "-loan_date : date", "-status : LoanStatus", "-notes : varchar(300)",
], ["+refreshStatus()"])
c.cls("LoanItem", 470, 330, "LoanItem", [
    "-id : bigint", "-copy_id : bigint", "-due_date : date", "-returned_at : datetime",
    "-return_condition : ReturnCondition", "-copy_id_if_open : bigint «GEN»",
], ["+daysLate(asOf) : int", "+renew(days)"])
c.cls("LoanRenewal", 470, 600, "LoanRenewal", ["-id : bigint", "-old_due_date : date", "-new_due_date : date", "-renewed_at : datetime", "-staff_id : bigint"])
c.cls("Reservation", 40, 390, "Reservation", [
    "-id : bigint", "-reader_id : bigint", "-book_id : bigint", "-copy_id : bigint",
    "-reserved_at : datetime", "-status : ReservationStatus", "-expires_at : datetime",
], ["+queuePosition() : int", "+cancel()", "+expire()"])
c.cls("Reader", 960, 60, "Reader", ["-id : bigint"], stereo="«reader-service»", ghost=True)
c.cls("LibraryCard", 960, 200, "LibraryCard", ["-id : bigint"], stereo="«reader-service»", ghost=True)
c.cls("BookCopy", 960, 380, "BookCopy", ["-id : bigint", "-status"], stereo="«catalog-service»", ghost=True)
c.cls("Book", 960, 760, "Book", ["-id : bigint"], stereo="«catalog-service»", ghost=True)
c.rel("LoanPolicy", "Loan", "assoc", "1", "0..*", label="chốt lúc mượn", sa=("r", 0.3), sb=("l", 0.3))
c.rel("Loan", "LoanItem", "comp", "1", "1..*", sa="b", sb="t")
c.rel("LoanItem", "LoanRenewal", "comp", "1", "0..*", sa="b", sb="t")
c.rel("Loan", "Reader", "dep", label="reader_id", sa=("r", 0.25), sb=("l", 0.5))
c.rel("Loan", "LibraryCard", "dep", label="library_card_id", sa=("r", 0.6), sb=("l", 0.5))
c.rel("LoanItem", "BookCopy", "dep", label="copy_id", sa=("r", 0.4), sb=("l", 0.5))
c.rel("Reservation", "Book", "dep", label="book_id", sa=("b", 0.5), sb=("l", 0.6))
c.rel("Reservation", "LoanPolicy", "dep", label="max_reservations", sa="t", sb="b")
D["cls_circulation"] = c.render()

c = ClassDiagram(1120, 560)
c.package(10, 10, 740, 540, "billing-service")
c.default_stereo = "«entity»"
c.cls("Fine", 40, 60, "Fine", [
    "-id : bigint", "-loan_item_id : bigint", "-reader_id : bigint", "-fine_type : FineType",
    "-amount : decimal(10,2)", "-status : FineStatus", "-issued_at : datetime", "-notes : varchar(300)",
], ["+remaining() : decimal", "+pay(amount, method)", "+waive(reason)"])
c.cls("Payment", 420, 60, "Payment", [
    "-id : bigint", "-amount : decimal(10,2)", "-paid_at : datetime", "-method : PaymentMethod",
    "-staff_id : bigint", "-notes : varchar(300)",
])
c.cls("ProcessedEvent", 420, 330, "ProcessedEvent", ["-consumer : varchar(50)", "-event_id : char(32)", "-event_type : varchar(50)", "-processed_at : datetime"])
c.cls("FineStatus", 40, 380, "FineStatus", ["UNPAID", "PAID", "WAIVED"], stereo="«enumeration»")
c.cls("FineType", 220, 380, "FineType", ["OVERDUE", "DAMAGE", "LOST"], stereo="«enumeration»")
c.cls("LoanItem", 830, 60, "LoanItem", ["-id : bigint"], stereo="«circulation-service»", ghost=True)
c.cls("Reader", 830, 230, "Reader", ["-id : bigint"], stereo="«reader-service»", ghost=True)
c.rel("Fine", "Payment", "comp", "1", "0..*", sa=("r", 0.3), sb=("l", 0.3))
c.rel("Payment", "LoanItem", "dep", label="", sa=None, sb=None)
c.rels.pop()
c.rel("Fine", "LoanItem", "dep", label="loan_item_id 0..1", sa=("t", 0.5), sb=("t", 0.5))
c.rel("Fine", "Reader", "dep", label="reader_id", sa=("r", 0.75), sb=("l", 0.5))
D["cls_billing"] = c.render()

# --- Lop thiet ke (circulation) --------------------------------------------
c = ClassDiagram(1480, 800)
c.cls("LoanRouter", 40, 40, "LoansRouter", [], [
    "+borrow(body, user) : LoanOut", "+list_loans(user, ...) : Page", "+return_copy(body, user) : ReturnOut",
    "+renew(item_id, user) : RenewOut",
], stereo="«router»")
c.cls("LoanService", 430, 40, "LoanService", ["-db : SqlDb", "-up : Upstreams", "-bus : EventBus"], [
    "+borrow(actor, data) : LoanOut", "+return_copy(actor, data) : ReturnOut", "+renew(actor, item_id) : RenewOut",
    "+search(actor, ...) : Page", "-_write_loan(...) : int", "-_compensate(actor, copy_ids)",
], stereo="«service»")
c.cls("LoanRepository", 430, 420, "LoanRepository", ["-db : SqlDb"], [
    "+lock_reader(reader_id) : bool", "+count_open_items(reader_id) : int", "+insert_loan(...) : int",
    "+insert_item(...) : int", "+open_item_by_copy(copy_id) : Row", "+mark_returned(...)",
    "+refresh_loan_status(loan_id)",
], stereo="«repository»")
c.cls("ReservationRepository", 40, 420, "ReservationRepository", ["-db : SqlDb"], [
    "+ready_for(reader_id, copy_id) : Row", "+oldest_pending(book_id) : Row",
    "+set_ready(id, copy_id, expires_at)", "+transition(id, to, from)",
], stereo="«repository»")
c.cls("SqlDb", 470, 660, "SqlDb", [], ["+fetch_all/fetch_one(sql, params)", "+execute/insert(sql, params)", "+commit() / rollback()"], stereo="«common»")
c.cls("EventBus", 720, 320, "EventBus", [], ["+publish(type, payload)"], stereo="«interface»", width=170)
c.cls("Upstreams", 950, 40, "Upstreams", ["+catalog : CatalogClient", "+reader : ReaderClient", "+billing : BillingClient"], [], stereo="«client»")
c.cls("CatalogClient", 950, 260, "CatalogClient", [], ["+get_copy(user, id)", "+checkout(user, id, allow_reserved)", "+checkin(user, id, condition, hold)", "+release(user, id)"], stereo="«client»")
c.cls("ReaderClient", 1240, 260, "ReaderClient", [], ["+eligibility(user, reader_id)"], stereo="«client»")
c.cls("BillingClient", 1240, 420, "BillingClient", [], ["+outstanding(user, reader_id)"], stereo="«client»")
c.rel("LoanRouter", "LoanService", "dep", sa=("r", 0.4), sb=("l", 0.3))
c.rel("LoanService", "LoanRepository", "dep", sa=("b", 0.4), sb=("t", 0.5))
c.rel("LoanService", "ReservationRepository", "dep", sa=("b", 0.15), sb=("t", 0.6))
c.rel("LoanService", "EventBus", "dep", sa=("b", 0.9), sb=("t", 0.3))
c.rel("LoanService", "Upstreams", "dep", sa=("r", 0.3), sb=("l", 0.4))
c.rel("Upstreams", "CatalogClient", "comp", sa=("b", 0.4), sb=("t", 0.4))
c.rel("Upstreams", "ReaderClient", "comp", sa=("r", 0.4), sb=("t", 0.5))
c.rel("Upstreams", "BillingClient", "comp", sa=("r", 0.8), sb=("l", 0.5))
c.rel("LoanRepository", "SqlDb", "dep", sa=("b", 0.5), sb=("t", 0.5))
c.rel("ReservationRepository", "SqlDb", "dep", sa=("b", 0.5), sb=("l", 0.5))
D["cls_design_circulation"] = c.render()

# =========================================================================
# KIEN TRUC / TRIEN KHAI / TRANG THAI
# =========================================================================

f = FreeDiagram(1180, 600)
f.raw('')
f.items["client"] = ("comp", 15, 250, 150, 70, "Client\n(Postman / Web)", "«actor app»", "#FFFFFF")
f.comp("gw", 260, 250, 170, 70, "API Gateway\nNginx :8000")
svc = [("auth", "auth-service\n:8001  /api/auth"), ("catalog", "catalog-service\n:8002  /api/catalog"),
       ("reader", "reader-service\n:8003  /api/readers"), ("circ", "circulation-service\n:8004  /api/circulation"),
       ("billing", "billing-service\n:8005  /api/billing")]
for i, (k, t) in enumerate(svc):
    f.comp(k, 530, 30 + i * 110, 230, 70, t, "«microservice»")
f.comp("mq", 900, 360, 220, 70, "RabbitMQ\nexchange library.events", "«message broker»", "#FFF6DD")
f.comp("db", 900, 120, 220, 80, "MySQL 8 — library_db\n22 bảng, sở hữu theo service", "«database»", "#EAF4EA")
f.edge("client", "gw", "REST\n+ JWT", lpos=0.5, loff=(0, -22))
for k, _ in svc:
    f.edge("gw", k, "", sa="r", sb="l")
f.edge("circ", "reader", "HTTP\n/eligibility", dashed=True, sa=("t", 0.25), sb=("b", 0.25), lpos=0.5, loff=(-8, 0), anchor="end")
f.edge("circ", "catalog", "HTTP\n/copies/*", dashed=True, sa=("r", 0.2), sb=("r", 0.8), via=[(800, 344), (800, 196)], lpos=0.5, loff=(6, 0), anchor="start")
f.edge("circ", "billing", "HTTP\n/outstanding", dashed=True, sa=("b", 0.75), sb=("t", 0.75), lpos=0.5, loff=(8, 0), anchor="start")
f.edge("circ", "mq", "publish loan.*", sa=("r", 0.5), sb=("l", 0.3), lpos=0.5)
f.edge("mq", "billing", "consume", sa=("b", 0.5), sb=("r", 0.5), via=[(1010, 505)], lpos=0.5, loff=(0, -6))
for k, _ in svc:
    pass
f.edge("auth", "db", "", dashed=True, sa="r", sb=("l", 0.2))
f.edge("catalog", "db", "", dashed=True, sa="r", sb=("l", 0.5))
f.edge("reader", "db", "SQL thuần (aiomysql)", dashed=True, sa="r", sb=("l", 0.8), lpos=0.55, loff=(0, -8))
D["kien_truc"] = f.render()

f = FreeDiagram(1140, 520)
f.node("host", 20, 20, 1100, 480, "«device» Máy chủ Docker / máy phát triển")
f.comp("gw", 60, 90, 200, 70, "gateway\nnginx:1.27-alpine", "«container»")
f.comp("auth", 340, 70, 200, 60, "auth-service", "«container»")
f.comp("catalog", 340, 150, 200, 60, "catalog-service", "«container»")
f.comp("reader", 340, 230, 200, 60, "reader-service", "«container»")
f.comp("circ", 340, 310, 200, 60, "circulation-service", "«container»")
f.comp("billing", 340, 390, 200, 60, "billing-service", "«container»")
f.comp("mq", 640, 330, 220, 70, "rabbitmq\n4-management-alpine", "«container»", "#FFF6DD")
f.comp("db", 640, 120, 220, 80, "MySQL 8 (máy host)\nlibrary_db", "«execution env»", "#EAF4EA")
f.comp("keys", 900, 120, 190, 80, "keys/\njwt_private.pem\njwt_public.pem", "«artifact»", "#FFFFFF")
f.edge("gw", "auth", ":8001", sa="r", sb="l")
f.edge("gw", "catalog", ":8002", sa="r", sb="l")
f.edge("gw", "reader", ":8003", sa="r", sb="l")
f.edge("gw", "circ", ":8004", sa="r", sb="l")
f.edge("gw", "billing", ":8005", sa="r", sb="l")
f.edge("circ", "mq", "AMQP :5672", sa="r", sb=("l", 0.3))
f.edge("billing", "mq", "", sa="r", sb=("l", 0.8))
f.edge("auth", "db", "TCP :3306", dashed=True, sa="r", sb=("l", 0.3), lpos=0.5)
f.edge("keys", "db", "", dashed=True, sa="l", sb="r")
f.items.pop("keys")
f.edges.pop()
f.comp("keys", 900, 120, 190, 80, "keys/\njwt_*.pem", "«artifact»", "#FFFFFF")
D["trien_khai"] = f.render()

# Trang thai ban sao
f = FreeDiagram(1080, 470)
f.initial("i", 30, 211)
f.state("AV", 100, 200, "AVAILABLE", w=130)
f.state("ON", 450, 60, "ON_LOAN", w=130)
f.state("RS", 450, 340, "RESERVED", w=130)
f.state("DM", 800, 60, "DAMAGED", w=130)
f.state("LO", 800, 200, "LOST", w=130)
f.state("WD", 800, 340, "WITHDRAWN", w=130)
f.final("f", 1010, 349)
f.edge("i", "AV", "nhập kho", sa="r", sb="l", loff=(0, -8))
f.edge("AV", "ON", "checkout", sa=("t", 0.3), sb=("l", 0.25), via=[(139, 70)], loff=(0, -6))
f.edge("ON", "AV", "checkin GOOD", sa=("l", 0.75), sb=("t", 0.7), via=[(191, 90)], loff=(0, 16))
f.edge("ON", "RS", "checkin + hold\n(có người chờ)", sa=("b", 0.35), sb=("t", 0.35), loff=(-8, 0), anchor="end")
f.edge("RS", "ON", "checkout\n(người đặt)", sa=("t", 0.65), sb=("b", 0.65), loff=(8, 0), anchor="start")
f.edge("RS", "AV", "release (hủy / hết hạn giữ)", sa=("l", 0.5), sb=("b", 0.5), via=[(165, 360)], loff=(20, -6))
f.edge("ON", "DM", "checkin DAMAGED", sa=("r", 0.5), sb=("l", 0.5), loff=(0, -6))
f.edge("ON", "LO", "checkin LOST", sa=("r", 0.8), sb=("l", 0.5), via=[(690, 92), (690, 220)], loff=(6, 0), anchor="start")
f.edge("DM", "AV", "sửa xong", sa=("t", 0.5), sb=("t", 0.1), via=[(865, 25), (113, 25)], loff=(0, -6))
f.edge("DM", "LO", "báo mất", sa=("b", 0.5), sb=("t", 0.5), loff=(6, 0), anchor="start")
f.edge("LO", "WD", "thanh lý", sa=("b", 0.5), sb=("t", 0.5), loff=(6, 0), anchor="start")
f.edge("AV", "WD", "thanh lý", sa=("b", 0.2), sb=("b", 0.5), via=[(126, 440), (865, 440)], loff=(0, -6))
f.edge("WD", "f", "", sa="r", sb="l")
D["st_ban_sao"] = f.render()

# Trang thai dat cho
f = FreeDiagram(1000, 340)
f.initial("i", 30, 166)
f.state("PE", 110, 155, "PENDING", w=120)
f.state("RD", 440, 155, "READY", w=120)
f.state("CA", 760, 155, "CANCELLED", w=130)
f.state("FU", 440, 40, "FULFILLED", w=120)
f.state("EX", 440, 275, "EXPIRED", w=120)
f.final("f1", 610, 49)
f.final("f2", 610, 284)
f.final("f3", 950, 164)
f.edge("i", "PE", "đặt chỗ", sa="r", sb="l", loff=(0, -8))
f.edge("PE", "RD", "có bản trả về\n(giữ 3 ngày)", sa="r", sb="l", loff=(0, -22))
f.edge("RD", "FU", "người đặt đến mượn", sa="t", sb="b", loff=(8, 4), anchor="start")
f.edge("RD", "EX", "quá expires_at", sa="b", sb="t", loff=(8, 4), anchor="start")
f.edge("RD", "CA", "thủ thư hủy", sa="r", sb="l", loff=(0, -8))
f.edge("PE", "CA", "người đọc / thủ thư hủy", sa=("t", 0.5), sb=("t", 0.5), via=[(170, 12), (825, 12)], loff=(0, 18))
f.edge("FU", "f1", "", sa="r", sb="l")
f.edge("EX", "f2", "", sa="r", sb="l")
f.edge("CA", "f3", "", sa="r", sb="l")
D["st_dat_cho"] = f.render()

# =========================================================================
# SEQUENCE
# =========================================================================
GW = ("gw", "«nginx»\n:API Gateway", "life")


SD_TITLES = {
    "sq_dang_nhap": "Đăng nhập", "sq_refresh": "Làm mới token", "sq_tra_cuu": "Tra cứu sách",
    "sq_dat_cho": "Đặt chỗ đầu sách", "sq_huy_dat_cho": "Hủy đặt chỗ", "sq_xem_phat": "Xem khoản phạt, công nợ",
    "sq_muon_sach": "Cho mượn sách", "sq_tra_sach": "Nhận trả sách và lập phạt", "sq_gia_han": "Gia hạn sách",
    "sq_cap_the": "Cấp thẻ thư viện", "sq_nop_phat": "Thu tiền phạt", "sq_quan_tri_tk": "Quản trị tài khoản",
    "sq_mien_phat": "Miễn phạt", "sq_chinh_sach": "Sửa chính sách mượn",
}


def seq(name, parts, events, gap=None):
    D[name] = SequenceDiagram(parts, events, gap, SD_TITLES.get(name)).render()


# 1. Dang nhap + lam moi token
seq("sq_dang_nhap", [
    ("u", "Người dùng", "actor"), GW,
    ("r", "«auth-service»\n:AuthRouter", "life"),
    ("s", "«auth-service»\n:AuthService", "life"),
    ("repo", ":UserRepository", "life"),
    ("tk", ":TokenRepository", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "gw", "POST /api/auth/login\n{username, password}"),
    ("call", "gw", "r", "forward"),
    ("call", "r", "s", "login(username, password)"),
    ("call", "s", "repo", "get_by_username(username)"),
    ("call", "repo", "db", "SELECT users + roles"),
    ("ret", "db", "repo", "row"),
    ("ret", "repo", "s", "user"),
    ("frag", "alt", [
        ("[không có user / sai mật khẩu]", [("ret", "s", "u", "401 invalid_credentials")]),
        ("[is_active = FALSE]", [("ret", "s", "u", "403 account_locked")]),
        ("[hợp lệ]", [
            ("call", "s", "repo", "set_last_login(id, now)"),
            ("call", "repo", "db", "UPDATE users SET last_login_at"),
            ("call", "s", "repo", "get_reader_id(user_id)"),
            ("self", "s", "ký access token RS256\n(sub, roles, reader_id)"),
            ("call", "s", "tk", "insert(jti, sha256(token), expires_at)"),
            ("call", "tk", "db", "INSERT refresh_tokens; COMMIT"),
            ("ret", "s", "r", "TokenPair"),
            ("ret", "r", "u", "200 {access_token, refresh_token}"),
        ]),
    ]),
])

seq("sq_refresh", [
    ("u", "Người dùng", "actor"),
    ("r", "«auth-service»\n:AuthRouter", "life"),
    ("s", "«auth-service»\n:AuthService", "life"),
    ("tk", ":TokenRepository", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "r", "POST /api/auth/refresh {refresh_token}"),
    ("call", "r", "s", "refresh(token)"),
    ("call", "s", "tk", "revoke_if_active(jti, hash, now)"),
    ("call", "tk", "db", "UPDATE refresh_tokens SET revoked_at\nWHERE jti AND revoked_at IS NULL"),
    ("ret", "db", "tk", "rowcount"),
    ("frag", "alt", [
        ("[rowcount = 1]", [
            ("self", "s", "đọc lại user, roles, reader_id\nký cặp token mới"),
            ("call", "s", "tk", "insert(new); set_replaced_by(old, new)"),
            ("ret", "s", "u", "200 cặp token mới"),
        ]),
        ("[token đã thu hồi mà bị dùng lại]", [
            ("call", "s", "tk", "revoke_all_for_user(user_id)"),
            ("call", "tk", "db", "UPDATE ... WHERE user_id; COMMIT"),
            ("ret", "s", "u", "401 token_reused"),
        ]),
        ("[hết hạn / sai]", [("ret", "s", "u", "401 token_expired / invalid_token")]),
    ]),
])

# 2. Tra cuu sach
seq("sq_tra_cuu", [
    ("u", "Người đọc", "actor"), GW,
    ("r", "«catalog-service»\n:BooksRouter", "life"),
    ("s", "«catalog-service»\n:BookService", "life"),
    ("repo", ":BookRepository", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "gw", "GET /api/catalog/books?q&category_id&page"),
    ("call", "gw", "r", "forward (Bearer JWT)"),
    ("self", "r", "get_current_user: kiểm chữ ký\nbằng public key (AnyUser)"),
    ("call", "r", "s", "search(q, filters, page)"),
    ("call", "s", "repo", "count(filters)"),
    ("call", "repo", "db", "SELECT COUNT(*) FROM books WHERE ..."),
    ("call", "s", "repo", "search(filters, offset, limit)"),
    ("call", "repo", "db", "SELECT b.*, total_copies, available_copies\n... LIMIT :limit OFFSET :offset"),
    ("ret", "db", "repo", "rows"),
    ("call", "s", "repo", "authors_of(book_ids)"),
    ("call", "repo", "db", "SELECT ... FROM book_authors JOIN authors\nWHERE book_id IN (...)"),
    ("ret", "s", "r", "Page[BookOut]"),
    ("ret", "r", "u", "200 {items, total, page, size}"),
    ("frag", "opt", [("[xem chi tiết]", [
        ("call", "u", "r", "GET /api/catalog/books/{id}"),
        ("call", "r", "s", "get(id)"),
        ("call", "s", "repo", "get(id); copies_by_status(id)"),
        ("ret", "r", "u", "200 BookDetailOut"),
    ])]),
])

# 3. Dat cho
seq("sq_dat_cho", [
    ("u", "Người đọc", "actor"),
    ("r", "«circulation»\n:ReservationsRouter", "life"),
    ("s", "«circulation»\n:ReservationService", "life"),
    ("rd", "«reader-service»\n:ReaderAPI", "life"),
    ("ct", "«catalog-service»\n:CatalogAPI", "life"),
    ("repo", ":ReservationRepository", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "r", "POST /api/circulation/reservations\n{book_id}"),
    ("call", "r", "s", "create(actor, data)"),
    ("self", "s", "reader_id = JWT.reader_id"),
    ("call", "s", "rd", "GET /readers/{id}/eligibility"),
    ("ret", "rd", "s", "{eligible, reader_type}"),
    ("call", "s", "ct", "GET /catalog/books/{book_id}"),
    ("ret", "ct", "s", "{available_copies}"),
    ("call", "s", "repo", "policy; count_active_of_reader(id)"),
    ("call", "repo", "db", "SELECT loan_policies; SELECT COUNT(*)\nFROM reservations WHERE status IN (...)"),
    ("frag", "alt", [
        ("[thẻ không hiệu lực]", [("ret", "s", "u", "409 card_invalid")]),
        ("[available_copies > 0]", [("ret", "s", "u", "409 book_available")]),
        ("[vượt max_reservations]", [("ret", "s", "u", "409 reservation_limit_reached")]),
        ("[hợp lệ]", [
            ("call", "s", "repo", "insert(reader_id, book_id)"),
            ("call", "repo", "db", "INSERT reservations (PENDING); COMMIT"),
            ("ret", "s", "u", "201 {status: PENDING, queue_position}"),
        ]),
    ]),
])

# 4. Huy dat cho
seq("sq_huy_dat_cho", [
    ("u", "Người đọc", "actor"),
    ("r", "«circulation»\n:ReservationsRouter", "life"),
    ("s", "«circulation»\n:ReservationService", "life"),
    ("repo", ":ReservationRepository", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "r", "POST /reservations/{id}/cancel"),
    ("call", "r", "s", "cancel(actor, id)"),
    ("call", "s", "repo", "get_for_update(id)"),
    ("call", "repo", "db", "SELECT ... FOR UPDATE"),
    ("ret", "repo", "s", "row"),
    ("frag", "alt", [
        ("[không phải của mình]", [("ret", "s", "u", "404 not_found")]),
        ("[status = READY]", [("ret", "s", "u", "403 liên hệ thủ thư")]),
        ("[status = PENDING]", [
            ("call", "s", "repo", "transition(id, CANCELLED, from=PENDING)"),
            ("call", "repo", "db", "UPDATE reservations SET status='CANCELLED'\nWHERE id AND status='PENDING'; COMMIT"),
            ("ret", "s", "u", "200 {status: CANCELLED}"),
        ]),
    ]),
])

# 5. Xem phat
seq("sq_xem_phat", [
    ("u", "Người đọc", "actor"), GW,
    ("r", "«billing-service»\n:FinesRouter", "life"),
    ("s", "«billing-service»\n:FineService", "life"),
    ("repo", ":FineRepository", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "gw", "GET /api/billing/fines?status=UNPAID"),
    ("call", "gw", "r", "forward"),
    ("call", "r", "s", "search(user, filters)"),
    ("self", "s", "READER → ép reader_id = JWT.reader_id"),
    ("call", "s", "repo", "search(reader_id, status)"),
    ("call", "repo", "db", "SELECT f.*, amount - SUM(payments) AS remaining"),
    ("ret", "s", "u", "200 Page[FineOut]"),
    ("call", "u", "r", "GET /api/billing/readers/{id}/outstanding"),
    ("call", "r", "s", "outstanding(user, reader_id)"),
    ("frag", "alt", [
        ("[reader_id ≠ JWT.reader_id]", [("ret", "s", "u", "403 forbidden")]),
        ("[của mình]", [
            ("call", "s", "repo", "outstanding(reader_id)"),
            ("call", "repo", "db", "SELECT COUNT(*), SUM(amount − paid)\nWHERE status='UNPAID'"),
            ("ret", "s", "u", "200 {unpaid_count, outstanding_amount}"),
        ]),
    ]),
])

# 6. Muon sach
seq("sq_muon_sach", [
    ("u", "Thủ thư", "actor"),
    ("s", "«circulation»\n:LoanService", "life"),
    ("rd", "«reader-service»\n:ReaderAPI", "life"),
    ("bl", "«billing-service»\n:BillingAPI", "life"),
    ("ct", "«catalog-service»\n:CatalogAPI", "life"),
    ("db", "«MySQL»\n:circulation tables", "db"),
    ("mq", "«RabbitMQ»\n:library.events", "queue"),
], [
    ("call", "u", "s", "POST /api/circulation/loans\n{reader_id, copy_ids[]}"),
    ("call", "s", "rd", "GET /readers/{id}/eligibility"),
    ("ret", "rd", "s", "{eligible, reader_type, card_id}"),
    ("call", "s", "bl", "GET /billing/readers/{id}/outstanding"),
    ("ret", "bl", "s", "{has_outstanding}"),
    ("frag", "alt", [
        ("[thẻ không hợp lệ / còn nợ phạt]", [("ret", "s", "u", "409 card_invalid / outstanding_fines")]),
    ]),
    ("call", "s", "db", "SELECT loan_policies; SELECT GET_LOCK(reader)"),
    ("call", "s", "db", "COUNT loan_items chưa trả"),
    ("frag", "loop", [("[mỗi copy_id]", [
        ("call", "s", "db", "ready_for(reader, copy) FOR UPDATE"),
        ("call", "s", "ct", "POST /copies/{id}/checkout {allow_reserved}"),
        ("ret", "ct", "s", "ON_LOAN"),
    ])]),
    ("frag", "alt", [
        ("[ghi phiếu thành công]", [
            ("call", "s", "db", "INSERT loans, loan_items;\nreservation → FULFILLED; COMMIT"),
            ("async", "s", "mq", "publish loan.created"),
            ("ret", "s", "u", "201 LoanOut"),
        ]),
        ("[lỗi: copy_not_available / loan_limit_reached]", [
            ("call", "s", "db", "ROLLBACK"),
            ("call", "s", "ct", "POST /copies/{id}/release (bước bù)"),
            ("ret", "s", "u", "409"),
        ]),
    ]),
    ("call", "s", "db", "RELEASE_LOCK(reader)"),
])

# 7. Tra sach + lap phat
seq("sq_tra_sach", [
    ("u", "Thủ thư", "actor"),
    ("s", "«circulation»\n:LoanService", "life"),
    ("db", "«MySQL»\n:circulation tables", "db"),
    ("ct", "«catalog-service»\n:CatalogAPI", "life"),
    ("mq", "«RabbitMQ»\n:library.events", "queue"),
    ("bh", "«billing-service»\n:FineEventHandler", "life"),
    ("bdb", "«MySQL»\n:billing tables", "db"),
], [
    ("call", "u", "s", "POST /api/circulation/returns\n{copy_id, condition}"),
    ("call", "s", "db", "open_item_by_copy(copy_id)\nSELECT ... FOR UPDATE OF li"),
    ("ret", "db", "s", "item (due_date, fine_per_day)"),
    ("call", "s", "ct", "GET /copies/{id}"),
    ("ret", "ct", "s", "{book_id, price}"),
    ("frag", "opt", [("[condition = GOOD]", [
        ("call", "s", "db", "oldest_pending(book_id) FOR UPDATE"),
    ])]),
    ("call", "s", "ct", "POST /copies/{id}/checkin {condition, hold}"),
    ("ret", "ct", "s", "AVAILABLE | RESERVED | DAMAGED | LOST"),
    ("call", "s", "db", "UPDATE loan_items SET returned_at;\nloans.status = CLOSED|PARTIAL;\nreservation → READY; COMMIT"),
    ("self", "s", "days_late × fine_per_day"),
    ("frag", "opt", [("[trễ hạn hoặc LOST]", [
        ("async", "s", "mq", "loan.returned_late / loan.item_lost"),
        ("async", "mq", "bh", "deliver"),
        ("call", "bh", "bdb", "INSERT processed_events\n(consumer, event_id)"),
        ("call", "bh", "bdb", "INSERT fines (UNPAID); COMMIT"),
    ])]),
    ("ret", "s", "u", "200 {days_late, overdue_fine, lost_fine,\nheld_for_reservation_id}"),
])

# 8. Gia han
seq("sq_gia_han", [
    ("u", "Thủ thư", "actor"),
    ("s", "«circulation»\n:LoanService", "life"),
    ("db", "«MySQL»\n:circulation tables", "db"),
    ("ct", "«catalog-service»\n:CatalogAPI", "life"),
], [
    ("call", "u", "s", "POST /loan-items/{id}/renew"),
    ("call", "s", "db", "SELECT li.*, max_renewals, renewal_count\nFOR UPDATE OF li"),
    ("ret", "db", "s", "item"),
    ("call", "s", "ct", "GET /copies/{copy_id}"),
    ("ret", "ct", "s", "{book_id}"),
    ("call", "s", "db", "COUNT reservations PENDING của book_id"),
    ("frag", "alt", [
        ("[đã trả / quá hạn / hết lượt / có người chờ]", [("ret", "s", "u", "409 renew_not_allowed")]),
        ("[hợp lệ]", [
            ("call", "s", "db", "UPDATE loan_items SET due_date = :new\nWHERE due_date = :old AND returned_at IS NULL"),
            ("call", "s", "db", "INSERT loan_renewals; COMMIT"),
            ("ret", "s", "u", "200 {new_due_date, renewals_left}"),
        ]),
    ]),
])

# 9. Cap the
seq("sq_cap_the", [
    ("u", "Thủ thư", "actor"),
    ("r", "«reader-service»\n:ReadersRouter", "life"),
    ("s", "«reader-service»\n:CardService", "life"),
    ("repo", ":CardRepository", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "r", "POST /api/readers/{id}/cards {expiry_date?}"),
    ("call", "r", "s", "issue(reader_id, data)"),
    ("call", "s", "repo", "lock_reader(reader_id)"),
    ("call", "repo", "db", "SELECT id FROM readers WHERE id FOR UPDATE"),
    ("call", "s", "repo", "expire_overdue(reader_id)"),
    ("call", "repo", "db", "UPDATE library_cards SET status='EXPIRED'\nWHERE ACTIVE AND expiry_date < today"),
    ("call", "s", "repo", "insert(reader_id, 'TMP-…', expiry)"),
    ("call", "repo", "db", "INSERT library_cards (ACTIVE)"),
    ("frag", "alt", [
        ("[trùng ux reader_id_if_active]", [("ret", "s", "u", "409 active_card_exists")]),
        ("[thành công]", [
            ("call", "repo", "db", "UPDATE card_number = CONCAT('TC-', LPAD(id,4,'0'));\nCOMMIT"),
            ("ret", "s", "u", "201 CardOut {card_number: TC-0011}"),
        ]),
    ]),
])

# 10. Thu tien phat
seq("sq_nop_phat", [
    ("u", "Thủ thư", "actor"),
    ("r", "«billing-service»\n:FinesRouter", "life"),
    ("s", "«billing-service»\n:FineService", "life"),
    ("repo", ":FineRepository", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "r", "POST /api/billing/fines/{id}/payments\n{amount, method}"),
    ("call", "r", "s", "pay(user, fine_id, data)"),
    ("call", "s", "repo", "lock_unpaid(fine_id)"),
    ("call", "repo", "db", "SELECT ... FROM fines WHERE id FOR UPDATE"),
    ("call", "s", "repo", "paid_total(fine_id)"),
    ("call", "repo", "db", "SELECT COALESCE(SUM(amount),0) FROM payments"),
    ("frag", "alt", [
        ("[status ≠ UNPAID]", [("ret", "s", "u", "409 fine_closed")]),
        ("[amount > còn nợ]", [("ret", "s", "u", "409 payment_exceeds_remaining")]),
        ("[hợp lệ]", [
            ("call", "s", "repo", "insert payment"),
            ("call", "repo", "db", "INSERT payments"),
            ("frag", "opt", [("[đã nộp đủ]", [("call", "s", "repo", "UPDATE fines SET status='PAID'")])]),
            ("call", "s", "db", "COMMIT"),
            ("ret", "s", "u", "200 FineDetailOut"),
        ]),
    ]),
])

# 11. Quan tri tai khoan
seq("sq_quan_tri_tk", [
    ("u", "Admin", "actor"),
    ("r", "«auth-service»\n:UsersRouter", "life"),
    ("s", "«auth-service»\n:UserAdminService", "life"),
    ("repo", ":UserRepository", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "r", "PATCH /api/auth/users/{id}\n{roles?, is_active?, ...}"),
    ("call", "r", "s", "update(actor, id, data)"),
    ("call", "s", "repo", "get(actor.id)"),
    ("ret", "repo", "s", "admin còn hiệu lực?"),
    ("frag", "alt", [
        ("[actor bị khóa / mất quyền ADMIN]", [("ret", "s", "u", "403 forbidden")]),
        ("[tự khóa / tự bỏ ADMIN]", [("ret", "s", "u", "409 cannot_modify_self")]),
        ("[hợp lệ]", [
            ("call", "s", "repo", "update cột thay đổi; đổi user_roles"),
            ("call", "repo", "db", "UPDATE users; DELETE/INSERT user_roles"),
            ("frag", "opt", [("[is_active = FALSE]", [
                ("call", "repo", "db", "UPDATE refresh_tokens SET revoked_at\nWHERE user_id AND revoked_at IS NULL"),
            ])]),
            ("call", "repo", "db", "INSERT audit_logs(old_data, new_data); COMMIT"),
            ("ret", "s", "u", "200 UserOut"),
        ]),
    ]),
])

# 12. Mien phat
seq("sq_mien_phat", [
    ("u", "Admin", "actor"),
    ("r", "«billing-service»\n:FinesRouter", "life"),
    ("s", "«billing-service»\n:FineService", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "r", "POST /api/billing/fines/{id}/waive {reason}"),
    ("self", "r", "require_roles(ADMIN)"),
    ("call", "r", "s", "waive(admin, fine_id, data)"),
    ("call", "s", "db", "SELECT ... FROM fines WHERE id FOR UPDATE"),
    ("frag", "alt", [
        ("[status ≠ UNPAID]", [("ret", "s", "u", "409 fine_closed")]),
        ("[UNPAID]", [
            ("call", "s", "db", "UPDATE fines SET status='WAIVED',\nnotes = notes + lý do + admin id; COMMIT"),
            ("ret", "s", "u", "200 FineDetailOut {status: WAIVED}"),
        ]),
    ]),
])

# 13. Sua chinh sach
seq("sq_chinh_sach", [
    ("u", "Admin", "actor"),
    ("r", "«circulation»\n:PoliciesRouter", "life"),
    ("s", "«circulation»\n:PolicyService", "life"),
    ("db", "«MySQL»\n:library_db", "db"),
], [
    ("call", "u", "r", "PATCH /api/circulation/policies/{id}\n{fine_per_day, loan_period_days, ...}"),
    ("self", "r", "require_roles(ADMIN); validate"),
    ("call", "r", "s", "update(policy_id, data)"),
    ("call", "s", "db", "UPDATE loan_policies SET <cột gửi lên>\nWHERE id = :id"),
    ("frag", "alt", [
        ("[0 dòng]", [("ret", "s", "u", "404 not_found")]),
        ("[thành công]", [
            ("call", "s", "db", "COMMIT"),
            ("ret", "s", "u", "200 PolicyOut"),
        ]),
    ]),
    ("note", "s", "Phiếu cũ giữ policy_id đã chốt,\nchỉ phiếu mượn mới áp dụng giá trị mới"),
])


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    for name, svg in D.items():
        (out / f"{name}.svg").write_text(svg, encoding="utf-8")
    print(len(D), "diagrams")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
