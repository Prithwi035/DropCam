# DropCam — Camera Streamer (LAN + Internet)

Stream your webcam to **any device anywhere** — same WiFi or across the internet.

## Install

```bash
pip install flask opencv-python pyngrok
```

## Usage

### LAN only (same WiFi)
```bash
python server.py
```

### Public access (anywhere in the world)
```bash
python server.py --ngrok YOUR_NGROK_TOKEN
```

Or via environment variable:
```bash
export NGROK_AUTHTOKEN=your_token
python server.py
```

## Get your free ngrok token
1. Sign up at https://dashboard.ngrok.com/ (free)
2. Copy your authtoken from the dashboard
3. Pass it with `--ngrok`

## Terminal output example
```
====================================================
  DropCam — Camera Streamer
====================================================
  Laptop  : http://localhost:5000
  LAN     : http://192.168.1.42:5000

  🌍 Public URL   : https://abc123.ngrok-free.app
     Share this with anyone — works outside WiFi!
====================================================
```

Open the public URL on any phone/browser worldwide.
The web UI shows both URLs + a scannable QR code.

## Options

| Flag | Description |
|---|---|
| `--ngrok TOKEN` | Enable public tunnel |
| `--camera N` | Camera index (default 0) |
| `--quality N` | JPEG quality 1-100 (default 75) |

## Troubleshooting

| Problem | Fix |
|---|---|
| Wrong camera | `--camera 1` |
| Laggy on mobile data | `--quality 50` |
| ngrok tunnel fails | Check token at dashboard.ngrok.com |
| Black screen | Try `--camera 1` |
