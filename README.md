AI-Powered Multi-Channel Survey Tool

An AI-driven, no-code survey builder that lets users create, deliver, and analyze surveys across **Web and WhatsApp**.  
Built with **Flask, Gemini API, Twilio WhatsApp API, and HTML/JS frontend**, this tool is designed to make surveys smarter, more accessible, and multilingual.  

---

## 🚀 Features
- **Prompt-to-Survey Generation**: Create surveys instantly by just typing a description (powered by Gemini API).
- **Multi-Channel Delivery**: Share and collect responses via **Web** and **WhatsApp** (Twilio).
- **AI-Powered Adaptive Questioning**: Next questions adapt dynamically to previous answers.
- **Multilingual Support**: Auto-detects user language and continues survey in their language.
- **Digital Consent Layer**: Shows consent + purpose of survey before starting for trust & transparency.
- **Lightweight JSON Storage**: Stores survey structure and responses efficiently.
- **Dashboard (Future Scope)**: Admin panel for monitoring survey stats and responses.

---

## 🛠️ Tech Stack
- **Frontend**: HTML + JavaScript (survey form)
- **Backend**: Flask (Python)
- **AI Integration**: Google Gemini API
- **Messaging**: Twilio WhatsApp API
- **Database**: JSON-based storage (MVP, easy to migrate to MongoDB/MySQL later)

---

## 📂 Project Structure
.
├── app.py              # Flask backend
├── index.html          # Web survey UI
├── .env                # Environment variables (DO NOT UPLOAD)
├── requirements.txt    # Python dependencies
├── .gitignore          # Ignore sensitive files
└── README.md           # Project documentation

---

## ⚙️ Setup & Installation
1. **Clone the repo**  
   git clone https://github.com/yourusername/survey-tool.git  
   cd survey-tool  

2. **Create a virtual environment & install dependencies**  
   python -m venv venv  
   venv\Scripts\activate   # On Windows  
   source venv/bin/activate # On Linux/Mac  
   pip install -r requirements.txt  

3. **Configure environment variables** (create a `.env` file)  
   GEMINI_API_KEY=your_gemini_key  
   TWILIO_ACCOUNT_SID=your_sid  
   TWILIO_AUTH_TOKEN=your_auth_token  
   TWILIO_WHATSAPP_FROM=whatsapp:+14155238886  

4. **Run the app**  
   python app.py  

5. **Expose locally with ngrok**  
   ngrok http 5000  

6. **Set webhook in Twilio** with your ngrok URL  
   Example: https://<your_ngrok_url>/whatsapp  

---

## 📊 Example Use Case
- Prompt: "Create a survey about laptop buying preferences"  
- Generated Q1: "What is your primary use for this laptop?"  
- Channels: Can answer via **Web form** or **WhatsApp**.  

---

## 🔮 Future Enhancements
- Voice-based survey (phone bot with Speech-to-Text + Text-to-Speech).
- Real-time validation & anomaly detection.
- Advanced dashboard with enumerator performance tracking.
- Integration with larger databases (MongoDB/MySQL).

---

## 📌 References
- Gemini API Docs → https://ai.google.dev  
- Twilio WhatsApp API → https://www.twilio.com/whatsapp  
- Flask Documentation → https://flask.palletsprojects.com  
- UN Data Collection → https://unstats.un.org  
- MOSPI (India Statistics) → http://mospi.nic.in  
- UN Sustainable Development Goals → https://sdgs.un.org/goals  

---

## ✨ Authors
👤 **Dineesh**  
📧 dineeshkalai07@gmail.com

