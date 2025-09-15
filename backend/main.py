from dotenv import load_dotenv
from fastapi import FastAPI, File, UploadFile, HTTPException
from starlette.background import BackgroundTask
from fastapi.responses import FileResponse
from pydantic import BaseModel
import json, requests, os, openai
from openai import OpenAI
import tempfile
from pathlib import Path
from functools import lru_cache
import asyncio
import time
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI first
app = FastAPI()

# Load environment variables
load_dotenv()
api_key = os.getenv("OPENAI_API_KEY")
if api_key:
    # Remove any whitespace or newlines
    api_key = api_key.strip()
    logger.info(f"Loaded API Key (first 5 chars): {api_key[:5]}...{api_key[-5:]}")
    logger.info(f"Loaded API Key Length: {len(api_key)}")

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
logger.info(f"OpenAI client initialized with key: {api_key[:5]}...{api_key[-5:]}")

@app.on_event("startup")
async def startup_event():
    # Create temp directory first
    temp_dir = Path("../temp_audio")
    temp_dir.mkdir(exist_ok=True)
    
    if not is_valid_api_key(api_key):
        logger.error("OpenAI API key is invalid or missing. Please set a valid OPENAI_API_KEY in your .env file.")
        raise ValueError("Invalid OpenAI API Key")
    
    logger.info("OpenAI API key is valid. Continuing startup...")

# ----- Load Data -----
with open("data/market_prices.json", "r", encoding="utf-8") as f:
    MARKET_PRICES = json.load(f)

with open("data/schemes.json", "r", encoding="utf-8") as f:
    SCHEMES = json.load(f)

# ----- Models -----
# Add supported dialects
SUPPORTED_DIALECTS = {
    "hindi": "हिंदी",
    "bhojpuri": "भोजपुरी",
    "awadhi": "अवधी",
    "bundeli": "बुंदेली",
    "marathi": "मराठी",
    "gujarati": "ગુજરાતી",
    "punjabi": "ਪੰਜਾਬੀ",
}

class Query(BaseModel):
    text: str
    dialect: str = "hindi"  # default dialect

@lru_cache(maxsize=100)
def get_cached_response(query: str) -> str:
    """Cache responses for frequent queries"""
    return None  # Will be filled by actual responses

# ----- Tools -----
# Removed redundant functions: get_weather, get_price, get_scheme

# ----- Endpoint -----
# Update the ask endpoint to properly handle OpenAI chat completion
# Add more keywords for better query matching
WEATHER_KEYWORDS = ["मौसम", "बारिश", "ठंड", "तापमान", "गरमी", "जलवायु", "कैसा है मौसम", "आज का मौसम", "धूप", "बादल"]
PRICE_KEYWORDS = ["भाव", "दाम", "कीमत", "रेट", "कितना", "मूल्य", "क्या भाव", "फसल का दाम"]
SCHEME_KEYWORDS = ["योजना", "सरकारी", "सहायता", "सब्सिडी", "किसान", "स्कीम", "लाभ", "सरकारी योजना", "पेंशन", "ग्रामीणी"]

@app.post("/ask")
async def ask(query: Query):
    text = query.text.lower()  # Convert to lowercase for better matching
    dialect = query.dialect
    response = None

    # Enhanced domain-specific queries
    if any(word in text for word in WEATHER_KEYWORDS):
        url = "https://api.open-meteo.com/v1/forecast?latitude=28.6&longitude=77.2&current_weather=true"
        resp = requests.get(url)
        if resp.status_code == 200:
            data = resp.json()
            temp = data["current_weather"]["temperature"]
            response = f"दिल्ली में वर्तमान तापमान {temp}°C है।"
        else:
            response = "मौसम डेटा अभी उपलब्ध नहीं है।"
    elif any(word in text for word in PRICE_KEYWORDS):
        for item in MARKET_PRICES:
            if item in text:
                price = MARKET_PRICES[item]["price_inr"]
                unit = MARKET_PRICES[item]["unit"]
                response = f"आज {item} का भाव ₹{price} प्रति {unit} है।"
                break
        if not response:
            response = "क्षमा करें, यह भाव उपलब्ध नहीं है।"
    elif any(word in text for word in SCHEME_KEYWORDS):
        for scheme in SCHEMES:
            if scheme["keyword"] in text:
                response = scheme["summary"]
                break
        if not response:
            response = "इस योजना की जानकारी उपलब्ध नहीं है।"

    # If no domain-specific response, use GPT
    if not response:
        try:
            completion = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": f"""आप ग्रामीण भारत के लिए एक सहायक हैं। 
                    आपका काम उपयोगकर्ताओं को स्थानीय भाषा में सटीक और व्यावहारिक जानकारी प्रदान करना है।
                    आपको मौसम, कृषि, सरकारी योजनाओं और आवश्यक सेवाओं से संबंधित सवालों के जवाब देने हैं।
                    कृपया {dialect} बोली में सरल शब्दों और स्पष्ट भाषा का प्रयोग करके उत्तर दें।
                    जवाब संक्षिप्त और सीधे मुद्दे पर होने चाहिए।
                    यदि सीधे तौर पर कोई जानकारी उपलब्ध न हो, तो भी विनम्रता से जवाब दें।"""},
                    {"role": "user", "content": text}
                ],
                temperature=0.7,
                max_tokens=150
            )
            response = completion.choices[0].message.content
        except Exception as e:
            response = "क्षमा करें, मैं अभी उत्तर नहीं दे पा रहा हूं। कृपया बाद में पुनः प्रयास करें।"
            logger.error(f"OpenAI Chat Completion Error: {str(e)}")

    return {"answer": response}

# Update transcribe endpoint to handle dialects better
@app.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...), dialect: str = "hindi"):
    if not is_valid_api_key(api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")
    try:
        logger.info(f"Received audio file: {file.filename}, content type: {file.content_type}")
        
        # Save with unique name
        temp_file = Path("../temp_audio") / f"audio_{int(time.time())}.wav"
        
        # Save audio file
        with open(temp_file, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
        logger.info(f"Audio file saved to: {temp_file}, size: {len(content)} bytes")
        
        print(f"Saved audio to: {temp_file}")

        # Transcribe
        with open(temp_file, "rb") as audio_file:
            logger.info("Transcribing audio...")
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language="hi",
                prompt=f"This is a conversation in {dialect} dialect of Hindi about agriculture, weather, or government schemes. Transcribe accurately.",
            )
            
        logger.info(f"Transcription result: {transcript.text}")
        
        # Clean up
        temp_file.unlink()
        
        return {"text": transcript.text, "dialect": dialect}

    except Exception as e:
        logger.error(f"Transcription Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# Update speak endpoint to use better voice settings
@app.post("/speak")
async def speak_text(query: Query):
    if not is_valid_api_key(api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")
    try:
        logger.info(f"Synthesizing speech for text: {query.text[:50]}...")
        response = client.audio.speech.create(
            model="tts-1",
            voice="shimmer",
            input=query.text,
            speed=0.9,
            response_format="mp3"
        )

        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp:
            tmp.write(response.content)
            logger.info(f"Speech audio saved to: {tmp.name}, size: {len(response.content)} bytes")
            return FileResponse(
                tmp.name, 
                media_type="audio/mpeg", 
                filename="response.mp3",
                background=BackgroundTask(lambda: os.unlink(tmp.name))
            )

    except Exception as e:
        logger.error(f"TTS Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# Add endpoint to get supported dialects
@app.get("/dialects")
async def get_dialects():
    return SUPPORTED_DIALECTS

@app.get("/test-openai-key")
async def test_openai_key():
    if not is_valid_api_key(api_key):
        raise HTTPException(status_code=401, detail="Invalid API key format. Please check your .env file.")
    try:
        # Attempt a simple API call, e.g., list models
        models = client.models.list()
        logger.info(f"Successfully listed {len(models.data)} OpenAI models.")
        return {"status": "success", "message": f"Successfully connected to OpenAI. Found {len(models.data)} models.", "key_first_chars": api_key[:5]}
    except Exception as e:
        logger.error(f"OpenAI API key test failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"OpenAI API key test failed: {str(e)}")