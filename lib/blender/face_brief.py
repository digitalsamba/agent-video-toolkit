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
        return [lo, lo + 9]
    units = "|".join(list(SMALL)[1:10])
    decades = "|".join(TENS)
    number = rf"(?:[0-9]{{1,3}}|(?:{decades})(?: (?:{units}))?|" + "|".join(SMALL) + ")"
    hit = re.search(rf"\b({number}) years? old\b", text) or re.search(
        rf"\b(?:aged?|about|around) ({number})\b", text
    )
    if hit:
        words = hit[1].split()
        age = sum(int(w) if w.isdecimal() else TENS[w] if w in TENS else SMALL[w] for w in words)
        if 0 <= age <= 120:
            return [age, age]
    exact = re.search(r"\b(?:woman|man|girl|boy|child|person) of ([0-9]{1,3})\b", text)
    if exact and int(exact[1]) <= 120:
        return [int(exact[1])] * 2
    if re.search(r"\bteen(?:age|ager)?\b", text):
        return [13, 19]
    return None


def _positive(text, pattern):
    for hit in re.finditer(r"\b(?:" + pattern + r")\b", text):
        before = text[: hit.start()].rsplit(",", 1)[-1]
        if not re.search(r"\b(no|without|not|never)\b(?:\s+\w+){0,3}\s*$", before):
            return hit[0]
    return None


def request(sentence: str, style: str) -> dict:
    if not sentence.strip():
        raise ValueError("Write a sentence describing the character")
    style = style.strip().lower()
    if style not in STYLES:
        raise ValueError(f"Unknown style {style!r}")
    text = " ".join(re.sub("[-‑–]", " ", sentence.lower()).split())

    def match(words, what):
        term = _positive(
            text, r"(?:" + "|".join(sorted(words, key=len, reverse=True)) + r") (?:" + what + r")"
        )
        return term.rsplit(" ", 1)[0] if term else None

    age = _age(text)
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
    # The scale defines a measuring frame for the rig, never someone's measured height.
    if age and age[1] < 13:
        height = 1.25
    elif _positive(text, r"tall|lanky"):
        height = 1.83
    elif _positive(text, r"tiny|short (?:and|in stature)"):
        height = 1.55
    else:
        height = 1.70
    return dict(
        sentence=sentence,
        style=style,
        traits=traits,
        approximate_age=bool(age and (age[0] != age[1] or re.search(r"\b(?:about|around)\b", text))),
        from_model=[k for k, v in traits.items() if v is None],
        height_m=height,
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
