import streamlit as st
import requests
from audio_recorder_streamlit import audio_recorder
import time

st.title("🎙️ ग्रामीण हिंदी वॉइस असिस्टेंट")

# Initialize session state for offline cache
if 'response_cache' not in st.session_state:
    st.session_state.response_cache = {}

# Get supported dialects
try:
    dialects = requests.get("http://localhost:8000/dialects").json()
    selected_dialect = st.selectbox(
        "बोली चुनें / Select Dialect",
        options=list(dialects.keys()),
        format_func=lambda x: dialects[x]
    )
except:
    st.warning("डायलेक्ट लोड नहीं हो सके। डिफ़ॉल्ट हिंदी का उपयोग किया जाएगा।")
    selected_dialect = "hindi"

# ----- Text Query -----
query = st.text_input("अपना सवाल लिखें (हिंदी में):", "")

if st.button("पूछें (Text)"):
    resp = requests.post("http://localhost:8000/ask", json={"text": query})
    if resp.status_code == 200:
        answer = resp.json()["answer"]
        st.success(answer)
        # also get audio reply
        audio_resp = requests.post("http://localhost:8000/speak", json={"text": answer})
        if audio_resp.status_code == 200:
            st.audio(audio_resp.content, format="audio/mp3")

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
    
    with st.spinner("आवाज़ को समझ रहा हूं..."):
        # Create files dictionary with explicit filename
        files = {"file": ("voice_query.wav", audio_bytes, "audio/wav")}
        params = {"dialect": st.session_state.get('dialect', 'hindi')}
        
        try:
            # Send audio for transcription
            resp = requests.post(
                "http://localhost:8000/transcribe",
                files=files,
                params=params
            )
            
            if resp.status_code == 200:
                response_data = resp.json()
                text_query = response_data["text"]
                st.info(f"आपने कहा: {text_query}")
                
                # Get answer for transcribed text
                with st.spinner("उत्तर ढूंढ रहा हूं..."):
                    ans = requests.post(
                        "http://localhost:8000/ask",
                        json={"text": text_query, "dialect": params["dialect"]}
                    )
                    
                    if ans.status_code == 200:
                        answer = ans.json()["answer"]
                        st.success(answer)
                        
                        # Get voice response
                        with st.spinner("आवाज़ तैयार कर रहा हूं..."):
                            audio_resp = requests.post(
                                "http://localhost:8000/speak",
                                json={"text": answer, "dialect": params["dialect"]}
                            )
                            if audio_resp.status_code == 200:
                                st.audio(audio_resp.content, format="audio/mp3")
                    else:
                        st.error("उत्तर प्राप्त करने में समस्या आई")
            else:
                st.error("आवाज़ को समझने में समस्या आई")
                
        except Exception as e:
            st.error(f"एक त्रुटि हुई: {str(e)}")
            print(f"Error in voice processing: {str(e)}")
        except Exception as e:
            st.error(f"एरर: {str(e)}")
