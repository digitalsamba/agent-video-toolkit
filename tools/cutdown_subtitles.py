"""Subtitles burned into a cut-down as plates: one rounded plate behind each line.

Used by cutdown.py --subtitles. The subtitle file belongs to the source video, so its
times are on the source timeline; `map_cues` carries them through the segments onto
the timeline of the finished cut-down. `write_plates` draws every cue once with Pillow
and writes an ffconcat list, which ffmpeg reads as a single input and lays over the
frame. That needs neither the subtitles nor the ass filter, which many ffmpeg builds
leave out.
"""
from __future__ import annotations

import html
import platform
import re
from dataclasses import dataclass
from pathlib import Path

TIME = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})\s*-->\s*(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})")
TAG = re.compile(r"</?[^>]+>|\{\\[^}]*\}")

# A piece of a cue left by a cut is dropped below this length, unless it is the whole cue
SHORTEST_PIECE = 0.3
# Drawn at this multiple and scaled down, so the plate corners are smooth
OVERSAMPLE = 3
SMALLEST_SIZE = 20
MAX_LINES = 4

FONTS = {
    "Darwin": ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc"],
    "Linux": ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
    "Windows": ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf"],
}


@dataclass
class Cue:
    start: float
    end: float
    text: str


def _seconds(hours, minutes, seconds, fraction) -> float:
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds) + int(fraction.ljust(3, "0")) / 1000


def read_cues(path: Path) -> list[Cue]:
    """Cues from an SRT or WebVTT file, in order of their start. Numbers, the header,
    cue settings and markup are dropped, and the lines of a cue are joined: the frame
    of a cut-down is narrower than the one the file was wrapped for."""
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    cues: list[Cue] = []
    for block in re.split(r"\n{2,}", text.strip()):
        lines = [line for line in block.split("\n") if line.strip()]
        at = next((i for i, line in enumerate(lines) if TIME.search(line)), None)
        if at is None:
            continue
        match = TIME.search(lines[at])
        parts = match.groups()
        start, end = _seconds(*parts[:4]), _seconds(*parts[4:])
        body = " ".join(html.unescape(TAG.sub("", line)).strip() for line in lines[at + 1:])
        body = " ".join(body.split())
        if body and end > start:
            cues.append(Cue(start, end, body))
    if not cues:
        raise ValueError(f"no subtitle cues found in {path}")
    return sorted(cues, key=lambda cue: cue.start)


def map_cues(cues: list[Cue], ranges: list[tuple[float, float]]) -> tuple[list[Cue], int]:
    """Cues on the timeline of the cut-down, and how many fell outside it.

    `ranges` are the kept source ranges in the order they are joined. A cue that a cut
    runs through is shown for the part that is kept; a part too short to read is dropped.
    """
    mapped: list[Cue] = []
    shown: set[int] = set()
    offset = 0.0
    for start, end in ranges:
        for number, cue in enumerate(cues):
            a, b = max(cue.start, start), min(cue.end, end)
            whole = a == cue.start and b == cue.end
            if b - a <= 0 or (b - a < SHORTEST_PIECE and not whole):
                continue
            mapped.append(Cue(a - start + offset, b - start + offset, cue.text))
            shown.add(number)
        offset += end - start
    mapped.sort(key=lambda cue: cue.start)
    # Ranges that overlap in the source can put two cues on screen at once: the later one wins
    for cue, following in zip(mapped, mapped[1:]):
        cue.end = min(cue.end, following.start)
    return [cue for cue in mapped if cue.end > cue.start], len(cues) - len(shown)


def load_font(path: str | None, size: int):
    """The font at a size, and whether it is one that was found rather than Pillow's own."""
    from PIL import ImageFont
    if path:
        return ImageFont.truetype(path, size), True
    for candidate in FONTS.get(platform.system(), []):
        try:
            return ImageFont.truetype(candidate, size), True
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size), False   # Pillow 10.1 and later: scalable
    except TypeError:
        return ImageFont.load_default(), False


def wrap(words: list[str], measure, room: float) -> list[str] | None:
    """The fewest lines of at most `room` that hold the words, the longest of them as
    short as it can be. None when they do not fit in MAX_LINES."""
    widths = {}

    def width(start: int, end: int) -> float:
        if (start, end) not in widths:
            widths[start, end] = measure(" ".join(words[start:end]))
        return widths[start, end]

    def best(start: int, lines: int) -> tuple[float, list[int]] | None:
        """Longest line and the cuts for words[start:] on exactly `lines` lines."""
        if lines == 1:
            return (width(start, len(words)), []) if width(start, len(words)) <= room else None
        found = None
        for cut in range(start + 1, len(words) - lines + 2):
            if width(start, cut) > room:
                break
            rest = best(cut, lines - 1)
            if rest is None:
                continue
            longest = max(width(start, cut), rest[0])
            if found is None or longest < found[0]:
                found = (longest, [cut, *rest[1]])
        return found

    for lines in range(1, min(MAX_LINES, len(words)) + 1):
        result = best(0, lines)
        if result is not None:
            edges = [0, *result[1], len(words)]
            return [" ".join(words[a:b]) for a, b in zip(edges, edges[1:])]
    return None


def layout(cues: list[Cue], font_path: str | None, size: int, width: int, margin: int):
    """One size for the whole cut-down: the largest, from `size` down, at which every cue
    wraps between the margins of a frame `width` wide. Returns the font, the size, whether
    the font was found, and the lines of each text."""
    from PIL import Image, ImageDraw
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    texts = list(dict.fromkeys(cue.text for cue in cues))
    while True:
        font, found = load_font(font_path, size * OVERSAMPLE)
        room = width - 2 * margin - 2 * round(size * .5)

        def measure(text: str) -> float:
            return probe.textlength(text, font=font) / OVERSAMPLE

        lines = {text: wrap(text.split(), measure, room) for text in texts}
        if all(lines.values()) or size <= SMALLEST_SIZE:
            break
        size -= 2
    for text in texts:   # a word wider than the frame at the smallest size: one word a line
        lines[text] = lines[text] or text.split()
    return font, size, found, lines


def draw_plates(lines: list[str], font, size: int, colour: tuple, plate: tuple, opacity: float):
    """One cue as an RGBA image cropped to its plates, each line on a plate of its own
    so that a short line does not leave a wide bar."""
    from PIL import Image, ImageDraw
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    pad_x, pad_y, gap = round(size * .5), round(size * .22), round(size * .16)
    # Line height from the font's metrics and not from the text, or a line without
    # descenders sits lower than one with them
    ascent, descent = font.getmetrics()
    plate_h = round((ascent + descent) / OVERSAMPLE) + 2 * pad_y
    widths = [round(probe.textlength(line, font=font) / OVERSAMPLE + .5) + 2 * pad_x for line in lines]
    block_w, block_h = max(widths), len(lines) * plate_h + (len(lines) - 1) * gap
    image = Image.new("RGBA", (block_w * OVERSAMPLE, block_h * OVERSAMPLE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    for row, (line, width) in enumerate(zip(lines, widths)):
        x, y = (block_w - width) // 2 * OVERSAMPLE, row * (plate_h + gap) * OVERSAMPLE
        draw.rounded_rectangle([x, y, x + width * OVERSAMPLE - 1, y + plate_h * OVERSAMPLE - 1],
                               radius=round(plate_h * .22) * OVERSAMPLE,
                               fill=(*plate, round(255 * opacity)))
        draw.text((x + pad_x * OVERSAMPLE, y + pad_y * OVERSAMPLE), line, font=font, fill=(*colour, 255))
    return image.resize((block_w, block_h), Image.LANCZOS)


def write_plates(folder: Path, cues: list[Cue], total: float, width: int, *, font_path: str | None,
                 size: int, margin: int, colour: tuple, plate: tuple, opacity: float) -> dict:
    """Draw the cues into `folder` and write subtitles.ffconcat beside them.

    Every image is a strip of the same size, the width of the frame and the height of
    the tallest cue, with the plates at its bottom: the concat demuxer wants one size,
    and one overlay at a fixed place then sets every cue on the same baseline.
    """
    from PIL import Image
    font, used, found, lines = layout(cues, font_path, size, width, margin)
    images = {text: draw_plates(lines[text], font, used, colour, plate, opacity) for text in lines}
    height = max(image.height for image in images.values())
    height += height % 2
    Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(folder / "sub-blank.png")
    names = {}
    for number, (text, image) in enumerate(images.items()):
        strip = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        image = image.crop((0, 0, min(image.width, width), image.height))
        strip.alpha_composite(image, ((width - image.width) // 2, height - image.height))
        names[text] = f"sub-{number:04d}.png"
        strip.save(folder / names[text])

    # Whole milliseconds from here on: the list holds durations, and rounding each one
    # on its own would let the cues drift from their times over a long cut-down
    entries, clock = [], 0.0
    for cue in cues:
        start, end = round(min(cue.start, total), 3), round(min(cue.end, total), 3)
        if end - start <= 0:
            continue
        if start > clock:
            entries.append(("sub-blank.png", start - clock))
        entries.append((names[cue.text], end - start))
        clock = end
    # The frame after the last cue is clear, and stays: the overlay repeats the last image
    entries.append(("sub-blank.png", max(total - clock, 0.04)))
    listing = ["ffconcat version 1.0"]
    for name, duration in entries:
        listing += [f"file {name}", f"duration {duration:.3f}"]
    listing.append("file sub-blank.png")
    (folder / "subtitles.ffconcat").write_text("\n".join(listing) + "\n", encoding="utf-8")
    return {"size": used, "height": height, "font_found": found,
            "lines": max(len(value) for value in lines.values())}
