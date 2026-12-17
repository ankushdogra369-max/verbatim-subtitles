"""One call to the ElevenLabs Speech-to-Text API."""
import requests

API_URL = "https://api.elevenlabs.io/v1/speech-to-text"

LANGUAGES = {
    "Hinglish (Hindi + English)": ("hin", ["eng"]),
    "Auto detect": (None, []),
    "English": ("eng", []),
    "Hindi": ("hin", []),
}


class TranscriptionError(Exception):
    pass


def transcribe(api_key: str, filename: str, data: bytes, language: str,
               num_speakers: int = 0, separate_channels: bool = False,
               keyterms: list[str] | None = None) -> dict:
    primary, secondary = LANGUAGES[language]
    form = {
        "model_id": "scribe_v3",
        "no_verbatim": "false",  # keep fillers, false starts, sounds
        "tag_audio_events": "true",  # laughter, sighs, noise
        "timestamps_granularity": "word",
        "temperature": "0",
    }
    if primary:
        form["language_code"] = primary
    if secondary:
        form["secondary_language_codes"] = secondary
    if separate_channels:
        form["use_multi_channel"] = "true"
        form["multichannel_output_style"] = "combined"
    else:
        form["diarize"] = "true"
        if num_speakers:
            form["num_speakers"] = str(num_speakers)
    if keyterms:
        form["keyterms"] = keyterms  # billed 20% extra

    try:
        r = requests.post(API_URL, headers={"xi-api-key": api_key}, data=form,
                          files={"file": (filename, data)}, timeout=(30, 3600))
    except requests.RequestException as e:
        raise TranscriptionError(f"Could not reach ElevenLabs: {e}") from e

    if r.status_code != 200:
        hint = {401: "Check your API key (and that it has Speech to Text permission).",
                402: "Your account is out of credit.",
                413: "The file is too large.",
                422: "The API rejected the file or a setting.",
                429: "Too many requests or quota reached. Wait, or check your plan."}.get(r.status_code, "")
        raise TranscriptionError(f"ElevenLabs error {r.status_code}. {hint}\n{r.text[:500]}")
    return r.json()
