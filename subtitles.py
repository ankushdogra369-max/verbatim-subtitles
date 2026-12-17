"""Turn an ElevenLabs Scribe response into speaker-labelled SRT / TXT."""
import math
import re

from romanize import romanize

UNCLEAR = "[unintelligible]"
UNCLEAR_EVENTS = ("unintelligible", "inaudible", "indistinct", "mumbl", "muffled", "garbled")


def extract_tokens(response: dict, min_confidence: float = 0.35, roman: bool = True) -> list[dict]:
    """Keep every word and sound event. Low-confidence words become [unintelligible]."""
    words = response.get("words")
    if words is None:  # multichannel response returned as separate transcripts
        words = [w for t in response.get("transcripts", []) for w in t.get("words", [])]

    tokens = []
    for w in words:
        kind = w.get("type", "word")
        text = (w.get("text") or "").strip()
        if kind == "spacing" or not text or w.get("start") is None:
            continue
        start = float(w["start"])
        end = max(float(w.get("end") or start), start + 0.05)
        speaker = w.get("channel_index")
        if speaker is None:
            speaker = w.get("speaker_id") or "speaker_0"

        if kind == "audio_event":
            label = text.strip("()[] ")
            text = UNCLEAR if any(k in label.lower() for k in UNCLEAR_EVENTS) else f"[{label}]"
        else:
            logprob = w.get("logprob")
            if logprob is not None and math.exp(logprob) < min_confidence:
                text = UNCLEAR
            elif roman:
                text = romanize(text)
        tokens.append({"start": start, "end": end, "speaker": speaker, "text": text})

    tokens.sort(key=lambda t: t["start"])
    labels: dict = {}
    for t in tokens:
        t["speaker"] = labels.setdefault(t["speaker"], f"Speaker {len(labels) + 1}")
    return tokens


def _text(parts: list[str]) -> str:
    joined = " ".join(parts)
    # Collapse a run of unclear words into one tag.
    return re.sub(r"(\[unintelligible\])(\s+\[unintelligible\])+", r"\1", joined)


def build_cues(tokens: list[dict], max_seconds: float = 6.0, max_chars: int = 84,
               max_gap: float = 1.0) -> list[dict]:
    """One open cue per speaker, so an interruption does not chop up the other person's sentence."""
    cues, open_cues = [], {}
    for i, t in enumerate(tokens):
        cue = open_cues.get(t["speaker"])
        if cue:
            took_turn = any(
                o["speaker"] != t["speaker"] and o["start"] >= cue["end"] and o["end"] <= t["start"]
                for o in tokens[cue["last_index"] + 1:i]
            )
            too_long = (t["end"] - cue["start"] > max_seconds
                        or len(" ".join(cue["parts"] + [t["text"]])) > max_chars)
            if took_turn or too_long or t["start"] - cue["end"] > max_gap:
                cue = None
        if cue is None:
            cue = {"start": t["start"], "end": t["end"], "speaker": t["speaker"], "parts": []}
            cues.append(cue)
            open_cues[t["speaker"]] = cue
        cue["parts"].append(t["text"])
        cue["end"] = max(cue["end"], t["end"])
        cue["last_index"] = i

    cues.sort(key=lambda c: (c["start"], c["end"]))
    result = [{"start": c["start"], "end": c["end"], "speaker": c["speaker"],
               "text": _text(c["parts"]), "overlap": False} for c in cues]
    for i, a in enumerate(result):
        for b in result[i + 1:]:
            if b["start"] >= a["end"]:
                break
            if a["speaker"] != b["speaker"]:
                a["overlap"] = b["overlap"] = True
    return result


def timestamp(seconds: float, sep: str = ",") -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def to_srt(cues: list[dict]) -> str:
    return "\n".join(
        f"{i}\n{timestamp(c['start'])} --> {timestamp(c['end'])}\n{c['speaker']}: {c['text']}\n"
        for i, c in enumerate(cues, 1)
    )


def to_txt(cues: list[dict]) -> str:
    return "\n".join(
        f"[{timestamp(c['start'], '.')} - {timestamp(c['end'], '.')}] {c['speaker']}: {c['text']}"
        for c in cues
    ) + "\n"
