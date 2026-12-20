# a tiny local server: your soren.html page talks to this, and this talks to the brain (and voice) you pick.
# the API keys never leave your computer, and never end up in the page's own code.
import http.server, json, os, urllib.request, urllib.error

PROVIDER = "groq"  # "groq" (free), "openai" (ChatGPT, cheap but not free), or "anthropic" (Claude, cheap but not free). flip this one word to switch.
SYSTEM = "You are Soren, a witty, slightly sassy personal AI assistant. Keep replies short: a sentence or two."

# ElevenLabs voice (optional): leave ELEVEN_API_KEY unset and he just uses the browser's own voice instead.
ELEVEN_API_KEY = os.environ.get("ELEVENLABS_API_KEY")
ELEVEN_VOICE_ID = "JBFqnCBsd6RMkjVDRZzb"  # swap for a voice_id from your own ElevenLabs voice library

def elevenlabs_speak(text):
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVEN_VOICE_ID}"
    body = json.dumps({"text": text, "model_id": "eleven_multilingual_v2"}).encode()
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "xi-api-key": ELEVEN_API_KEY, "Content-Type": "application/json", "Accept": "audio/mpeg",
    })
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()  # mp3 bytes

if PROVIDER == "groq":
    from groq import Groq
    client = Groq()  # reads GROQ_API_KEY from the environment
    MODEL = "openai/gpt-oss-20b"  # fast and free; see console.groq.com/docs/models for the current list
elif PROVIDER == "openai":
    from openai import OpenAI
    client = OpenAI()  # reads OPENAI_API_KEY from the environment
    MODEL = "gpt-4o-mini"  # cheap and solid; swap for "gpt-4o" if you want smarter (and pricier) replies
else:
    from anthropic import Anthropic
    client = Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    MODEL = "claude-haiku-5-5"

def ask_brain(history):
    # history is the whole conversation so far: [{"role": "user"/"assistant", "content": "..."}, ...]
    if PROVIDER == "groq" or PROVIDER == "openai":
        # both groq and openai speak the same "chat.completions" dialect
        resp = client.chat.completions.create(
            model=MODEL, max_tokens=300,
            messages=[{"role": "system", "content": SYSTEM}] + history,
        )
        return resp.choices[0].message.content
    else:
        resp = client.messages.create(
            model=MODEL, max_tokens=300, system=SYSTEM, messages=history,
        )
        return "".join(b.text for b in resp.content if b.type == "text")

class Handler(http.server.BaseHTTPRequestHandler):
    def _cors(self):
        # lets soren.html (opened as a local file) call a different origin (localhost:8787)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def do_OPTIONS(self):  # the browser asks "am I allowed to POST here?" before it actually does
        self.send_response(204); self._cors(); self.end_headers()

    def do_POST(self):
        length = int(self.headers.get('Content-Length', 0))
        body = json.loads(self.rfile.read(length) or b'{}')

        if self.path == '/speak':
            if not ELEVEN_API_KEY:
                self.send_response(503); self._cors(); self.end_headers(); return  # not set up: let the page fall back to the browser voice
            try:
                audio = elevenlabs_speak(body.get('text', ''))
            except urllib.error.HTTPError as e:
                self.send_response(e.code); self._cors(); self.end_headers(); return
            except Exception:
                self.send_response(500); self._cors(); self.end_headers(); return
            self.send_response(200); self._cors()
            self.send_header('Content-Type', 'audio/mpeg')
            self.send_header('Content-Length', str(len(audio)))
            self.end_headers()
            self.wfile.write(audio)
            return

        if self.path != '/ask':
            self.send_response(404); self._cors(); self.end_headers(); return
        history = body.get('messages') or []
        try:
            reply = ask_brain(history) if history else "say something lol"
        except Exception as e:
            reply = f"(soren's brain hiccuped: {e})"
        data = json.dumps({"reply": reply}).encode()
        self.send_response(200); self._cors()
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        print("soren server:", fmt % args)

if __name__ == '__main__':
    port = 8787
    print(f"soren's brain ({PROVIDER}) is listening on http://localhost:{port}  (Ctrl+C to stop)")
    http.server.HTTPServer(('localhost', port), Handler).serve_forever()
