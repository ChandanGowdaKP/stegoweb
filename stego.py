from PIL import Image
import io, struct
import numpy as np
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import os
import cv2

# --- Encryption helpers ---
def derive_key(password: bytes, salt: bytes, iterations: int = 200_000) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations)
    return kdf.derive(password)

def encrypt_payload(plaintext: bytes, password: bytes) -> bytes:
    salt = os.urandom(16)
    key = derive_key(password, salt)
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ct = aesgcm.encrypt(nonce, plaintext, None)
    out = salt + nonce + struct.pack('>I', len(ct)) + ct
    return out

def decrypt_payload(blob: bytes, password: bytes) -> bytes:
    if len(blob) < 16+12+4:
        raise ValueError('blob too small')
    salt = blob[:16]
    nonce = blob[16:28]
    l = struct.unpack('>I', blob[28:32])[0]
    ct = blob[32:32+l]
    key = derive_key(password, salt)
    aesgcm = AESGCM(key)
    pt = aesgcm.decrypt(nonce, ct, None)
    return pt

# --- Image LSB helpers ---
def _bytes_to_bits(b: bytes):
    for byte in b:
        for i in range(7, -1, -1):
            yield (byte >> i) & 1

def _bits_to_bytes(bits):
    out = bytearray()
    b = 0
    count = 0
    for bit in bits:
        b = (b << 1) | bit
        count += 1
        if count == 8:
            out.append(b)
            b = 0
            count = 0
    return bytes(out)

def embed_bytes_in_image(image_bytes: bytes, payload: bytes) -> bytes:
    img = Image.open(io.BytesIO(image_bytes)).convert('RGBA')
    arr = np.array(img)
    h, w, _ = arr.shape
    capacity = h * w * 3
    total_bits = (len(payload) * 8) + 32
    if total_bits > capacity:
        raise ValueError(f'Payload too large: capacity {capacity//8} bytes, need {len(payload)} bytes')
    payload_len_prefix = struct.pack('>I', len(payload))
    data = payload_len_prefix + payload
    bits = _bytes_to_bits(data)
    flat = arr.reshape(-1, 4)
    for i in range(flat.shape[0]):
        for ch in range(3):
            try:
                bit = next(bits)
            except StopIteration:
                out_img = Image.fromarray(arr, 'RGBA')
                buf = io.BytesIO()
                out_img.save(buf, format='PNG')
                return buf.getvalue()
            flat[i][ch] = (flat[i][ch] & ~1) | bit
    out_img = Image.fromarray(arr, 'RGBA')
    buf = io.BytesIO()
    out_img.save(buf, format='PNG')
    return buf.getvalue()

def extract_bytes_from_image(image_bytes: bytes) -> bytes:
    img = Image.open(io.BytesIO(image_bytes)).convert('RGBA')
    arr = np.array(img)
    flat = arr.reshape(-1, 4)
    bits = []
    for i in range(flat.shape[0]):
        for ch in range(3):
            bits.append(flat[i][ch] & 1)
    length_bits = bits[:32]
    length_bytes = _bits_to_bytes(length_bits)
    payload_len = struct.unpack('>I', length_bytes)[0]
    needed_bits = payload_len * 8
    payload_bits = bits[32:32+needed_bits]
    if len(payload_bits) < needed_bits:
        raise ValueError('not enough data in image')
    payload = _bits_to_bytes(payload_bits)
    return payload

# --- Video helpers (basic frame LSB approach) ---
def embed_bytes_in_video(in_path: str, out_path: str, payload: bytes):
    cap = cv2.VideoCapture(in_path)
    if not cap.isOpened():
        raise ValueError('cannot open video')
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    capacity = frames * w * h * 3
    data = struct.pack('>I', len(payload)) + payload
    total_bits = len(data) * 8
    if total_bits > capacity:
        cap.release(); out.release()
        raise ValueError(f'Payload too large for video: capacity {capacity//8} bytes, need {len(payload)} bytes')
    bits = _bytes_to_bits(data)
    finished = False
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        flat = frame.reshape(-1, 3)
        for i in range(flat.shape[0]):
            for ch in range(3):
                if finished:
                    break
                try:
                    bit = next(bits)
                except StopIteration:
                    finished = True
                    break
                flat[i][ch] = (int(flat[i][ch]) & ~1) | bit
            if finished:
                break
        frame = flat.reshape(frame.shape)
        out.write(frame.astype('uint8'))
    cap.release()
    out.release()

def extract_bytes_from_video(in_path: str) -> bytes:
    cap = cv2.VideoCapture(in_path)
    if not cap.isOpened():
        raise ValueError('cannot open video')
    bits = []
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        flat = frame.reshape(-1, 3)
        for i in range(flat.shape[0]):
            for ch in range(3):
                bits.append(int(flat[i][ch]) & 1)
    length_bits = bits[:32]
    length_bytes = _bits_to_bytes(length_bits)
    payload_len = struct.unpack('>I', length_bytes)[0]
    needed_bits = payload_len * 8
    payload_bits = bits[32:32+needed_bits]
    if len(payload_bits) < needed_bits:
        raise ValueError('not enough data in video')
    payload = _bits_to_bytes(payload_bits)
    cap.release()
    return payload
