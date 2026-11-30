import json, time
from http.server import BaseHTTPRequestHandler, HTTPServer

SHORT_CODE = "*920#"
UNLOCK_WINDOW = 300      # bank PIN unlock lasts 5 minutes
PINS, UNLOCKED = {}, {}

def ussd(body):
    msisdn, text = body["msisdn"], body.get("text", "")
    steps = [s for s in text.split("*") if s]
    if not steps:
        return "CON Bank PIN\n1. Set bank PIN\n2. Unlock bank-to-wallet"
    if steps[0] == "1":
        if msisdn in PINS: return "END Bank PIN already set."
        if len(steps) == 1: return "CON Enter new 4-digit bank PIN:"
        if len(steps) == 2: return "CON Confirm bank PIN:"
        if steps[1] != steps[2] or len(steps[1]) != 4: return "END PINs do not match."
        PINS[msisdn] = steps[1]; return "END Bank PIN set."
    if steps[0] == "2":
        if msisdn not in PINS: return "END Set a bank PIN first (option 1)."
        if len(steps) == 1: return "CON Enter bank PIN:"
        if steps[1] != PINS[msisdn]: return "END Wrong bank PIN."
        UNLOCKED[msisdn] = time.time() + UNLOCK_WINDOW
        return "END Unlocked for 5 minutes. Go ahead with your bank transfer."
    return "END Invalid choice."

def decide(point, data):
    print(point, json.dumps(data), flush=True)
    if point == "transfer.authorize" and data.get("type") == "bank_to_wallet":
        msisdn = data.get("to", {}).get("msisdn")
        if UNLOCKED.get(msisdn, 0) > time.time():
            UNLOCKED.pop(msisdn)                 # one transfer per unlock
            return {"decision": "allow"}
        return {"decision": "reject", "message": f"Dial {SHORT_CODE} and enter your bank PIN first."}
    return {"decision": "allow"}

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])) or b"{}")
        if self.path.startswith("/ussd"):
            msg = ussd(body); out = {"message": msg[4:], "continueSession": msg.startswith("CON")}
        else:
            out = decide(body.get("point"), body.get("data", {}))
        raw = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.end_headers(); self.wfile.write(raw)

HTTPServer(("", 4010), H).serve_forever()
