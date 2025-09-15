import streamlit as st
import requests
from audio_recorder_streamlit import audio_recorder
import time

st.set_page_config(layout="centered", page_title="स्थानीय बोली वॉइस असिस्टेंट")

st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;700&display=swap');

    html, body, [class*="st-"] {
        font-family: 'Noto Sans Devanagari', sans-serif;
        color: #333333;
    }
    .main-header {
        font-size: 2.5em;
        color: #4CAF50;
        text-align: center;
        margin-bottom: 30px;
        font-weight: 700;
    }
    .stButton>button {
        background-color: #4CAF50;
        color: white;
        border-radius: 5px;
        padding: 10px 20px;
        font-size: 1.1em;
        border: none;
        cursor: pointer;
        transition: all 0.2s ease-in-out;
    }
    .stButton>button:hover {
        background-color: #45a049;
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(0, 0, 0, 0.2);
    }
    .stTextInput>div>div>input {
        border-radius: 5px;
        border: 1px solid #cccccc;
        padding: 10px;
    }
    .stSelectbox>div>div>div {
        border-radius: 5px;
        border: 1px solid #cccccc;
        padding: 5px;
    }
    .stAudio {
        margin-top: 20px;
    }
    .stSpinner>div>div {
        color: #4CAF50;
    }
    </style>
    <h1 class="main-header">🎙️ स्थानीय बोली वॉइस असिस्टेंट / Local Dialect Voice Assistant</h1>
    """, unsafe_allow_html=True)

# Initialize session state for offline cache
if 'response_cache' not in st.session_state:
    st.session_state.response_cache = {}
if 'selected_dialect' not in st.session_state:
    st.session_state.selected_dialect = "hindi"

# Get supported dialects
col1, col2 = st.columns([1, 4])
with col1:
    st.markdown("**बोली चुनें / Select Dialect**")
with col2:
    try:
        dialects = requests.get("http://localhost:8000/dialects").json()
        st.session_state.selected_dialect = st.selectbox(
            "बोली चुनें",  # Provide a non-empty label
            options=list(dialects.keys()),
            format_func=lambda x: dialects[x],
            key="dialect_selector",
            index=list(dialects.keys()).index(st.session_state.selected_dialect) if st.session_state.selected_dialect in dialects else 0,
            label_visibility="collapsed"
        )
    except requests.exceptions.ConnectionError:
        st.warning("डायलेक्ट लोड नहीं हो सके। डिफ़ॉल्ट हिंदी का उपयोग किया जाएगा।")
        st.session_state.selected_dialect = "hindi"

st.markdown("--- ")

# ----- Text Query -----
st.subheader("📝 अपना सवाल लिखें")
query = st.text_input("अपना सवाल लिखें", "", placeholder="यहां अपना सवाल लिखें...", label_visibility="collapsed")

if st.button("पूछें (Text)", use_container_width=True):
    if query:
        with st.spinner("उत्तर ढूंढ रहा हूं..."):
            resp = requests.post("http://localhost:8000/ask", json={"text": query, "dialect": st.session_state.selected_dialect})
            if resp.status_code == 200:
                answer = resp.json()["answer"]
                st.success(answer)
                audio_resp = requests.post("http://localhost:8000/speak", json={"text": answer, "dialect": st.session_state.selected_dialect})
                if audio_resp.status_code == 200:
                    st.audio(audio_resp.content, format="audio/mp3")
                else:
                    st.warning(f"आवाज़ प्रतिक्रिया प्राप्त करने में समस्या आई: {audio_resp.status_code} - {audio_resp.text}")
                    print(f"Frontend TTS Error for text query: Status {audio_resp.status_code}, Response: {audio_resp.text}")
            else:
                st.error(f"उत्तर प्राप्त करने में समस्या आई: {resp.status_code} - {resp.text}")
                print(f"Frontend Ask Error for text query: Status {resp.status_code}, Response: {resp.text}")
    else:
        st.warning("कृपया अपना सवाल लिखें।")

st.markdown("--- ")

# ----- Voice Query -----
st.subheader("🎤 बोलकर पूछें")

audio_bytes = audio_recorder(
    text="रिकॉर्ड करने के लिए क्लिक करें",
    recording_color="#e8b62c",
    neutral_color="#6aa36f",
    pause_threshold=2.0  # Longer pause for rural users
)

if audio_bytes:
    st.audio(audio_bytes, format="audio/wav")
    st.info(f"रिकॉर्ड की गई आवाज़ का आकार: {len(audio_bytes)} बाइट्स")
    
    with st.spinner("आवाज़ को समझ रहा हूं..."):
        # Create files dictionary with explicit filename
        files = {"file": ("voice_query.wav", audio_bytes, "audio/wav")}
        
        print(f"Sending transcription request with dialect: {st.session_state.selected_dialect}")
        try:
            # Send audio for transcription
            resp = requests.post(
                "http://localhost:8000/transcribe",
                files=files,
                params={"dialect": st.session_state.selected_dialect}
            )
            
            if resp.status_code == 200:
                response_data = resp.json()
                text_query = response_data["text"]
                st.info(f"आपने कहा: {text_query}")
                
                # Get answer for transcribed text
                with st.spinner("उत्तर ढूंढ रहा हूं..."):
                    ans = requests.post(
                        "http://localhost:8000/ask",
                        json={"text": text_query, "dialect": st.session_state.selected_dialect}
                    )
                    
                    if ans.status_code == 200:
                        answer = ans.json()["answer"]
                        st.success(answer)
                        
                        # Get voice response
                        with st.spinner("आवाज़ तैयार कर रहा हूं..."):
                            audio_resp = requests.post(
                                "http://localhost:8000/speak",
                                json={"text": answer, "dialect": st.session_state.selected_dialect}
                            )
                            if audio_resp.status_code == 200:
                                st.audio(audio_resp.content, format="audio/mp3")
                            else:
                                st.warning(f"आवाज़ प्रतिक्रिया प्राप्त करने में समस्या आई: {audio_resp.status_code} - {audio_resp.text}")
                                print(f"Frontend TTS Error for voice query: Status {audio_resp.status_code}, Response: {audio_resp.text}")
                    else:
                        st.error(f"उत्तर प्राप्त करने में समस्या आई: {ans.status_code} - {ans.text}")
                        print(f"Frontend Ask Error for voice query: Status {ans.status_code}, Response: {ans.text}")
            else:
                st.error(f"आवाज़ को समझने में समस्या आई: {resp.status_code} - {resp.text}")
                print(f"Frontend Transcription Error: Status {resp.status_code}, Response: {resp.text}")
                
        except requests.exceptions.ConnectionError:
            st.error("सर्वर से कनेक्ट नहीं हो सका। कृपया सुनिश्चित करें कि बैकएंड चल रहा है।")
            print("Frontend Connection Error: Could not connect to the backend server.")
        except Exception as e:
            st.error(f"एक अज्ञात त्रुटि हुई: {str(e)}")
            print(f"Frontend Unknown Error: {str(e)}")
