import streamlit as st
import requests

st.set_page_config(page_title="Rural Hindi Voice Assistant")

st.title("🎙️ ग्रामीण हिंदी वॉइस असिस्टेंट")

query = st.text_input("अपना सवाल लिखें (हिंदी में):", "आज दिल्ली का मौसम कैसा है?")

if st.button("पूछें"):
    resp = requests.post("http://localhost:8000/ask", json={"text": query})
    if resp.status_code == 200:
        st.success(resp.json()["answer"])
    else:
        st.error("सर्वर से उत्तर नहीं मिला।")
