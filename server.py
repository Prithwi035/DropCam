import cv2
import socket
import threading
import time
import argparse
import os
import sys
from flask import Flask, Response, render_template_string

app = Flask(__name__)

# ── Global state ─────────────────────────────────────────────────────────────
frame_lock    = threading.Lock()
current_frame = None
camera_running = False
camera_index  = 0          # Change to 1, 2 … if wrong camera opens
public_url    = None       # Set by ngrok thread

# ── HTML template ─────────────────────────────────────────────────────────────
HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
<title>DropCam</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@400;700;800&display=swap');
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  :root {
    --bg: #0a0a0f; --surface: #12121a; --border: #1e1e2e;
    --accent: #00ff88; --accent2: #ff3c6e; --text: #e8e8f0; --muted: #5a5a7a;
  }
  body {
    background: var(--bg); color: var(--text);
    font-family: 'Syne', sans-serif; min-height: 100dvh;
    display: flex; flex-direction: column; align-items: center; overflow-x: hidden;
  }
  body::before {
    content: ''; position: fixed; inset: 0;
    background-image:
      linear-gradient(rgba(0,255,136,0.03) 1px, transparent 1px),
      linear-gradient(90deg, rgba(0,255,136,0.03) 1px, transparent 1px);
    background-size: 40px 40px; pointer-events: none; z-index: 0;
  }
  .wrapper {
    position: relative; z-index: 1; width: 100%; max-width: 900px;
    padding: 24px 20px 40px; display: flex; flex-direction: column;
    align-items: center; gap: 20px;
  }
  header { width: 100%; display: flex; align-items: center; justify-content: space-between; }
  .logo { display: flex; align-items: center; gap: 10px; }
  .logo-dot {
    width: 12px; height: 12px; border-radius: 50%;
    background: var(--accent); box-shadow: 0 0 12px var(--accent);
    animation: pulse 2s ease-in-out infinite;
  }
  @keyframes pulse {
    0%,100% { opacity:1; box-shadow: 0 0 12px var(--accent); }
    50%      { opacity:.5; box-shadow: 0 0 4px var(--accent); }
  }
  .logo h1 { font-size: 1.3rem; font-weight: 800; letter-spacing: -.02em; }
  .logo h1 span { color: var(--accent); }
  .badge {
    font-family: 'Space Mono', monospace; font-size: .65rem;
    color: var(--accent); background: rgba(0,255,136,.08);
    border: 1px solid rgba(0,255,136,.2); padding: 4px 10px;
    border-radius: 20px; letter-spacing: .05em;
  }
  .stream-wrap {
    position: relative; width: 100%; background: var(--surface);
    border: 1px solid var(--border); border-radius: 16px;
    overflow: hidden; aspect-ratio: 16/9;
  }
  .stream-wrap::before, .stream-wrap::after {
    content: ''; position: absolute; width: 20px; height: 20px;
    border-color: var(--accent); border-style: solid; z-index: 3;
  }
  .stream-wrap::before { top:12px; left:12px; border-width: 2px 0 0 2px; }
  .stream-wrap::after  { bottom:12px; right:12px; border-width: 0 2px 2px 0; }
  #stream { width:100%; height:100%; object-fit:cover; display:block; }
  .rec-badge {
    position: absolute; top:18px; right:18px; display:flex; align-items:center; gap:6px;
    background: rgba(10,10,15,.7); backdrop-filter: blur(8px);
    border: 1px solid rgba(255,60,110,.3); border-radius: 20px; padding: 5px 12px;
    font-family: 'Space Mono',monospace; font-size:.6rem; color:var(--accent2);
    letter-spacing:.1em; z-index:4;
  }
  .rec-dot { width:6px; height:6px; border-radius:50%; background:var(--accent2); animation:pulse 1s ease-in-out infinite; }
  .stats { width:100%; display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }
  .stat-card {
    background:var(--surface); border:1px solid var(--border); border-radius:12px;
    padding:14px 16px; display:flex; flex-direction:column; gap:4px;
  }
  .stat-label { font-family:'Space Mono',monospace; font-size:.6rem; color:var(--muted); letter-spacing:.1em; text-transform:uppercase; }
  .stat-value { font-size:1.1rem; font-weight:700; color:var(--accent); }
  .url-section { width:100%; display:flex; flex-direction:column; gap:10px; }
  .url-card {
    background: var(--surface); border:1px solid var(--border); border-radius:12px; padding:16px 20px;
  }
  .url-card h2 { font-size:.7rem; font-family:'Space Mono',monospace; color:var(--muted); letter-spacing:.1em; margin-bottom:10px; text-transform:uppercase; }
  .url-row {
    display:flex; align-items:center; gap:10px; background:var(--bg);
    border:1px solid var(--border); border-radius:8px; padding:10px 14px;
    font-family:'Space Mono',monospace; font-size:.82rem; color:var(--accent); word-break:break-all;
  }
  .url-row.public { border-color: rgba(0,255,136,.3); background: rgba(0,255,136,.04); }
  .copy-btn {
    flex-shrink:0; background:rgba(0,255,136,.1); border:1px solid rgba(0,255,136,.2);
    color:var(--accent); padding:5px 12px; border-radius:6px; cursor:pointer;
    font-family:'Space Mono',monospace; font-size:.65rem; transition:all .2s;
  }
  .copy-btn:hover { background:rgba(0,255,136,.2); }
  .qr-wrap { text-align:center; margin-top:4px; }
  .qr-wrap img { border-radius:8px; border:2px solid var(--border); }
  @media(max-width:500px) {
    .stats { grid-template-columns:1fr 1fr; }
    .stats .stat-card:last-child { grid-column:span 2; }
    .badge { display:none; }
  }
</style>
</head>
<body>
<div class="wrapper">
  <header>
    <div class="logo"><div class="logo-dot"></div><h1>Drop<span>Cam</span></h1></div>
    <span class="badge" id="mode-badge">{{ mode }}</span>
  </header>

  <div class="stream-wrap">
    <img id="stream" src="/video_feed" alt="Live Camera Feed">
    <div class="rec-badge"><div class="rec-dot"></div>LIVE</div>
  </div>

  <div class="stats">
    <div class="stat-card"><span class="stat-label">Status</span><span class="stat-value" id="status">● Live</span></div>
    <div class="stat-card"><span class="stat-label">Protocol</span><span class="stat-value">MJPEG</span></div>
    <div class="stat-card"><span class="stat-label">Access</span><span class="stat-value">{{ access }}</span></div>
  </div>

  <div class="url-section">
    {% if public_url %}
    <div class="url-card">
      <h2>🌍 Public URL (anywhere)</h2>
      <div class="url-row public">
        <span id="pub-url">{{ public_url }}</span>
        <button class="copy-btn" onclick="copyText('pub-url', this)">COPY</button>
      </div>
      <div class="qr-wrap" style="margin-top:12px">
        <img src="https://api.qrserver.com/v1/create-qr-code/?size=140x140&data={{ public_url }}" alt="QR Code" width="140" height="140">
        <p style="margin-top:6px;font-size:.65rem;color:var(--muted);font-family:'Space Mono',monospace">Scan to open on phone</p>
      </div>
    </div>
    {% endif %}
    <div class="url-card">
      <h2>📡 Local URL (same WiFi)</h2>
      <div class="url-row">
        <span id="lan-url">{{ lan_url }}</span>
        <button class="copy-btn" onclick="copyText('lan-url', this)">COPY</button>
      </div>
    </div>
  </div>
</div>
<script>
  function copyText(id, btn) {
    navigator.clipboard.writeText(document.getElementById(id).textContent).then(() => {
      btn.textContent = 'COPIED!';
      setTimeout(() => btn.textContent = 'COPY', 2000);
    });
  }
  const img = document.getElementById('stream');
  const statusEl = document.getElementById('status');
  img.addEventListener('error', () => { statusEl.textContent = '● Error'; statusEl.style.color = 'var(--accent2)'; });
</script>
</body>
</html>
"""

# ── Camera capture thread ─────────────────────────────────────────────────────

def capture_frames():
    global current_frame, camera_running
    cam = cv2.VideoCapture(camera_index)
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    cam.set(cv2.CAP_PROP_FPS, 30)
    camera_running = True

    while camera_running:
        success, frame = cam.read()
        if not success:
            time.sleep(0.05)
            continue
        _, jpeg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
        with frame_lock:
            current_frame = jpeg.tobytes()

    cam.release()


def generate_stream():
    while True:
        with frame_lock:
            frame = current_frame
        if frame is None:
            time.sleep(0.03)
            continue
        yield (b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        time.sleep(0.033)

# ── ngrok tunnel thread ───────────────────────────────────────────────────────

def start_ngrok(authtoken):
    global public_url
    try:
        from pyngrok import ngrok as pyngrok, conf
        if authtoken:
            pyngrok.set_auth_token(authtoken)
        tunnel = pyngrok.connect(5000, bind_tls=True)
        public_url = tunnel.public_url
        print(f'\n  🌍 Public URL   : {public_url}')
        print(f'     Share this with anyone — works outside WiFi!\n')
    except ImportError:
        print('\n  ⚠️  pyngrok not installed. Run: pip install pyngrok')
        print('     Falling back to LAN-only mode.\n')
    except Exception as e:
        print(f'\n  ⚠️  ngrok error: {e}')
        print('     Falling back to LAN-only mode.\n')

# ── Helpers ───────────────────────────────────────────────────────────────────

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'

# ── Routes ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    ip  = get_local_ip()
    lan = f'http://{ip}:5000'
    return render_template_string(HTML,
        lan_url    = lan,
        public_url = public_url,
        mode       = 'PUBLIC + LAN' if public_url else 'LAN ONLY',
        access     = 'Global' if public_url else 'LAN',
    )

@app.route('/video_feed')
def video_feed():
    return Response(generate_stream(), mimetype='multipart/x-mixed-replace; boundary=frame')

# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='DropCam — Camera Streamer')
    parser.add_argument('--ngrok', metavar='AUTHTOKEN',
                        default=os.environ.get('NGROK_AUTHTOKEN'),
                        help='ngrok authtoken (or set NGROK_AUTHTOKEN env var)')
    parser.add_argument('--camera', type=int, default=0,
                        help='Camera index (default 0)')
    parser.add_argument('--quality', type=int, default=75,
                        help='JPEG quality 1-100 (default 75)')
    args = parser.parse_args()

    camera_index = args.camera

    ip = get_local_ip()
    print('\n' + '='*52)
    print('  DropCam — Camera Streamer')
    print('='*52)
    print(f'  Laptop  : http://localhost:5000')
    print(f'  LAN     : http://{ip}:5000')

    # Start ngrok if token provided
    if args.ngrok:
        ng_thread = threading.Thread(target=start_ngrok, args=(args.ngrok,), daemon=True)
        ng_thread.start()
        ng_thread.join(timeout=10)  # wait up to 10s for tunnel URL
    else:
        print('\n  💡 For public access, run with:')
        print('     python server.py --ngrok YOUR_TOKEN')
        print('     Get free token at https://dashboard.ngrok.com/\n')

    print('='*52)
    print('  Press Ctrl+C to stop\n')

    # Start camera
    cam_thread = threading.Thread(target=capture_frames, daemon=True)
    cam_thread.start()
    time.sleep(1)

    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
