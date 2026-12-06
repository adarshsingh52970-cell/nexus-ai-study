NEXUS AI STUDY — SETUP (Windows PowerShell)

1) ZIP extract karo.
2) Extracted folder open karo, jahan app.py hai.
3) PowerShell address bar mein 'powershell' type karke Enter karo, ya terminal us folder mein open karo.
4) Virtual environment banao:
   py -3.12 -m venv venv
   (Agar Python 3.12 nahi hai to: python -m venv venv)

5) Activate:
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\venv\Scripts\Activate.ps1

6) Packages install:
   python -m pip install --upgrade pip
   pip install -r requirements.txt

7) .env banao:
   Copy-Item .env.example .env
   Notepad .env
   OPENAI_API_KEY= ke baad apni API key paste karo.
   API key kisi ko share mat karna. ChatGPT subscription aur API billing alag hote hain.

8) Start:
   python -m uvicorn app:app --host 127.0.0.1 --port 8000 --reload

9) Browser:
   http://127.0.0.1:8000

YOUTUBE TRANSCRIPT:
- App pehle YouTube captions automatically fetch karne ki koshish karta hai.
- Agar captions available nahi hain ya YouTube access block kare, YouTube video > ...more > Show transcript > transcript copy karke app ke Transcript box mein paste karo.
- Sirf public/playable video link hona captions ki guarantee nahi hai.
- Live streams, disabled captions, age/region restrictions, ya YouTube rate limits ki wajah se auto-fetch fail ho sakta hai.
- App video ke visuals/diagrams ko nahi dekhta; notes transcript-based hote hain.

STOP SERVER:
PowerShell mein Ctrl + C.

API KEY SAFETY:
.env ko public GitHub par upload mat karna. API usage par OpenAI ki separate billing ho sakti hai.
