import os
import logging
from flask import Flask, request, Response, render_template
from twilio.twiml.voice_response import VoiceResponse
from twilio.rest import Client

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# ------------------------------------------
# HARD-CODED TWILIO CREDENTIALS (replace with yours)
# ------------------------------------------
TWILIO_SID = "AC4dba388fb958e1b20dfed8c0394f499f"      # ← Your Twilio SID
TWILIO_AUTH = "47f04e71a46a9bec4601b9da85f67d65"               # ← Your Twilio Auth Token
TWILIO_NUMBER = "+15744657235"                      # ← Your Twilio Number

client = Client(TWILIO_SID, TWILIO_AUTH)

# ------------------------------------------
# Keywords for detection
# ------------------------------------------
positive_keywords = ["yes", "interested", "okay", "sure", "yeah"]
negative_keywords = ["no", "not interested", "later", "stop"]

# ------------------------------------------
# UI Page (default homepage)
# ------------------------------------------
@app.route("/", methods=["GET"])
def home():
    return render_template("index.html")

# ------------------------------------------
# Bulk Calling Route
# ------------------------------------------
@app.route("/call", methods=["POST"])
def bulk_call():
    numbers_raw = request.form.get("numbers", "")
    numbers = [n.strip() for n in numbers_raw.split(",") if n.strip()]

    call_results = []

    for num in numbers:
        call = client.calls.create(
            to=num,
            from_=TWILIO_NUMBER,
            url=request.url_root + "voice"
        )
        call_results.append({num: call.sid})

    return {
        "status": "success",
        "message": f"Started {len(numbers)} calls",
        "details": call_results
    }

# ------------------------------------------
# When call is answered → Play intro + gather speech
# ------------------------------------------
@app.route("/voice", methods=["POST"])
def voice():
    resp = VoiceResponse()
    resp.play(url=request.url_root + "static/intro.mp3")
    resp.gather(
        input="speech",
        action=request.url_root + "gather",
        method="POST",
        timeout=2,
        speechTimeout="auto"
    )
    return Response(str(resp), mimetype="application/xml")

# ------------------------------------------
# Handle speech response from caller
# ------------------------------------------
@app.route("/gather", methods=["POST"])
def gather():
    speech = (request.form.get("SpeechResult") or "").lower()

    # Use 'To' for outbound calls to log the callee's number
    caller = request.form.get("To", "unknown")

    logging.info(f"Caller {caller} said: {speech}")

    # Save response
    with open("responses.txt", "a") as f:
        f.write(f"{caller}: {speech}\n")

    resp = VoiceResponse()
    if any(w in speech for w in positive_keywords):
        resp.play(url=request.url_root + "static/positive.mp3")
    elif any(w in speech for w in negative_keywords):
        resp.play(url=request.url_root + "static/negative.mp3")
    else:
        resp.say("Sorry, I could not understand you. Please try again later.")

    return Response(str(resp), mimetype="application/xml")

# ------------------------------------------
# View all responses in browser
# ------------------------------------------
@app.route("/responses", methods=["GET"])
def view_responses():
    if not os.path.exists("responses.txt"):
        return "<h2>No responses yet.</h2>"

    with open("responses.txt", "r") as f:
        rows = [line.strip().split(":", 1) for line in f.readlines()]

    html = """
    <h2>Caller Responses</h2>
    <table border="1" cellpadding="8" cellspacing="0">
        <tr><th>Caller</th><th>Response</th></tr>
    """
    for caller, response in rows:
        html += f"<tr><td>{caller}</td><td>{response}</td></tr>"

    html += "</table>"
    return html

# ------------------------------------------
# Run server
# ------------------------------------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, debug=True)

