"""Check the dedicated production webhook without making any OpenAI request."""
import json
import os
import time
import urllib.error
import urllib.request

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def probe(auth):
    headers = {"Content-Type": "application/json"}
    if auth:
        headers["X-Bewerbius-Token"] = os.environ["BEWERBIUS_WEBHOOK_TOKEN"]
    url = os.environ.get("BEWERBIUS_N8N_URL")
    if url != "http://n8n:5678/webhook/bewerbius-v1":
        print("Unexpected standalone webhook URL.")
        return 1, b""
    req = urllib.request.Request(url, data=b"{}", headers=headers)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=5) as response:
            return response.status, response.read(65536)
    except urllib.error.HTTPError as error:
        return error.code, error.read(65536)
    except OSError:
        return 0, b""

def main():
    for _ in range(30):
        code, body = probe(True)
        if code == 0:
            time.sleep(2)
            continue
        if code == 404:
            print("Production webhook missing.")
            return 10
        try:
            result = json.loads(body)
        except (ValueError, UnicodeError):
            result = {}
        if code == 502 and isinstance(result, dict):
            error = result.get("error")
            if isinstance(error, dict) and error.get("stage") == "Auftrag validieren":
                unauth, _ = probe(False)
                if unauth in (401, 403):
                    print("Production webhook and header authentication: OK")
                    return 0
        print("Webhook response not verified: HTTP", code)
        return 1
    print("Webhook unreachable.")
    return 1

if __name__ == "__main__":
    raise SystemExit(main())
