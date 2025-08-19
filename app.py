import os, json, re, traceback
from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS
from dotenv import load_dotenv
import google.generativeai as genai
from twilio.rest import Client as TwilioClient

# --- Boot ---
load_dotenv()

# Gemini
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY not found in .env")
genai.configure(api_key=API_KEY)
MODEL = genai.GenerativeModel("gemini-1.5-flash")

# Twilio
TWILIO_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM = os.getenv("TWILIO_WHATSAPP_FROM", "")  # e.g. whatsapp:+14155238886
if not (TWILIO_SID and TWILIO_TOKEN and TWILIO_FROM):
    print("[WARN] Twilio env vars missing. WhatsApp sending will fail until set.")
twilio_client = TwilioClient(TWILIO_SID, TWILIO_TOKEN) if (TWILIO_SID and TWILIO_TOKEN) else None

app = Flask(__name__)
CORS(app)

# Ensure survey_responses.json exists
if not os.path.exists("survey_responses.json"):
    with open("survey_responses.json", "w") as f:
        pass

# In-memory session state
session_data = {}

# Example prepopulated users
prepopulated_users = {
    "whatsapp:+911234567890": {"name": "Alice", "age": "25", "city": "Chennai"}
}

# --- Helpers ---
def _extract_json(txt: str):
    try:
        return json.loads(txt)
    except Exception:
        pass
    m = re.search(r"\{[\s\S]*\}|\[[\s\S]*\]", txt)  # try to grab first json-ish block
    if m:
        try:
            obj = json.loads(m.group(0))
            # normalize to {"questions":[...]} shape if array
            if isinstance(obj, list):
                return {"questions": obj}
            return obj
        except Exception:
            pass
    return None

def generate_questions(topic: str, count: int = 5):
    prompt = f"""
You are a government survey designer.
Create exactly {count} short, neutral, clear questions for the topic below.

Topic: "{topic}"

Return only valid JSON in this format:
{{
  "questions": [
    {{
      "question": "string",
      "type": "single_choice|multi_choice|number|text",
      "options": ["..."]?,
      "optional": true|false
    }}
  ]
}}
"""
    try:
        resp = MODEL.generate_content(prompt)
        data = _extract_json(resp.text or "")
    except Exception as e:
        print("[Gemini ERROR]", e)
        data = None

    if not data or "questions" not in data or not isinstance(data["questions"], list):
        # Fallback
        print("[Gemini] fallback questions")
        qs = [
            {"question": f"Q{i+1} about {topic}?", "type": "text", "optional": False}
            for i in range(count)
        ]
        return {"questions": qs}

    cleaned = []
    for item in data["questions"]:
        if isinstance(item, dict) and "question" in item:
            q = {
                "question": str(item["question"]).strip(),
                "type": item.get("type", "text"),
                "optional": bool(item.get("optional", False))
            }
            if q["type"] in ("single_choice", "multi_choice"):
                opts = item.get("options", [])
                if isinstance(opts, list) and opts:
                    q["options"] = [str(o) for o in opts]
            cleaned.append(q)

    if not cleaned:
        cleaned = [{"question": f"Q{i+1} about {topic}", "type": "text", "optional": False} for i in range(count)]
    return {"questions": cleaned[:count]}

def format_question_for_whatsapp(q, num=None):
    text = q["question"]
    if q.get("optional"):
        text += " (Optional)"
    if q["type"] in ("single_choice", "multi_choice") and q.get("options"):
        options_text = "\n".join([f"{i+1}. {opt}" for i, opt in enumerate(q["options"], 1)])
        text += f"\n{options_text}\nReply with the number of your choice."
    if num is not None:
        text = f"Q{num}: {text}"
    return text.strip()  # Ensure no trailing whitespace

def send_whatsapp(to_number: str, body: str):
    """Send a WhatsApp message using Twilio REST. Logs any errors."""
    if not twilio_client:
        print("[Twilio] Skipped send (client not configured). To:", to_number, "| Body:", body)
        return
    try:
        msg = twilio_client.messages.create(
            from_=TWILIO_FROM,
            to=to_number,
            body=body
        )
        print(f"[Twilio] sent -> SID: {msg.sid} | To: {to_number}")
    except Exception as e:
        print("[Twilio ERROR] could not send message:", e)
        print(f"Failed to send to {to_number}. Message body: {body}")
        traceback.print_exc()

def ask_next_question(user_number: str):
    """Figure out the next question to ask and send it via WhatsApp."""
    user_data = session_data[user_number]
    survey = user_data["survey"]
    step = user_data["step"]
    if step < len(survey):
        q = survey[step]
        body = format_question_for_whatsapp(q, num=step + 1)
        send_whatsapp(user_number, body)
    else:
        # completed
        send_whatsapp(user_number, "Survey completed! ✅ Thank you for participating.")
        saved_data = {
            "phone": user_number,
            "topic": user_data["topic"],
            "responses": user_data.get("answers", [])
        }
        with open("survey_responses.json", "a") as f:
            json.dump(saved_data, f)
            f.write("\n")
        del session_data[user_number]

# --- Routes ---
@app.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True})

@app.route("/generate", methods=["POST"])
def generate():
    try:
        payload = request.get_json(force=True) or {}
        topic = (payload.get("topic") or "").strip()
        count = int(payload.get("count") or 5)
        count = max(1, min(count, 15))
        if not topic:
            return jsonify({"error": "Missing 'topic'"}), 400
        out = generate_questions(topic, count)
        return jsonify(out), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/whatsapp", methods=["POST"])
def whatsapp():
    """
    Twilio will POST here for every inbound WhatsApp message.
    We send outgoing messages via REST (send_whatsapp), and return a quick 200.
    """
    try:
        incoming_msg = (request.values.get('Body') or "").strip()
        from_number = request.values.get('From', '')  # e.g. "whatsapp:+91xxxx"
        print(f"[Webhook] from={from_number} | body='{incoming_msg}'")

        if not from_number.startswith("whatsapp:"):
            # In sandbox, Twilio supplies whatsapp:+...; being safe:
            from_number = f"whatsapp:{from_number}"

        prepop = prepopulated_users.get(from_number, {})

        # New session: expects "Topic,Count" or just "Topic"
        if from_number not in session_data:
            if not incoming_msg:
                send_whatsapp(from_number, "Send: <topic>,<num_questions> (e.g., Family Bonding,3)")
                return ("", 200)

            parts = incoming_msg.split(",")
            topic = parts[0].strip()
            count = 5
            if len(parts) > 1:
                try:
                    count = int(parts[1].strip())
                    count = max(1, min(count, 15))
                except:
                    count = 5

            survey = generate_questions(topic, count)

            # prepopulate (skip only if optional and we have a value)
            for q in survey["questions"]:
                q_text = q["question"].lower()
                if q.get("optional") and q_text in prepop:
                    q["answer"] = prepop[q_text]
                    q["skip"] = True
                else:
                    q["skip"] = False

            # initialize session
            session_data[from_number] = {
                "step": 0,
                "topic": topic,
                "survey": survey["questions"],
                "answers": []
            }

            # skip prepopulated questions at the start
            step = 0
            while step < len(survey["questions"]) and survey["questions"][step].get("skip"):
                session_data[from_number]["answers"].append({
                    "question": survey["questions"][step]["question"],
                    "answer": survey["questions"][step]["answer"]
                })
                step += 1

            session_data[from_number]["step"] = step
            send_whatsapp(from_number, f"Starting survey on '{topic}'.")
            ask_next_question(from_number)
            return ("", 200)

        # Existing session: record answer, move on
        user_data = session_data[from_number]
        step = user_data["step"]

        if step >= len(user_data["survey"]):
            # already done, just say thanks again
            send_whatsapp(from_number, "Survey already completed. Thanks! ✅")
            return ("", 200)

        current_q = user_data["survey"][step]
        answer_text = incoming_msg

        # single/multi-choice map number to text
        if current_q["type"] in ("single_choice", "multi_choice") and current_q.get("options"):
            try:
                index = int(incoming_msg.strip()) - 1
                if 0 <= index < len(current_q["options"]):
                    answer_text = current_q["options"][index]
                else:
                    send_whatsapp(from_number, f"Invalid choice. Reply with a number 1–{len(current_q['options'])}.")
                    return ("", 200)
            except:
                send_whatsapp(from_number, "Invalid input. Reply with the number of your choice.")
                return ("", 200)

        # save answer
        user_data["answers"].append({"question": current_q["question"], "answer": answer_text})

        # advance step, skipping any prepopulated
        next_step = step + 1
        while next_step < len(user_data["survey"]) and user_data["survey"][next_step].get("skip"):
            user_data["answers"].append({
                "question": user_data["survey"][next_step]["question"],
                "answer": user_data["survey"][next_step]["answer"]
            })
            next_step += 1

        user_data["step"] = next_step
        ask_next_question(from_number)
        return ("", 200)

    except Exception as e:
        print("[Webhook ERROR]", e)
        traceback.print_exc()
        # still return 200 so Twilio doesn't retry storm; but log the error
        return ("", 200)

# --- Dashboard ---
@app.route("/dashboard", methods=["GET"])
def dashboard():
    surveys = []
    try:
        with open("survey_responses.json") as f:
            for line in f:
                if line.strip():
                    surveys.append(json.loads(line))
    except FileNotFoundError:
        surveys = []

    html = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Survey Dashboard</title>
        <style>
            body { font-family: Arial; margin: 20px; }
            table { border-collapse: collapse; width: 100%; }
            th, td { border: 1px solid #ddd; padding: 8px; }
            th { background-color: #4CAF50; color: white; }
            tr:nth-child(even){background-color: #f2f2f2;}
            tr:hover {background-color: #ddd;}
        </style>
    </head>
    <body>
        <h2>Survey Dashboard</h2>
        {% if surveys %}
        <table>
            <tr><th>Phone</th><th>Topic</th><th>Question</th><th>Answer</th></tr>
            {% for survey in surveys %}
                {% for qa in survey.responses %}
                <tr>
                    <td>{{ survey.phone }}</td>
                    <td>{{ survey.topic }}</td>
                    <td>{{ qa.question }}</td>
                    <td>{{ qa.answer }}</td>
                </tr>
                {% endfor %}
            {% endfor %}
        </table>
        {% else %}
        <p>No survey responses yet.</p>
        {% endif %}
    </body>
    </html>
    """
    return render_template_string(html, surveys=surveys)

if __name__ == "__main__":
    # IMPORTANT: listen on 0.0.0.0 for ngrok/docker, or keep 127.0.0.1 if you prefer
    app.run(host="127.0.0.1", port=5000, debug=True)
