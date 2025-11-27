import os
import logging
from flask import Flask, request, Response, render_template
from twilio.twiml.voice_response import VoiceResponse
from twilio.rest import Client

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# ------------------------------------------
# Keywords for detection
# ------------------------------------------
positive_keywords = ["yes", "interested", "okay", "sure", "yeah"]
negative_keywords = ["no", "not interested", "later", "stop"]

# ------------------------------------------
# Home / Status Route
# ------------------------------------------
@app.route("/", methods=["GET"])
def home():
    return {"status": "ok", "message": "Voice demo server running"}

# ------------------------------------------
# UI Page
# ------------------------------------------
@app.route("/ui", methods=["GET"])
def ui_page():
    return render_template("index.html")

# ------------------------------------------
# Bulk Calling Route
# ------------------------------------------
@app.route("/call", methods=["POST"])
def bulk_call():
    # Get user input numbers from form
    numbers_raw = request.form.get("numbers", "")
    numbers = [n.strip() for n in numbers_raw.split(",") if n.strip()]

    # Twilio credentials from environment
    client = Client(os.environ["TWILIO_SID"], os.environ["TWILIO_AUTH"])

    call_results = []

    for num in numbers:
        call = client.calls.create(
            to=num,
            from_=os.environ["TWILIO_NUMBER"],
            url=request.url_root + "voice"  # Twilio gets call flow here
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

    # Play intro mp3
    resp.play(url=request.url_root + "static/intro.mp3")

    # Ask Twilio to gather speech
    resp.gather(
        input="speech",
        action="/gather",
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
    caller = request.form.get("From", "unknown")
    logging.info(f"Caller {caller} said: {speech}")

    # Save the result
    with open("responses.txt", "a") as f:
        f.write(f"{caller}: {speech}\n")

    resp = VoiceResponse()

    # Determine positive or negative
    if any(word in speech for word in positive_keywords):
        resp.play(url=request.url_root + "static/positive.mp3")
    elif any(word in speech for word in negative_keywords):
        resp.play(url=request.url_root + "static/negative.mp3")
    else:
        resp.say("Sorry, I could not understand you. Please try again later.")

    return Response(str(resp), mimetype="application/xml")

# ------------------------------------------
# Start server
# ------------------------------------------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, debug=True)





