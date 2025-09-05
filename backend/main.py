from dotenv import load_dotenv
from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
import json, requests, os, openai
from openai import OpenAI
import tempfile
from pathlib import Path
from functools import lru_cache
import asyncio
import time

# Initialize FastAPI first
app = FastAPI()

# Load environment variables
load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")
if api_key:
    # Remove any whitespace or newlines
    api_key = api_key.strip()

def is_valid_api_key(key: str) -> bool:
    """Validate OpenAI API key format"""
    if not key or not isinstance(key, str):
        return False
    # Clean the key and check format
    key = key.strip()
    return key.startswith("sk-") and len(key) >= 40

# Initialize OpenAI client without immediate validation
client = OpenAI(
    api_key=api_key,
    timeout=30.0
)

@app.on_event("startup")
async def startup_event():
    # Create temp directory first
    temp_dir = Path("temp_audio")
    temp_dir.mkdir(exist_ok=True)
    
    if not is_valid_api_key(api_key):
        print(f"API key format is invalid")
        raise ValueError("Invalid API key format")
    
    print("API key format is valid, continuing startup...")

# ----- Load Data -----
with open("backend/data/market_prices.json", "r", encoding="utf-8") as f:
    MARKET_PRICES = json.load(f)

with open("backend/data/schemes.json", "r", encoding="utf-8") as f:
    SCHEMES = json.load(f)

# ----- Models -----
# Add supported dialects
SUPPORTED_DIALECTS = {
    "hindi": "हिंदी",
    "bhojpuri": "भोजपुरी",
    "awadhi": "अवधी",
    "bundeli": "बुंदेली",
}

class Query(BaseModel):
    text: str
    dialect: str = "hindi"  # default dialect

@lru_cache(maxsize=100)
def get_cached_response(query: str) -> str:
    """Cache responses for frequent queries"""
    return None  # Will be filled by actual responses

# ----- Tools -----
def get_weather(city="दिल्ली"):
    url = "https://api.open-meteo.com/v1/forecast?latitude=28.6&longitude=77.2&current_weather=true"
    resp = requests.get(url)
    if resp.status_code == 200:
        data = resp.json()
        temp = data["current_weather"]["temperature"]
        return f"{city} में वर्तमान तापमान {temp}°C है।"
    return "मौसम डेटा अभी उपलब्ध नहीं है।"

def get_price(item):
    if item in MARKET_PRICES:
        price = MARKET_PRICES[item]["price_inr"]
        unit = MARKET_PRICES[item]["unit"]
        return f"आज {item} का भाव ₹{price} प्रति {unit} है।"
    return "क्षमा करें, यह भाव उपलब्ध नहीं है।"

def get_scheme(query):
    for scheme in SCHEMES:
        if scheme["keyword"] in query:
            return scheme["summary"]
    return "इस योजना की जानकारी उपलब्ध नहीं है।"

# ----- Endpoint -----
# Update the ask endpoint to properly handle OpenAI chat completion
# Add more keywords for better query matching
WEATHER_KEYWORDS = ["मौसम", "बारिश", "ठंड", "तापमान", "गरमी"]
PRICE_KEYWORDS = ["भाव", "दाम", "कीमत", "रेट"]
SCHEME_KEYWORDS = ["योजना", "सरकारी", "सहायता", "सब्सिडी", "किसान"]

@app.post("/ask")
async def ask(query: Query):
    text = query.text.lower()  # Convert to lowercase for better matching
    dialect = query.dialect
    response = None

    # Enhanced domain-specific queries
    if any(word in text for word in WEATHER_KEYWORDS):
        response = get_weather("दिल्ली")
    elif any(word in text for word in PRICE_KEYWORDS):
        for item in MARKET_PRICES:
            if item in text:
                response = get_price(item)
                break
    elif any(word in text for word in SCHEME_KEYWORDS):
        response = get_scheme(text)

    # If no domain-specific response, use GPT
    if not response:
        try:
            completion = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": f"""You are a helpful assistant for rural India. 
                     Respond in {dialect} dialect using simple words and clear language.
                     Keep responses short and practical.
                     Focus on agricultural and rural topics."""},
                    {"role": "user", "content": text}
                ],
                temperature=0.7,
                max_tokens=150
            )
            response = completion.choices[0].message.content
        except Exception as e:
            response = "क्षमा करें, मैं अभी उत्तर नहीं दे पा रहा हूं।"
            print(f"OpenAI Error: {str(e)}")

    return {"answer": response}

# Update transcribe endpoint to handle dialects better
@app.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...), dialect: str = "hindi"):
    if not is_valid_api_key(api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")
    try:
        print(f"Received audio file: {file.filename}")
        
        # Save with unique name
        temp_file = Path("temp_audio") / f"audio_{int(time.time())}.wav"
        
        # Save audio file
        with open(temp_file, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
        
        print(f"Saved audio to: {temp_file}")

        # Transcribe
        with open(temp_file, "rb") as audio_file:
            print("Transcribing audio...")
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language="hi",
                prompt=f"This is a conversation in {dialect} dialect of Hindi about agriculture, weather, or government schemes. Transcribe accurately.",
            )
            
        print(f"Transcription result: {transcript.text}")
        
        # Clean up
        temp_file.unlink()
        
        return {"text": transcript.text, "dialect": dialect}

    except Exception as e:
        print(f"Transcription Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# Update speak endpoint to use better voice settings
@app.post("/speak")
async def speak_text(query: Query):
    if not is_valid_api_key(api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")
    try:
        response = client.audio.speech.create(
            model="tts-1",
            voice="shimmer",
            input=query.text,
            speed=0.9,
            response_format="mp3"
        )

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
            tmp.write(response.content)
            return FileResponse(
                tmp.name, 
                media_type="audio/mpeg", 
                filename="response.mp3",
                background=BackgroundTask(lambda: os.unlink(tmp.name))
            )

    except Exception as e:
        print(f"TTS Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# Add endpoint to get supported dialects
@app.get("/dialects")
async def get_dialects():
    return SUPPORTED_DIALECTS