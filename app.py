import os
import logging
from flask import Flask, request, Response, render_template
from twilio.twiml.voice_response import VoiceResponse
from twilio.rest import Client
import requests

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# ---------------- TWILIO ----------------
TWILIO_SID = "AC4dba388fb958e1b20dfed8c0394f499f"
TWILIO_AUTH = "79cd6515c80caabfb04da8b96168759a"
TWILIO_NUMBER = "+15744657235"

client = Client(TWILIO_SID, TWILIO_AUTH)

# ---------------- DEEPGRAM ----------------
DEEPGRAM_API_KEY = "f8644205d56e8ad5e68d8f0b5484540d7ba40ff2"  # Replace with your test API key
DEEPGRAM_URL = "https://api.deepgram.com/v1/listen"

def transcribe_with_deepgram(audio_url):
    """Send recording URL to Deepgram and return transcript"""
    try:
        headers = {"Authorization": f"Token {DEEPGRAM_API_KEY}"}
        payload = {"url": audio_url, "punctuate": True}
        response = requests.post(DEEPGRAM_URL, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        data = response.json()
        transcript = (
            data.get("results", {})
                .get("channels", [])[0]
                .get("alternatives", [])[0]
                .get("transcript", "")
        )
        return transcript.strip()
    except Exception as e:
        logging.error(f"Deepgram transcription error: {e}")
        return ""

def classify_intent(text):
    """Simple keyword-based classification"""
    if not text:
        return "INVALID"
    
    text_lower = text.lower()
    positive_keywords = ["yes", "interested", "ok", "sure", "accept", "agree"]
    negative_keywords = ["no", "not interested", "reject", "decline", "cancel"]
    
    if any(word in text_lower for word in positive_keywords):
        return "POSITIVE"
    elif any(word in text_lower for word in negative_keywords):
        return "NEGATIVE"
    else:
        return "NEUTRAL"

# ---------------- ROUTES ----------------
@app.route("/", methods=["GET"])
def home():
    return render_template("index.html")

@app.route("/call", methods=["POST"])
def bulk_call():
    numbers_raw = request.form.get("numbers", "")
    numbers = [n.strip() for n in numbers_raw.split(",") if n.strip()]
    call_results = []

    for num in numbers:
        try:
            call = client.calls.create(
                to=num,
                from_=TWILIO_NUMBER,
                url=request.url_root + "voice"
            )
            call_results.append({num: call.sid})
        except Exception as e:
            logging.error(f"Error calling {num}: {e}")
            call_results.append({num: f"ERROR: {e}"})

    return {"status": "success", "message": f"Started {len(numbers)} calls", "details": call_results}

@app.route("/voice", methods=["POST"])
def voice():
    resp = VoiceResponse()
    resp.play(url=request.url_root + "static/intro.mp3")
    resp.gather(
        input="speech",
        action=request.url_root + "gather",
        method="POST",
        timeout=5,
        speechTimeout="auto"
    )
    return Response(str(resp), mimetype="application/xml")

@app.route("/gather", methods=["POST"])
def gather():
    recording_url = request.form.get("RecordingUrl")  # Twilio recording URL
    caller = request.form.get("To", "unknown")
    
    speech = transcribe_with_deepgram(recording_url) if recording_url else ""
    classification = classify_intent(speech)
    
    logging.info(f"Caller {caller} said: '{speech}' -> {classification}")
    
    with open("responses.txt", "a", encoding="utf-8") as f:
        f.write(f"{caller}|{speech}|{classification}\n")
    
    resp = VoiceResponse()
    if classification == "POSITIVE":
        resp.play(url=request.url_root + "static/positive.mp3")
    elif classification == "NEGATIVE":
        resp.play(url=request.url_root + "static/negative.mp3")
    else:
        resp.say("Thank you for your response. Your answer has been recorded.")
    
    return Response(str(resp), mimetype="application/xml")

@app.route("/responses", methods=["GET"])
def view_responses():
    if not os.path.exists("responses.txt"):
        return "<h2>No responses yet.</h2>"

    rows = []
    with open("responses.txt", "r", encoding="utf-8") as f:
        for line in f.readlines():
            parts = line.strip().split("|")
            if len(parts) == 3:
                rows.append(parts)

    html = """
    <h2>Caller Responses</h2>
    <table border="1" cellpadding="8" cellspacing="0">
        <tr>
            <th>Caller</th>
            <th>Spoken Response</th>
            <th>Classification</th>
        </tr>
    """
    for caller, response, classification in rows:
        html += f"<tr><td>{caller}</td><td>{response}</td><td>{classification}</td></tr>"
    html += "</table>"
    return html

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, debug=True)
