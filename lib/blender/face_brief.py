"""Turn a character sentence into a face request without a single character-specific slider.

Only the words in the brief supply traits. Anything missing belongs to the source model.
This is a small English vocabulary, not a way of guessing personal information from a face.
"""

from __future__ import annotations

import re

STYLES = ("toy", "feature", "painterly", "natural")
TONES = {
    # Reference colours are unlit sRGB paint. Keep local shading and hue variation.
    "deep brown": "#633c30",
    "dark brown": "#76452d",
    "medium brown": "#ae6844",
    "brown": "#b86b42",
    "tan": "#d68d5e",
    "olive": "#c79765",
    "pink": "#f0ac9f",
    "light": "#efb18d",
    "fair": "#edac86",
    "pale": "#f0c4aa",
}
DECADES = dict(
    zip("twenties thirties forties fifties sixties seventies eighties nineties".split(), range(20, 100, 10))
)
TENS = dict(zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10)))
SMALL = dict(
    zip(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
        range(20),
    )
)


def _age(text):
    """Bounds keep the original precision. The midpoint is only a rendering convention."""
    hit = re.search(r"\b(" + "|".join(DECADES) + r"|[2-9]0s)\b", text)
    if hit:
        word = hit[0]
        lo = DECADES[word] if word in DECADES else int(word[:-1])
        return [lo, lo + 9], True
    stop = r"(?=$|[.,!?)\x3b]| (?:with|in|wearing|and|who|years? old)\b)"
    bounds = r"([0-9]{1,3}) (?:to|and) ([0-9]{1,3})"
    hit = re.search(rf"\b(?:aged?|between) (?:between )?{bounds}{stop}", text) or re.search(
        rf"\b{bounds} years? old\b", text
    )
    if hit:
        lo, hi = int(hit[1]), int(hit[2])
        return ([lo, hi], True) if lo <= hi <= 120 else (None, False)
    units = "|".join(list(SMALL)[1:10])
    decades = "|".join(TENS)
    number = rf"(?:[0-9]{{1,3}}|(?:{decades})(?: (?:{units}))?|" + "|".join(SMALL) + ")"
    hit = re.search(rf"\b(about|around) ({number}){stop}", text)
    approx = bool(hit)
    if hit:
        token = hit[2]
    else:
        hit = (
            re.search(rf"\b({number}) years? old\b", text)
            or re.search(rf"\baged? ({number})\b", text)
            or re.search(rf"\b(?:woman|man|girl|boy|child|person) of ({number}){stop}", text)
        )
        token = hit[1] if hit else None
    if token:
        age = sum(int(w) if w.isdecimal() else TENS[w] if w in TENS else SMALL[w] for w in token.split())
        if 0 <= age <= 120:
            return [age, age], approx
    if re.search(r"\bteen(?:age|ager)?\b", text):
        return [13, 19], True
    return None, False


def _positive(text, pattern):
    """Carry a negative through a list, stopping at a new phrase."""
    for hit in re.finditer(r"\b(?:" + pattern + r")\b", text):
        before = re.split(
            r"[.!?]|\b(?:but|with|wearing|and (?:a|an|the|his|her|their))\b", text[: hit.start()]
        )[-1]
        if "," in before:
            tail = text[hit.end() :].lstrip(",").split(",", 1)[0]
            if not re.search(r"\b(?:or|nor)\b", before.rsplit(",", 1)[-1] + tail):
                before = before.rsplit(",", 1)[-1]
        if not re.search(r"\b(?:no|without|not|never)\b", before):
            return hit[0]
    return None


def _height(text, age):
    # Height here is only a measuring frame for the rig.
    if age and age[1] < 13:
        return 1.25
    person = r"(?:woman|man|girl|boy|person|child|adult|teenager|figure)"
    for word, size in (("tall", 1.83), ("short", 1.55), ("tiny", 1.55)):
        if _positive(text, rf"{word} (?:{person}|in stature)|is {word}(?=$| and\b|[,.])"):
            return size
        if re.search(
            rf"(?:^|, )({word})(?=$|[,.]| and (?:thin|round|stooped|slim|broad|stocky|lanky)\b)", text
        ):
            return size
    return 1.83 if _positive(text, r"lanky") else 1.70


def request(sentence: str, style: str) -> dict:
    if not sentence.strip():
        raise ValueError("Write a sentence describing the character")
    style = style.strip().lower()
    if style not in STYLES:
        raise ValueError(f"Unknown style {style!r}")
    text = re.sub(r"(?<=[0-9])\s*[-‑–]\s*(?=[0-9])", " to ", sentence.lower())
    text = " ".join(re.sub("[-‑–]", " ", text).split())

    def match(words, what):
        term = _positive(
            text, r"(?:" + "|".join(sorted(words, key=len, reverse=True)) + r") (?:" + what + r")"
        )
        return term.rsplit(" ", 1)[0] if term else None

    age, approximate = _age(text)
    beard = _positive(text, r"(?:(?:full|short|trimmed|long|white|grey|gray|black|brown) )?beard(?:ed)?")
    moustache = _positive(text, r"(?:(?:big|white|grey|gray|black|brown|thin|thick) ){0,2}mou?stache")
    traits = {
        "eyes": match(
            ("large", "small", "round", "narrow", "wide", "big", "close set", "wide set"), r"eyes"
        ),
        "lids": match(("heavy", "hooded", "drooping"), r"lids|eyelids|eyes"),
        "brows": match(("thick", "fine", "thin", "arched", "straight", "bushy"), r"brows|eyebrows"),
        "nose": match(
            ("broad", "wide", "narrow", "long", "short", "pointed", "round", "small", "large", "button"),
            "nose",
        ),
        "mouth": match(("small", "wide", "narrow", "large", "thin", "full"), r"mouth|lips"),
        "jaw": match(
            ("broad", "wide", "square", "round", "strong", "narrow", "sharp", "pointed"),
            r"jaw|chin|jawline",
        ),
        "shape": match(("round", "long", "oval", "square", "heart shaped"), "face"),
        "skin": match(TONES, "skin|complexion|skinned"),
        "age": age,
        "weathered": _positive(text, r"weathered|sun worn"),
        "glasses": _positive(
            text, r"(?:(?:gold|silver|black|round|square|wire|rimless) ){0,3}(?:glasses|spectacles)"
        ),
        "moustache": moustache,
        "beard": beard,
    }
    return dict(
        sentence=sentence,
        style=style,
        traits=traits,
        approximate_age=approximate,
        from_model=[k for k, v in traits.items() if v is None],
        height_m=_height(text, age),
        toy=style == "toy",
        covered_lip=bool(beard or moustache),
        long_garment=bool(_positive(text, r"dress|apron|long coat|skirt|robe")),
    )


def finish_settings(spec, swatch):
    """Choose one unlit colour and an age for the painted surface, preserving unspecified colour."""
    traits = spec["traits"]
    colour = TONES.get(traits["skin"])
    target = [int(colour[k : k + 2], 16) / 255 for k in (1, 3, 5)] if colour else list(swatch)
    age = traits["age"]
    return dict(
        source=list(swatch),
        target=target,
        age=sum(age) / 2 if age else None,
        weathered=bool(traits["weathered"]),
        toy=spec["toy"],
    )


def model_prompt(spec):
    """Text for the model maker. Keep the whole sentence, including words outside the small vocabulary."""
    look = {
        "toy": "A small painted toy. Simple shapes, two dot eyes and a clear silhouette.",
        "feature": "A stylised character for an animated feature with expressive painted eyes.",
        "painterly": "A stylised character for a painted film with readable features and broad forms.",
        "natural": "A stylised person with human proportions and painted features.",
    }[spec["style"]]
    return " ".join(
        (
            spec["sentence"].strip().rstrip(".") + ".",
            look,
            "One complete standing figure facing forward. Feet apart and arms clear of the body.",
            "Eyes looking ahead. Even colour without cast shadows, highlights or a background.",
        )
    )
