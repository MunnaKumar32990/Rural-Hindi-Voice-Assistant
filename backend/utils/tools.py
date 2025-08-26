import requests, json

def weather_tool(city="दिल्ली"):
    url = "https://api.open-meteo.com/v1/forecast?latitude=28.6&longitude=77.2&current_weather=true"
    resp = requests.get(url)
    if resp.status_code == 200:
        data = resp.json()
        return f"{city} में तापमान {data['current_weather']['temperature']}°C है।"
    return "मौसम डेटा उपलब्ध नहीं है।"

def price_tool(item, market_prices):
    if item in market_prices:
        return f"आज {item} का भाव ₹{market_prices[item]['price_inr']} प्रति {market_prices[item]['unit']} है।"
    return "भाव उपलब्ध नहीं है।"

def scheme_tool(query, schemes):
    for scheme in schemes:
        if scheme["keyword"] in query:
            return scheme["summary"]
    return "इस योजना की जानकारी नहीं मिली।"
