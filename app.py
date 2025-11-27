import os
import logging
from flask import Flask, request, Response, render_template
from twilio.twiml.voice_response import VoiceResponse
from twilio.rest import Client

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# ----------------------------------------------------
# HARD-CODED TWILIO CREDENTIALS (replace with real ones)
# ----------------------------------------------------
TWILIO_SID = "AC4dba388fb958e1b20dfed8c0394f499f"        # ← PUT YOUR REAL SID
TWILIO_AUTH = "07936bb092860a72118c80a4c91f32af"                 # ← PUT YOUR REAL AUTH TOKEN
TWILIO_NUMBER = "+15744657235"                        # ← PUT YOUR TWILIO NUMBER

client = Client(TWILIO_SID, TWILIO_AUTH)

# ----------------------------------------------------
# Keywords for detection
# ----------------------------------------------------
positive_keywords = ["yes", "interested", "okay", "sure", "yeah"]
negative_keywords = ["no", "not interested", "later", "stop"]

# ----------------------------------------------------
# Root page (health check)
# ----------------------------------------------------
@app.route("/", methods=["GET"])
def home():
    return {"status": "ok", "message": "Voice demo server running"}

# ----------------------------------------------------
# UI page
# ----------------------------------------------------
@app.route("/ui", methods=["GET"])
def ui_page():
    return render_template("index.html")

# ----------------------------------------------------
# Bulk Call Trigger
# ----------------------------------------------------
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

# ----------------------------------------------------
# When call answers: Play intro + gather speech
# ----------------------------------------------------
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

# ----------------------------------------------------
# Handle Speech
# ----------------------------------------------------
@app.route("/gather", methods=["POST"])
def gather():
    speech = (request.form.get("SpeechResult") or "").lower()
    caller = request.form.get("From", "unknown")

    logging.info(f"Caller {caller} said: {speech}")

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

# ----------------------------------------------------
# Run Server
# ----------------------------------------------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, debug=True)
