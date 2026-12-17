import os
from pathlib import Path

import streamlit as st

from subtitles import build_cues, extract_tokens, timestamp, to_srt, to_txt
from transcribe import LANGUAGES, TranscriptionError, transcribe

TYPES = ["mp3", "wav", "m4a", "aac", "flac", "ogg", "opus", "aiff", "webm",
         "mp4", "mov", "mkv", "avi", "wmv", "flv", "mpeg", "3gp"]

st.set_page_config(page_title="Verbatim Subtitles", page_icon="🎙️")
st.title("🎙️ Verbatim Subtitles")
st.caption("Every um and laugh, labelled by speaker. Your file is sent to ElevenLabs for transcription.")

with st.sidebar:
    api_key = st.text_input("ElevenLabs API key", value=os.getenv("ELEVENLABS_API_KEY", ""), type="password")
    language = st.selectbox("Language", list(LANGUAGES))
    num_speakers = st.number_input("Max speakers (0 = auto)", 0, 32, 0)
    separate = st.checkbox("Each speaker is on a separate audio channel (max 5)",
                           help="Best option for people talking over each other. Needs one mic per channel.")
    keyterm_text = st.text_input("Names / jargon, comma separated (optional, costs 20% extra)")
    st.divider()
    roman = st.checkbox("Write Hindi in Roman script", value=True)
    min_conf = st.slider("[unintelligible] below this confidence", 0.0, 0.9, 0.35, 0.05,
                         help="Higher = stricter, more words tagged. Changing this is free.")

upload = st.file_uploader("Upload audio or video", type=TYPES)

if st.button("Generate Subtitles", type="primary", disabled=upload is None):
    st.session_state.pop("result", None)
    if not api_key:
        st.error("Paste your ElevenLabs API key in the sidebar (top-left arrow on a phone).")
    else:
        try:
            with st.spinner("Transcribing... long files take a few minutes."):
                response = transcribe(
                    api_key.strip(), upload.name, upload.getvalue(), language,
                    int(num_speakers), separate,
                    [k.strip() for k in keyterm_text.split(",") if k.strip()],
                )
            st.session_state["result"] = (upload.file_id, upload.name, response)
        except TranscriptionError as e:
            st.error(str(e))

result = st.session_state.get("result")
if result and upload is not None and result[0] == upload.file_id:
    _, name, response = result
    cues = build_cues(extract_tokens(response, min_conf, roman))
    if not cues:
        st.warning("No speech or sounds were detected.")
    else:
        st.subheader("Preview")
        st.dataframe(
            [{"Start": timestamp(c["start"], "."), "End": timestamp(c["end"], "."),
              "Speaker": c["speaker"], "Text": c["text"], "Overlap": "⚠️" if c["overlap"] else ""}
             for c in cues],
            hide_index=True,
        )
        stem = Path(name).stem
        left, right = st.columns(2)
        left.download_button("Download .srt", to_srt(cues).encode("utf-8"), f"{stem}.srt",
                             "application/x-subrip", on_click="ignore")
        right.download_button("Download .txt", to_txt(cues).encode("utf-8"), f"{stem}.txt",
                              "text/plain", on_click="ignore")
