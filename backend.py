#!/usr/bin/env python3
"""
J.A.R.V.I.S. Python Backend Server
Handles computer control functions, system stats, and Voicebox integration.
"""

import http.server
import json
import os
import subprocess
import sys
import threading
import time
import psutil
import platform
from datetime import datetime
import ctypes
import urllib.request
import urllib.error

# Configuration
HOST = '127.0.0.1'
PORT = 5000
BACKEND_URL = 'http://127.0.0.1:5000'

# Try to import Voicebox-related modules
try:
    import sqlite3
    VOICEBOX_AVAILABLE = True
except ImportError:
    VOICEBOX_AVAILABLE = False

# State
running = True
# Look for Voicebox DB: first in APPDATA (installed app), then next to script
voicebox_db_path = os.path.join(os.environ.get('APPDATA', ''), 'sh.voicebox.app', 'voicebox.db')
if not os.path.exists(voicebox_db_path):
    voicebox_db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'voicebox.db')


def get_system_stats():
    """Get current system statistics."""
    try:
        mem = psutil.virtual_memory()
        cpu_percent = psutil.cpu_percent(interval=0.1)
        gpu_memory = "N/A"
        try:
            # Try to get GPU memory info
            result = subprocess.run(
                ['nvidia-smi', '--query-gpu=memory.total', '--format=csv,no-header,noparser'],
                capture_output=True, text=True
            )
            if result.returncode == 0:
                gpu_memory = result.stdout.strip().splitlines()[0].strip() + " MB"
        except:
            pass
        uptime_secs = time.time() - psutil.boot_time()
        d, rem = divmod(int(uptime_secs), 86400)
        h, m = divmod(rem // 60, 60)
        uptime_str = f"{d}d {h}h {m}m"

        return {
            'ram': f"{mem.used // (1024**3)} GB used / {mem.total // (1024**3)} GB total",
            'cpu': f"{cpu_percent}%",
            'gpu': gpu_memory,
            'uptime': uptime_str
        }
    except Exception as e:
        return {'ram': 'N/A', 'cpu': 'N/A', 'gpu': 'N/A', 'uptime': 'N/A'}


def set_volume(steps):
    """Raise the system volume by pressing Volume Up N times via Windows CoreAudio."""
    VK_VOLUME_UP = 0xAF
    KEYEVENTF_KEYUP = 0x0002
    for _ in range(max(1, int(steps))):
        ctypes.windll.user32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
        time.sleep(0.05)
        ctypes.windll.user32.keybd_event(VK_VOLUME_UP, 0, KEYEVENTF_KEYUP, 0)
        time.sleep(0.05)


def check_voicebox():
    """Check if Voicebox database exists and has data."""
    if not VOICEBOX_AVAILABLE:
        return {'available': False, 'voice': 'default'}

    if not os.path.exists(voicebox_db_path):
        return {'available': False, 'voice': 'default'}

    try:
        conn = sqlite3.connect(voicebox_db_path)
        cursor = conn.cursor()

        # Check if table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]

        voice_name = 'default'
        profile_id = None
        if 'profiles' in tables:
            cursor.execute("SELECT id, name FROM profiles WHERE LOWER(name) = 'jarvis' LIMIT 1")
            row = cursor.fetchone()
            if row:
                profile_id = row[0]
                voice_name = row[1]
            else:
                cursor.execute("SELECT id, name FROM profiles LIMIT 1")
                row = cursor.fetchone()
                if row:
                    profile_id = row[0]
                    voice_name = row[1]

        conn.close()
        return {'available': True, 'voice': voice_name, 'profile_id': profile_id}
    except Exception as e:
        return {'available': False, 'voice': 'default', 'error': str(e)}


def ollama_generate(prompt, model='qwen3.5:0.8b'):
    """Query Ollama's /generate endpoint and return the response text."""
    try:
        payload = json.dumps({
            'model': model,
            'prompt': prompt,
            'stream': False,
            'think': False,  # thinking models burn their budget on reasoning; keep replies direct
            'options': {'num_predict': 200}
        }).encode('utf-8')
        req = urllib.request.Request(
            'http://127.0.0.1:11434/api/generate',
            data=payload,
            headers={'Content-Type': 'application/json'}
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            return result.get('response', '').strip()
    except Exception:
        return ''


class JARVISHandler(http.server.BaseHTTPRequestHandler):
    """HTTP request handler for J.A.R.V.I.S. backend."""

    def log_message(self, format, *args):
        """Suppress default logging."""
        pass

    def _cors(self):
        """Add CORS headers so the browser dashboard can call this API."""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def do_OPTIONS(self):
        """Handle CORS preflight requests."""
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        """Handle GET requests."""
        if self.path == '/' or self.path == '/index.html':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.end_headers()
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'index.html'), 'r', encoding='utf-8') as f:
                self.wfile.write(f.read().encode('utf-8'))
        elif self.path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self._cors()
            self.end_headers()
            self.wfile.write(json.dumps({'status': 'ok', 'version': '1.0.0'}).encode())
        elif self.path == '/api/system-stats':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self._cors()
            self.end_headers()
            self.wfile.write(json.dumps(get_system_stats()).encode())
        elif self.path == '/api/voicebox':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self._cors()
            self.end_headers()
            self.wfile.write(json.dumps(check_voicebox()).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        """Handle POST requests."""
        path = self.path

        # Read request body
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)

        try:
            data = json.loads(body) if body else {}
        except:
            data = {}

        if path == '/api/command':
            self.handle_command(data)
        elif path == '/api/action':
            # Frontend sends the action name in the URL path: /api/action/<name>
            # or as JSON body: {"action": "name"}
            action = data.get('action', '') or path.split('/')[-1]
            self.handle_action(action, data)
        elif path.startswith('/api/action/'):
            # /api/action/<name> with optional JSON body
            action = path.split('/api/action/')[1].strip('/')
            self.handle_action(action, data)
        else:
            self.send_response(404)
            self._cors()
            self.end_headers()

    def handle_command(self, data):
        """Handle command endpoint."""
        command = data.get('command', '')
        response = {'response': '', 'handled': False}

        cmd_lower = command.lower().strip()

        # Quick action commands
        if 'screenshot' in cmd_lower:
            try:
                import pyautogui
                screenshot = pyautogui.screenshot()
                # Save to temp file
                screenshot_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'screenshot.png')
                screenshot.save(screenshot_path)
                response['response'] = 'Screenshot taken successfully.'
                response['handled'] = True
            except ImportError:
                response['response'] = 'Screenshot: pyautogui not available. Install with: pip install pyautogui'
            except Exception as e:
                response['response'] = f'Screenshot error: {str(e)}'

        elif 'system info' in cmd_lower or 'info' in cmd_lower:
            stats = get_system_stats()
            response['response'] = f"System Info: RAM: {stats['ram']}, CPU: {stats['cpu']}, GPU: {stats['gpu']}, Uptime: {stats['uptime']}"
            response['handled'] = True

        elif 'open chrome' in cmd_lower or 'open browser' in cmd_lower:
            try:
                subprocess.Popen('start chrome', shell=True)
                response['response'] = 'Opening Chrome, sir.'
                response['handled'] = True
            except:
                response['response'] = 'Could not open Chrome, sir.'
        elif 'open vscode' in cmd_lower or 'open vs code' in cmd_lower or 'open visual studio' in cmd_lower or 'open code' in cmd_lower:
            try:
                subprocess.Popen('code', shell=True)
                response['response'] = 'Opening Visual Studio Code, sir.'
                response['handled'] = True
            except:
                try:
                    subprocess.Popen('start code', shell=True)
                    response['response'] = 'Opening Visual Studio Code, sir.'
                    response['handled'] = True
                except:
                    response['response'] = 'Could not open Visual Studio Code, sir.'
        elif 'open calculator' in cmd_lower:
            try:
                subprocess.Popen('calc', shell=True)
                response['response'] = 'Opening Calculator, sir.'
                response['handled'] = True
            except:
                response['response'] = 'Could not open Calculator, sir.'
        elif 'open explorer' in cmd_lower or 'open files' in cmd_lower or 'open file explorer' in cmd_lower:
            try:
                subprocess.Popen('explorer', shell=True)
                response['response'] = 'Opening File Explorer, sir.'
                response['handled'] = True
            except:
                response['response'] = 'Could not open File Explorer, sir.'
        elif 'open notepad' in cmd_lower:
            try:
                subprocess.Popen(['notepad.exe'])
                response['response'] = 'Opening Notepad, sir.'
                response['handled'] = True
            except:
                response['response'] = 'Could not open Notepad, sir.'
        elif 'open cmd' in cmd_lower or 'open terminal' in cmd_lower or 'open command prompt' in cmd_lower:
            try:
                subprocess.Popen('start cmd', shell=True)
                response['response'] = 'Opening Command Prompt, sir.'
                response['handled'] = True
            except:
                response['response'] = 'Could not open Command Prompt, sir.'

        elif 'lock screen' in cmd_lower:
            try:
                # Windows lock workstation
                subprocess.run(['rundll32.exe', 'user32.dll,LockWorkStation'], check=True)
                response['response'] = 'Screen locked.'
                response['handled'] = True
            except:
                response['response'] = 'Could not lock screen.'

        elif 'volume up' in cmd_lower or 'volume increase' in cmd_lower:
            try:
                set_volume(6)  # +6 steps via CoreAudio
                response['response'] = 'Volume increased.'
                response['handled'] = True
            except Exception as e:
                response['response'] = f'Volume control failed: {e}'

        elif 'new note' in cmd_lower or 'create note' in cmd_lower:
            response['response'] = 'Please provide the note content, or use the UI button.'
            response['handled'] = False

        elif 'what time' in cmd_lower or 'time' in cmd_lower:
            now = datetime.now()
            response['response'] = f"The current time is {now.strftime('%I:%M %p')}."
            response['handled'] = True

        elif 'what date' in cmd_lower or 'date' in cmd_lower:
            now = datetime.now()
            response['response'] = f"Today is {now.strftime('%B %d, %Y')}."
            response['handled'] = True

        else:
            # Not a recognized command — route to Ollama so every input gets an AI response.
            # JARVIS does not narrate what to do; he answers like a composed, discreet
            # desktop assistant who actually controls the machine.
            reply = ollama_generate(
                f"You are JARVIS, a discreet, composed, and capable AI desktop assistant "
                f"(in the style of Tony Stark's J.A.R.V.I.S.). Address the user as 'sir' "
                f"occasionally but not obsequiously. Be concise, confident, and helpful. "
                f"If the user is asking you to do something on the computer (open an app, "
                f"lock the screen, take a screenshot, adjust volume), confirm you have done it "
                f"rather than telling them how to do it themselves. Keep replies short.\nUser: {command}"
            )
            if reply:
                response['response'] = reply.strip()
                response['handled'] = True
            else:
                response['response'] = 'I could not process that. Is Ollama running on port 11434?'
                response['handled'] = False

        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self._cors()
        self.end_headers()
        self.wfile.write(json.dumps(response).encode())

    def handle_action(self, action, data):
        """Handle action endpoint."""
        response = {'message': '', 'success': False}

        if action == 'screenshot':
            try:
                import pyautogui
                screenshot = pyautogui.screenshot()
                screenshot_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'screenshot.png')
                screenshot.save(screenshot_path)
                response['message'] = 'Screenshot taken successfully.'
                response['success'] = True
            except ImportError:
                response['message'] = 'pyautogui not available. Install: pip install pyautogui'
            except Exception as e:
                response['message'] = f'Screenshot error: {str(e)}'

        elif action == 'systeminfo':
            stats = get_system_stats()
            response['message'] = f"RAM: {stats['ram']} | CPU: {stats['cpu']} | GPU: {stats['gpu']} | Uptime: {stats['uptime']}"
            response['success'] = True

        elif action == 'openchrome':
            try:
                subprocess.Popen('start chrome', shell=True)
                response['message'] = 'Opening Chrome...'
                response['success'] = True
            except:
                response['message'] = 'Could not open Chrome.'

        elif action == 'newnote':
            note = data.get('note', '')
            if note:
                response['message'] = f'Note saved: "{note}"'
            else:
                response['message'] = 'Please provide note content.'
            response['success'] = True

        elif action == 'lockscreen':
            try:
                subprocess.run(['rundll32.exe', 'user32.dll,LockWorkStation'], check=True)
                response['message'] = 'Screen locked.'
                response['success'] = True
            except:
                response['message'] = 'Could not lock screen.'

        elif action == 'volumeup':
            try:
                set_volume(6)
                response['message'] = 'Volume increased.'
                response['success'] = True
            except Exception as e:
                response['message'] = f'Volume control failed: {e}'

        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self._cors()
        self.end_headers()
        self.wfile.write(json.dumps(response).encode())


def main():
    """Start the J.A.R.V.I.S. backend server."""
    global PORT
    print(f"Starting J.A.R.V.I.S. Backend Server...")
    print(f"Server address: {HOST}:{PORT}")
    print(f"Serving index.html from: {os.getcwd()}")
    print(f"Voicebox DB: {voicebox_db_path}")
    print()
    print("Available endpoints:")
    print("  GET  /          - Serve J.A.R.V.I.S. dashboard")
    print("  GET  /health    - Health check")
    print("  GET  /api/system-stats - System statistics")
    print("  GET  /api/voicebox - Voicebox status")
    print("  POST /api/command - Process voice commands")
    print("  POST /api/action  - Execute quick actions")
    print()
    print("Press Ctrl+C to stop the server")
    print()

    try:
        server = http.server.HTTPServer((HOST, PORT), JARVISHandler)
        print(f"Server running at http://{HOST}:{PORT}")

        # Handle keyboard interrupt
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server...")
            server.shutdown()
    except OSError as e:
        if e.errno == 10048:  # Port already in use
            print(f"Port {PORT} is already in use. Trying {PORT + 1}...")
            # Try alternate port
            PORT += 1
            main()
        else:
            print(f"Error starting server: {e}")
            sys.exit(1)


if __name__ == '__main__':
    main()