# Medaka: the screens, the API for n8n, and LibreOffice to convert slides. AI keys are not in this image; compose passes them in at run time.
FROM python:3.12-slim-trixie

# LibreOffice and the fonts are downloaded separately: if the connection drops, only the unfinished part is downloaded again.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libreoffice-impress libreoffice-writer libreoffice-calc \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 1000 medaka \
 && install -d -o medaka -g medaka /du-lieu /khoa

# Fonts that stand in for the Office fonts. Without Chinese characters or symbols, slide images lose that part completely.
# Caladea, the usual stand-in for Cambria, is not installed because it has no Vietnamese letters; Cambria maps to Noto Serif.
RUN apt-get update \
 && apt-get install -y --no-install-recommends fonts-liberation fonts-crosextra-carlito fonts-noto-core fonts-noto-cjk fonts-symbola \
 && rm -rf /var/lib/apt/lists/* \
 && printf '%s' '<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><alias binding="same"><family>Cambria</family><prefer><family>Noto Serif</family></prefer></alias></fontconfig>' > /etc/fonts/local.conf

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY . .
# The code reads its settings from .env. In this image that file only points to environment variables, with names taken from .env.example, so it holds no keys.
RUN sed -nE 's/^([A-Z_]+)=.*/\1=${\1}/p' .env.example > .env

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 MEDAKA_DU_LIEU=/du-lieu MEDAKA_NGHE=0.0.0.0
USER medaka
VOLUME ["/du-lieu", "/khoa"]
CMD ["python", "-W", "ignore", "server/app.py"]
