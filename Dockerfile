# Medaka: màn hình, API cho n8n, LibreOffice để đổi slide. Khóa AI không nằm trong ảnh này, compose truyền vào lúc chạy.
FROM python:3.12-slim-trixie

# LibreOffice và phông tải riêng: mạng đứt giữa chừng thì lần sau chỉ tải lại phần dở.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libreoffice-impress libreoffice-writer libreoffice-calc \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1000 medaka \
 && install -d -o medaka -g medaka /du-lieu /khoa

# Phông thay cho phông của Office. Thiếu chữ Hán hay ký hiệu thì ảnh slide mất hẳn chỗ đó.
# Không cài Caladea (bản thay Cambria hay dùng) vì nó không có chữ tiếng Việt; Cambria chuyển sang Noto Serif.
RUN apt-get update \
 && apt-get install -y --no-install-recommends fonts-liberation fonts-crosextra-carlito fonts-noto-core fonts-noto-cjk fonts-symbola \
 && rm -rf /var/lib/apt/lists/* \
 && printf '%s' '<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><alias binding="same"><family>Cambria</family><prefer><family>Noto Serif</family></prefer></alias></fontconfig>' > /etc/fonts/local.conf

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY . .
# Mã đọc cấu hình từ .env. Trong ảnh, tệp này chỉ trỏ sang biến môi trường, tên lấy từ .env.example nên không có khóa nào ở đây.
RUN sed -nE 's/^([A-Z_]+)=.*/\1=${\1}/p' .env.example > .env

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 MEDAKA_DU_LIEU=/du-lieu MEDAKA_NGHE=0.0.0.0
USER medaka
VOLUME ["/du-lieu", "/khoa"]
CMD ["python", "-W", "ignore", "may-chu/may_chu.py"]
