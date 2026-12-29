"""Khóa chung cho mọi nơi dùng pdfium.

pdfium không chạy được nhiều luồng cùng lúc: vừa vẽ trang cho người xem vừa đọc một PDF mới tới thì có thể làm tắt cả chương trình, không bắt lỗi được.
Nơi nào mở, đọc, vẽ hay đóng PDF bằng pypdfium2 đều phải làm trong `with khoa_pdf.KHOA:`. pdfplumber không dùng pdfium nên không cần.
"""
import threading

KHOA = threading.RLock()
