from flask import Flask, request, send_file, render_template, jsonify
import io, os, tempfile
from stego import encrypt_payload, decrypt_payload, embed_bytes_in_image, extract_bytes_from_image, embed_bytes_in_video, extract_bytes_from_video

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 MB limit

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/embed-image', methods=['POST'])
def api_embed_image():
    f = request.files.get('file')
    secret = request.form.get('secret', '')
    password = request.form.get('password', '')
    if not f or not password:
        return jsonify({'error': 'file and password required'}), 400
    data = f.read()
    # Encrypt secret
    blob = encrypt_payload(secret.encode('utf-8'), password.encode('utf-8'))
    # Embed
    try:
        out_bytes = embed_bytes_in_image(data, blob)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    return send_file(io.BytesIO(out_bytes), download_name='stego.png', as_attachment=True, mimetype='image/png')

@app.route('/api/extract-image', methods=['POST'])
def api_extract_image():
    f = request.files.get('file')
    password = request.form.get('password', '')
    if not f or not password:
        return jsonify({'error': 'file and password required'}), 400
    data = f.read()
    try:
        blob = extract_bytes_from_image(data)
        plain = decrypt_payload(blob, password.encode('utf-8'))
    except (ValueError, struct.error) as e:
        return jsonify({'error': str(e)}), 400
    return jsonify({'secret': plain.decode('utf-8')})

@app.route('/api/embed-video', methods=['POST'])
def api_embed_video():
    f = request.files.get('file')
    secret = request.form.get('secret', '')
    password = request.form.get('password', '')
    if not f or not password:
        return jsonify({'error': 'file and password required'}), 400
    with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as in_tmp:
        in_tmp.write(f.read())
        in_path = in_tmp.name
    with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as out_tmp:
        out_path = out_tmp.name
    try:
        blob = encrypt_payload(secret.encode('utf-8'), password.encode('utf-8'))
        embed_bytes_in_video(in_path, out_path, blob)
        return send_file(out_path, download_name='stego_video.mp4', as_attachment=True, mimetype='video/mp4')
    finally:
        try:
            os.remove(in_path)
        except OSError:
            pass

@app.route('/api/extract-video', methods=['POST'])
def api_extract_video():
    f = request.files.get('file')
    password = request.form.get('password', '')
    if not f or not password:
        return jsonify({'error': 'file and password required'}), 400
    with tempfile.NamedTemporaryFile(delete=False, suffix='.mp4') as in_tmp:
        in_tmp.write(f.read())
        in_path = in_tmp.name
    try:
        blob = extract_bytes_from_video(in_path)
        plain = decrypt_payload(blob, password.encode('utf-8'))
        return jsonify({'secret': plain.decode('utf-8')})
    except (ValueError, struct.error, UnicodeDecodeError) as e:
        return jsonify({'error': str(e)}), 400
    finally:
        try:
            os.remove(in_path)
        except OSError:
            pass

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
