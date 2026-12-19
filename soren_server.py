# a tiny local server: your soren.html page talks to this, and this talks to the brain you pick.
# the API key never leaves your computer, and never ends up in the page's own code.
import http.server, json, os

PROVIDER = "groq"  # "groq" (free) or "anthropic" (Claude, cheap but not free). flip this one word to switch.
SYSTEM = "You are Soren, a witty, slightly sassy personal AI assistant. Keep replies short: a sentence or two."

if PROVIDER == "groq":
    from groq import Groq
    client = Groq()  # reads GROQ_API_KEY from the environment
    MODEL = "llama-3.1-8b-instant"  # fast and free; see console.groq.com/docs/models for the current list
else:
    from anthropic import Anthropic
    client = Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    MODEL = "claude-haiku-5-5"

def ask_brain(message):
    if PROVIDER == "groq":
        resp = client.chat.completions.create(
            model=MODEL,
            max_tokens=300,
            messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": message}],
        )
        return resp.choices[0].message.content
    else:
        resp = client.messages.create(
            model=MODEL, max_tokens=300, system=SYSTEM,
            messages=[{"role": "user", "content": message}],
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
        if self.path != '/ask':
            self.send_response(404); self._cors(); self.end_headers(); return
        length = int(self.headers.get('Content-Length', 0))
        body = json.loads(self.rfile.read(length) or b'{}')
        message = body.get('message', '')
        try:
            reply = ask_brain(message)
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
