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


def _age_value(text):
    return sum(
        int(word) if word.isdecimal() else TENS[word] if word in TENS else SMALL[word]
        for word in text.split()
    )


def _age(text):
    """Read one explicit age phrase. Keep the precision declared by the writer."""
    units = "|".join(list(SMALL)[1:10])
    tens = "|".join(TENS)
    number = rf"(?:[0-9]{{1,3}}|(?:{tens})(?: (?:{units}))?|" + "|".join(SMALL) + ")"
    stop = r"(?=$|[.,!?)\x3b]| (?:with|in|wearing|holding|and|who|standing|years? old)\b)"
    # A number after "aged" belongs to the subject. Prioritise it over age adjectives
    # later in the sentence, which can describe an accessory.
    bounds = rf"({number}) to ({number})"
    between = rf"between ({number}) and ({number})"
    for pattern in (rf"aged? {bounds}", rf"aged? {between}", rf"{between}{stop}", rf"{bounds} years? old"):
        hit = re.search(rf"\b{pattern}\b", text)
        if hit:
            lo, hi = _age_value(hit[1]), _age_value(hit[2])
            return ([lo, hi], True) if lo <= hi <= 120 else (None, False)
    for cue, approx in [
        (r"aged?", False),
        (r"(?:about|around)", True),
        (r"(?:woman|man|girl|boy|child|person) of", False),
    ]:
        hit = re.search(rf"\b{cue} ({number})" + (r"\b" if cue == "aged?" else stop), text)
        if hit:
            age = _age_value(hit[1])
            return ([age, age], approx) if age <= 120 else (None, False)
    decades = "|".join(DECADES)
    hit = re.search(rf"\bin (?:his|her|their) (?:(?:early|mid|late) )?({decades}|[2-9]0s)\b", text)
    if hit:
        word = hit[1]
        lo = DECADES[word] if word in DECADES else int(word[:-1])
        return [lo, lo + 9], True
    subject = re.split(r"\b(?:with|in|wearing|holding|under)\b", text)[0]
    hit = re.search(rf"\b({number}) years? old\b", subject)
    if hit:
        age = _age_value(hit[1])
        return ([age, age], False) if age <= 120 else (None, False)
    if re.search(r"\bteen(?:age|ager)?\b", subject):
        return [13, 19], True
    return None, False


def _positive(text, pattern):
    """Carry a negative through an or-list, stopping at a new phrase."""
    boundary = r"[.!?\x3b]|(?<!not )\b(?:but|with|in|who|wearing|and|holding)\b"
    for hit in re.finditer(r"\b(?:" + pattern + r")\b", text):
        before = re.split(boundary, text[: hit.start()])[-1]
        if "," in before:
            tail = re.split(boundary, text[hit.end() :], maxsplit=1)[0]
            if not re.search(r"\b(?:or|nor)\b", before.rsplit(",", 1)[-1] + tail):
                before = before.rsplit(",", 1)[-1]
        if not re.search(r"\b(?:no|without|not|never)\b", before):
            return hit[0]
    return None


def _height(text, age):
    """Choose one of four measuring frames and name the evidence for that choice."""
    subject = re.split(r"\b(?:with|in|wearing|under|holding|of)\b", text)[0]
    if age and age[1] < 13:
        return 1.25, "age"
    if not age and re.search(r"\b(boy|girl|child|toddler)\b", subject):
        return 1.25, "child noun"
    for word, size in (("tall", 1.83), ("lanky", 1.83), ("short", 1.55), ("tiny", 1.55)):
        if _positive(text, rf"{word} in stature|is {word}(?=$| and\b|[,.])"):
            return size, word
        if _positive(
            subject,
            rf"{word}(?! (?:hair(?:ed)?|bob|hat|beard(?:ed)?|coat|skirt|boots?|sleeve[sd]?|dress|nose|ponytail|curls)\b)",
        ):
            return size, word
        if re.search(rf", {word}(?=$|[,.]| and (?:thin|round|stooped|slim|broad|stocky|lanky)\b)", text):
            return size, word
    return 1.70, "default"


def _weathered(text):
    """A weathered coat says nothing about the owner's face."""
    if _positive(text, r"(?:weathered|sun worn) (?:(?:\w+ ){0,2})(?:skin|face|complexion|features)"):
        return True
    subject = re.split(r"\b(?:with|in|wearing|under|holding|of)\b|,", text)[0]
    return bool(_positive(subject, r"(?:weathered|sun worn) (?!coat\b|jacket\b|hat\b|clothes\b)\w+"))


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
    moustache = _positive(text, r"(?:(?:big|white|grey|gray|black|brown|thin|thick) ){0,2}mo?ustache")
    height, scale_source = _height(text, age)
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
        "weathered": True if _weathered(text) else None,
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
        height_m=height,
        height_source=scale_source,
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
