
# StegoWeb

A minimal prototype web application to embed encrypted secrets into images and short videos using LSB steganography.

Warning & security notes
- The secret payload is encrypted (AES-GCM) with a password-derived key (PBKDF2) before embedding. This project is a prototype and not production-ready.
- Do not deploy this service to production without hardening: use HTTPS, rate limiting, sandboxed file handling, stronger KDF (Argon2), authentication, and careful file validation.

Features
- Embed encrypted text into images (PNG) using LSB on RGB channels.
- Extract and decrypt embedded secrets from images using the correct password.
- Basic video support: embed/extract across frames (fragile to recompression).

Quickstart (local)

Requirements:
- Python 3.10+
- ffmpeg (for video processing)

Install & run:

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
export FLASK_APP=app.py
flask run --host=0.0.0.0 --port=5000
# then open http://127.0.0.1:5000