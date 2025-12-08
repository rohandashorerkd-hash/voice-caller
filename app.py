import os
import logging
from flask import Flask, request, Response, render_template
from twilio.twiml.voice_response import VoiceResponse
from twilio.rest import Client
import google.generativeai as genai

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# ---------------- TWILIO ----------------
TWILIO_SID = "AC4dba388fb958e1b20dfed8c0394f499f"
TWILIO_AUTH = "79cd6515c80caabfb04da8b96168759a"
TWILIO_NUMBER = "+15744657235"

client = Client(TWILIO_SID, TWILIO_AUTH)

# ---------------- GEMINI ----------------
GENAI_API_KEY = "AIzaSyA9r6JNJrkapYsjr1AVllHlaXMrDxDykrM"
genai.configure(api_key=GENAI_API_KEY)

def classify_with_gemini(text):
    model = genai.GenerativeModel("gemini-pro")
    prompt = f"""
    Analyze the following phone-call voice transcript in ANY language:

    "{text}"

    Classify the user's intent as one of:

    - POSITIVE (interested, agrees, accepts)
    - NEGATIVE (uninterested, refuses, rejects)
    - NEUTRAL (unclear, unsure)
    - INVALID (noise, no speech, irrelevant)

    Respond with ONLY the single word:
    POSITIVE, NEGATIVE, NEUTRAL or INVALID.
    """
    try:
        ai_response = model.generate_content(prompt)
        classification = ai_response.text.strip().upper()
        if classification not in ["POSITIVE", "NEGATIVE", "NEUTRAL", "INVALID"]:
            logging.warning(f"Unexpected Gemini response: {classification}")
            return "INVALID"
        return classification
    except Exception as e:
        logging.error(f"Gemini API error: {e}")
        return "ERROR"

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
    speech = (request.form.get("SpeechResult") or "").strip()
    caller = request.form.get("To", "unknown")
    logging.info(f"Caller {caller} said: '{speech}'")

    classification = classify_with_gemini(speech)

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
            <th>AI Classification</th>
        </tr>
    """
    for caller, response, classification in rows:
        html += f"<tr><td>{caller}</td><td>{response}</td><td>{classification}</td></tr>"
    html += "</table>"
    return html

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, debug=True)
