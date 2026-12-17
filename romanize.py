"""Devanagari -> everyday Hinglish (Roman). Rule based and local: it changes script, never adds or drops words."""
import re
import unicodedata

CONSONANTS = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ",
    "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h l".split()))
NUKTA = {"क": "q", "ज": "z", "फ": "f", "ड": "r", "ढ": "rh"}
VOWELS = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ऋ": "ri",
          "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o", "ऍ": "e"}
MATRAS = {"ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri",
          "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o", "ॅ": "e"}
FINAL_SHORT = {"aa": "a", "ee": "i", "oo": "u"}
COMMON = {"है": "hai", "हैं": "hain", "में": "mein", "मैं": "main", "नहीं": "nahi", "यह": "yeh",
          "वह": "woh", "हूँ": "hoon", "हूं": "hoon", "हाँ": "haan", "हां": "haan", "और": "aur",
          "क्यों": "kyun", "यहाँ": "yahan", "वहाँ": "wahan", "बहुत": "bahut", "हम्म": "hmm"}
COMMON = {unicodedata.normalize("NFD", k): v for k, v in COMMON.items()}
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _word(word: str) -> str:
    if word in COMMON:
        return COMMON[word]
    units = []  # [consonant, vowel, nasal, inherent_schwa]
    for ch in word:
        if ch in CONSONANTS:
            units.append([CONSONANTS[ch], "a", "", True])
        elif ch == "़" and units:
            base = next((k for k, v in CONSONANTS.items() if v == units[-1][0] and k in NUKTA), None)
            if base:
                units[-1][0] = NUKTA[base]
        elif ch in MATRAS and units:
            units[-1][1], units[-1][3] = MATRAS[ch], False
        elif ch == "्" and units:
            units[-1][1], units[-1][3] = "", False
        elif ch in VOWELS:
            units.append(["", VOWELS[ch], "", False])
        elif ch in "ंँ" and units:
            units[-1][2] = "n"
        elif ch == "ः" and units:
            units[-1][2] = "h"
        else:
            units.append([ch, "", "", False])

    # Hindi drops the unwritten "a" at the end of a word and between two vowelled syllables.
    last = len(units) - 1
    if last > 0 and units[last][3] and not units[last][2]:
        units[last][1] = ""
    for i in range(last - 1, 0, -1):
        cur, prev, nxt = units[i], units[i - 1], units[i + 1]
        if cur[3] and cur[1] and not cur[2] and prev[1] and nxt[0] and nxt[1]:
            cur[1] = ""

    out = []
    for i, (cons, vowel, nasal, _) in enumerate(units):
        if i == last and i > 0:
            vowel = FINAL_SHORT.get(vowel, vowel)
        if nasal == "n" and i < last and units[i + 1][0] in ("p", "ph", "b", "bh", "m"):
            nasal = "m"
        out.append(cons + vowel + nasal)
    return "".join(out)


def romanize(text: str) -> str:
    text = unicodedata.normalize("NFD", text).replace("।", ".").replace("॥", ".")
    text = re.sub(r"[\u0900-\u0963\u0971-\u097F]+", lambda m: _word(m.group()), text)
    return unicodedata.normalize("NFC", text.translate(DIGITS))
