from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel
import json, requests, os,openai

load_dotenv()
openai.api_key = os.getenv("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")

app = FastAPI()

# ----- Load Data -----
with open("backend/data/market_prices.json", "r", encoding="utf-8") as f:
    MARKET_PRICES = json.load(f)

with open("backend/data/schemes.json", "r", encoding="utf-8") as f:
    SCHEMES = json.load(f)

# ----- Models -----
class Query(BaseModel):
    text: str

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
@app.post("/ask")
async def ask(query: Query):
    text = query.text
    response = None

    if any(word in text for word in ["मौसम", "बारिश", "ठंड"]):
        response = get_weather("दिल्ली")
    elif any(word in text for word in ["टमाटर", "प्याज़", "गेहूँ"]):
        for item in MARKET_PRICES:
            if item in text:
                response = get_price(item)
                break
    elif "योजना" in text or "किसान" in text:
        response = get_scheme(text)

    if not response:
        response = "मैं इस प्रश्न का उत्तर अभी नहीं दे सकता।"

    return {"answer": response}
