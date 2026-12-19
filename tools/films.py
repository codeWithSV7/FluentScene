"""Render FluentScene's original vector shorts. See README for build dependencies."""

import subprocess as sp
import sys
import tempfile
import wave
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from xml.sax.saxutils import escape
from math import sin, cos

import resvg_py

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studio.scenes import SCENES

OUT = ROOT / "static" / "films"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
ink, cream, coral, dark, gold = "#242439", "#fff0ce", "#ff6542", "#143637", "#ffbe53"
FPS = 12


def rect(x, y, w, h, c, r=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"/>'


def circ(x, y, r, c):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>'


def path(d, c, stroke="none", width=1):
    return f'<path d="{d}" fill="{c}" stroke="{stroke}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>'


def line(d, c, w=3):
    return path(d, "none", c, w)


def group(objects, transform):
    return f'<g transform="{transform}">{objects}</g>'


def txt(x, y, t, c, s):
    return f'<text x="{x}" y="{y}" font-family="DejaVu Sans" fill="{c}" font-weight="bold" text-anchor="middle" font-size="{s}">{escape(t)}</text>'


def plant(x, y, s):
    a = ""
    for angle in (-63, 55, -25, 22, 0):
        a += group(
            path("M0 0Q-47 -54 0 -117Q39 -76 0 0", dark if angle < 0 else "#33815f")
            + line("M0 0L0 -89", "#9fca70", 2),
            f"rotate({angle})",
        )
    return group(
        a + path("M-40 -10H40L30 49H-30Z", "#dd6842") + rect(-44, -13, 88, 14, "#ff9560", 5),
        f"translate({x} {y}) scale({s})",
    )


def person(female, x, y, shirt, t, active, apron=False, glasses=False):
    skin, shade, hair = (
        ("#c97952", "#934532", "#291e31") if female else ("#f1a269", "#be5939", "#142d36")
    )
    blink = (t + (0.7 if female else 0)) % 3.7 < 0.16
    talk = active and abs(sin(14 * t)) > 0.3
    g = path("M-78 0 Q-100 -108 4 -109 Q80 -107 73 -39 L53 53 Q-64 101 -78 0Z", hair)
    if female:
        g += circ(-63, -72, 51, hair) + path(
            "M-82 -43 Q-106 -59 -95 -83 M-31 -102 Q-71 -123 -90 -105", "none", "#573044", 6
        )
    g += path("M-32 33H24V92Q5 132 -41 94Z", skin) + path("M-31 27L25 53V82Q-14 80 -31 55Z", shade)
    body = path("M-136 250L-115 145Q-105 107 -38 88Q-4 122 25 88Q90 106 94 166L103 250Z", shirt)
    body += path("M-107 133Q-72 157 -70 233H-125Z", "#00000014")
    if apron:
        body += (
            line("M-54 101L-39 154H64L45 99", dark, 17)
            + rect(-53, 148, 130, 104, dark, 15)
            + circ(29, 179, 17, cream)
            + path("M20 180Q24 164 39 172Q38 187 20 180", dark)
        )
    elif not female or glasses:
        body += path("M-40 84L-5 104L-38 132L-56 96 M25 84L-5 104L21 127L39 98", cream) + line(
            "M-5 105L6 201", "#ffffff75", 3
        )
    else:
        body += path("M-50 91Q-9 140 33 93L41 102Q-10 150 -58 98Z", "#fff4cd")
        body += line("M-71 103Q-45 135 -52 236", "#843736", 16) + rect(-65, 146, 24, 14, gold, 3)
    head = path(
        "M-48 -14Q-40 -76 12 -80Q68 -76 70 -23L73 -5L88 12Q89 18 72 18Q72 75 23 70Q-42 61 -48 -14",
        skin,
    )
    head += path(
        "M-62 -9Q-80 -92 -9 -103Q42 -119 78 -85Q99 -54 65 -46Q18 -50 1 -72Q-2 -33 -35 -12L-35 17H-56Z",
        hair,
    )
    if not female:
        head += circ(52, -84, 26, hair) + circ(20, -93, 24, hair) + circ(-22, -84, 34, hair)
        head += path("M-36 10Q-17 54 32 55Q62 58 72 35Q71 80 23 75Q-27 68 -36 25", hair)
    head += circ(-38, 7, 15, skin) + line("M-44 6Q-39 0 -34 7", shade, 3)
    if female:
        head += circ(-40, 23, 7, gold) + circ(9, 19, 13, "#de61468c")
    head += line("M18 -22Q30 -31 43 -23 M55 -24L65 -22", hair, 5)
    for xx in (36, 65):
        head += (
            line(f"M{xx - 4} 0h9", hair, 3)
            if blink
            else rect(xx - 3, -10, 8, 15, hair, 5) + circ(xx + 2, -7, 1.6, "white")
        )
    if glasses:
        head += line("M-38 -1L6 -7 M51 -7H59", ink, 4)
        for xx in (28, 77):
            head += f'<circle cx="{xx}" cy="-4" r="21" fill="#ffffff20" stroke="{ink}" stroke-width="4"/>'
    head += (
        path("M35 32Q47 37 62 29Q48 53 35 32", hair)
        if talk
        else line("M38 32Q52 38 61 29", hair, 3)
    )
    bob = 3 * sin(4 * t) + (3 * sin(9 * t) if active else 0)
    g += body + group(
        head, f"translate(0,{bob}) rotate({(3 if active else -2) * sin(2.5 * t)},0,40)"
    )
    lift = (0.5 + 0.5 * sin(2.3 * t)) if active else 0
    arm = line(f"M-80 155Q-108 217 -50 210L{44 + 25 * lift} {203 - 47 * lift}", shirt, 51)
    hand = path("M0 0L32 -11Q39 -13 35 -5L28 3L62 -4Q74 -3 67 7L34 26Q11 34 -2 23Z", skin)
    arm += group(hand, f"translate({38 + 25 * lift} {190 - 47 * lift}) rotate({-17 * lift})")
    return group(g + arm, f"translate({x} {y}) scale({1 if female else -1} 1)")


def scenery(k, t):
    sky, low, sun, build = {
        "coffee": ("#ffac77", "#ffe389", "#fff6ba", "#d97959"),
        "train": ("#555ab7", "#ff9585", "#ffe298", "#525083"),
        "office": ("#126b81", "#a2e6cd", "#fbda83", "#24516c"),
        "rain": ("#386478", "#93bbbd", "#d6dfce", "#376275"),
        "interview": ("#a477b4", "#ffb48c", "#f9db9e", "#985a74"),
    }[k]
    s = f'<defs><linearGradient id="sky" x2="0%" y2="100%"><stop stop-color="{sky}"/><stop offset="1" stop-color="{low}"/></linearGradient></defs>'
    s += rect(-50, -30, 1080, 650, "url(#sky)") + circ(534, 148, 76, sun)
    for i in range(5):
        s += rect(210 * i - 75 + t * (1 + i % 3), 84 + i * 34, 80 + i * 17, 7, "#ffffff68", 4)
    for i in range(14):
        y = 202 + (i * 73) % 104
        x = i * 76 - 35
        s += rect(x, y, 75, 300, build) + rect(x + 14, y - 19, 22, 30, build)
        for n in range(3):
            for j in range(3):
                s += rect(
                    x + n * 20 + 10,
                    y + 12 + 23 * j,
                    10,
                    11,
                    low if (i + n + j) % 3 == 1 else "#00000025",
                )
    s += rect(0, 346, 960, 240, dark)
    if k == "coffee":
        s += path("M0 0H960V440H695V206C695 -30 265 -30 265 206V440H0Z", "#90442f")
        s += line("M265 435V206C265 -30 695 -30 695 206V435", "#522e32", 19)
        s += rect(480, 39, 9, 377, "#693635") + rect(265, 263, 437, 9, "#693635")
        for x in [55, 771]:
            s += rect(x, 39, 140, 210, cream, 3) + rect(x + 7, 46, 126, 196, dark)
            s += txt(x + 70, 81, "CAFÉ", cream, 23)
            for n in range(6):
                s += rect(x + 21, 104 + n * 19, 56 + n % 3 * 8, 4, "#e9ce9a", 1) + rect(
                    x + 98, 104 + n * 19, 19, 4, cream, 2
                )
        for x in [221, 735]:
            s += (
                line(f"M{x} 0V72", ink, 5)
                + circ(x, 93, 22, cream)
                + path(f"M{x - 52} 93q52 -87 104 0Z", gold)
            )
        s += plant(54, 365, 1.15) + plant(885, 360, 0.75)
    if k == "train":
        s += rect(0, 0, 960, 27, ink) + rect(0, 28, 960, 7, coral)
        for x in [50, 878]:
            s += rect(x, 0, 25, 461, ink) + line(
                f"M{x + 12} 131l{126 if x < 500 else -126} -120", ink, 18
            )
        s += rect(114, 63, 206, 73, ink, 6) + txt(212, 113, "4  →  9", cream, 40)
        s += circ(727, 94, 62, ink) + circ(727, 94, 53, coral) + circ(727, 94, 42, cream)
        s += line("M727 58V94L703 106", ink, 5) + group(
            line("M727 94V54", coral, 2), f"rotate({t * 6} 727 94)"
        )
        for i in range(6):
            x = ((i * 307 - t * 45) % 1842) - 430
            s += (
                rect(x, 282, 306, 156, "#e6d4bd", 12)
                + rect(x, 303, 306, 58, "#394767")
                + rect(x + 21, 313, 106, 36, "#94c7ce", 8)
                + rect(x + 147, 313, 113, 36, "#94c7ce", 8)
                + rect(x, 370, 306, 14, coral)
            )
    if k in ("office", "interview"):
        for x in (42, 344, 612, 888):
            s += rect(x, 0, 18, 418, ink)
        s += rect(0, 70, 960, 14, ink) + rect(0, 326, 960, 15, ink)
        if k == "office":
            s += rect(356, 83, 247, 164, "#fff4ce", 6) + txt(479, 118, "Q4 SALES", dark, 19)
            for i in range(5):
                h = 40 + (30 * i) % 55
                s += rect(384 + 41 * i, 225 - h, 25, h, coral if i % 2 else "#2b8386", 4)
        else:
            for x in (0, 778):
                s += rect(x, 0, 190, 410, "#523a50")
                for i in range(3):
                    for j in range(7):
                        h = (i + j * 7) % 31 + 64
                        s += rect(
                            x + 13 + 24 * j,
                            120 + 126 * i - h,
                            22,
                            h,
                            [cream, coral, "#9394cb", gold][(j + i) % 4],
                            3,
                        )
                    s += rect(x, 120 + 126 * i, 190, 12, "#995849")
        s += plant(93, 370, 1.3) + plant(878, 378, 1)
    if k == "rain":
        s += rect(0, 0, 960, 25, ink) + rect(10, 0, 25, 440, ink) + rect(921, 0, 25, 440, ink)
        s += (
            rect(357, 172, 250, 184, "#fac081")
            + rect(342, 154, 281, 56, "#c5473b", 5)
            + txt(482, 191, "MARKET", cream, 27)
        )
        for j in range(13):
            s += rect(339 + j * 22, 201, 22, 36, cream if j % 2 == 0 else "#cf4b43", 10)
        for i in range(99):
            x = (i * 193 - t * 39) % 955
            y = (i * 53 + t * 254) % 440
            s += line(f"M{x} {y}l-6 20", "#c7e7ef95", 2)
        s += (
            line("M701 230V64", ink, 7)
            + path(
                "M489 130Q704 -104 920 130Q867 110 811 132Q758 110 701 132Q649 110 596 132Q545 108 489 130",
                gold,
            )
            + path("M596 130Q698 -102 811 130Q758 110 701 132Q649 110 596 130", coral)
        )
    return s


def svg(k, t, active=False):
    shot = int(t // 5)
    shirts = {
        "coffee": ("#f9b43e", "#f7e9ce"),
        "train": ("#f17454", "#63b5a5"),
        "office": ("#ff6850", "#6267c3"),
        "rain": ("#ffc444", "#e25942"),
        "interview": ("#434785", "#327674"),
    }
    a, b = shirts[k]
    s = (
        scenery(k, t)
        + person(True, 262, 241, a, t, active and shot % 2 == 0, False, k == "interview")
        + person(False, 711, 241, b, t, active and shot % 2 == 1, k == "coffee", k == "office")
    )
    if k in ("coffee", "office", "interview"):
        s += (
            rect(0, 453, 960, 95, "#85402c")
            + rect(0, 449, 960, 25, "#f0a458")
            + rect(0, 474, 960, 10, "#6f3528")
        )
    if k == "coffee":
        s += (
            path("M395 383H462L454 449H403Z", cream)
            + rect(389, 379, 79, 11, ink, 4)
            + rect(399, 399, 61, 30, "#c36d3c")
        )
        for i in range(3):
            s += line(f"M{409 + i * 17} 368q{6 * sin(4 * t)} -14 0 -20 t0 -19", "#ffffffaa", 4)
        if t >= 15:
            x = 550 + max(0, 1 - (t - 15) / 3) * 121
            s += group(
                path("M0 340H70L60 449H9Z", "#f9d898")
                + rect(5, 363, 59, 61, "#bc5d2d", 3)
                + line("M42 384L44 317L68 301", coral, 8)
                + rect(-6, 338, 82, 10, cream, 3)
                + rect(9, 358, 19, 19, "#fff3cb99", 4)
                + rect(36, 355, 21, 23, "#fff3cb99", 4),
                f"translate({x - 36} 0)",
            )
        if t >= 25:
            s += circ(490, 426, 25, gold)
            for j in range(6):
                s += circ(490 + sin(j * 5) * 15, 424 + cos(j * 5) * 13, 4, "#743523")
    elif k == "office":
        s += (
            path("M361 330H578L599 445H381Z", "#505579")
            + circ(478, 386, 15, cream)
            + rect(368, 442, 272, 10, ink, 3)
        )
    elif k == "interview":
        s += (
            path("M403 380L537 369L573 428L421 440Z", cream)
            + txt(481, 413, "CV", ink, 26)
            + plant(820, 420, 0.59)
        )
    else:
        s += rect(0, 475, 960, 66, ink)
        if k == "train":
            s += (
                rect(90, 419, 120, 103, gold, 13)
                + line("M121 417V361H174V417", ink, 8)
                + rect(114, 449, 75, 16, coral, 3)
            )
        else:
            s += (
                path("M90 389H253L225 487H118Z", "#bd6032")
                + line("M122 403Q158 272 221 406", gold, 12)
                + rect(90, 383, 163, 24, cream, 6)
            )
    z, dx, dy = [
        (1, 0, 0),
        (1.36, -332, -44),
        (1.43, -22, -58),
        (1.19, -118, -49),
        (1.28, -30, -41),
        (1, 0, 0),
    ][shot]
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540">'
        + group(s, f"translate({dx} {dy}) scale({z})")
        + "</svg>"
    )


def render(k):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)

        def paint(t, active=False):
            return resvg_py.svg_to_bytes(
                svg_string=svg(k, t, active), skip_system_fonts=True, font_files=[FONT]
            )

        poster = d / "poster.png"
        poster.write_bytes(paint(27.25))

        def ff(*args):
            sp.run(["ffmpeg", "-loglevel", "error", "-y", *args], check=True)

        ff("-i", poster, "-quality", "90", OUT / f"{k}.webp")
        if "posters" in sys.argv:
            return
        (d / "question.txt").write_text(SCENES[k]["prompt"].replace("’", "'"))
        ff(
            "-f",
            "lavfi",
            "-i",
            f"flite=textfile={d}/question.txt:voice=slt",
            "-ar",
            "24000",
            "-b:a",
            "56k",
            OUT / f"{k}.mp3",
        )
        if "prompts" in sys.argv:
            return
        vtt = "WEBVTT\n\n"
        durations = []
        with wave.open(str(d / "voices.wav"), "wb") as voice:
            voice.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            for i, text in enumerate(SCENES[k]["dialogue"]):
                vtt += f"00:00:{5 * i:02d}.180 --> 00:00:{5 * i + 4:02d}.900\n{text}\n\n"
                (d / "line.txt").write_text(text.replace("’", "'"))
                audio = sp.check_output(
                    [
                        "ffmpeg",
                        "-loglevel",
                        "error",
                        "-f",
                        "lavfi",
                        "-i",
                        f"flite=textfile={d}/line.txt:voice={['slt', 'rms'][i % 2]}",
                        "-ar",
                        "24000",
                        "-f",
                        "s16le",
                        "-",
                    ]
                )
                seconds = len(audio) / 48000
                if seconds > 4.65:
                    audio = sp.check_output(
                        [
                            "ffmpeg",
                            "-loglevel",
                            "error",
                            "-f",
                            "s16le",
                            "-ar",
                            "24000",
                            "-i",
                            "-",
                            "-af",
                            f"atempo={seconds / 4.55}",
                            "-f",
                            "s16le",
                            "-",
                        ],
                        input=audio,
                    )
                durations.append(len(audio) / 48000)
                voice.writeframes((bytes(9600) + audio).ljust(240000, b"\x00")[:240000])
        (OUT / f"{k}.vtt").write_text(vtt.rstrip() + "\n")
        with sp.Popen(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "image2pipe",
                "-r",
                str(FPS),
                "-vcodec",
                "png",
                "-i",
                "-",
                "-i",
                str(d / "voices.wav"),
                "-af",
                "loudnorm=I=-18:TP=-2:LRA=7",
                "-ar",
                "24000",
                "-c:a",
                "aac",
                "-b:a",
                "56k",
                "-c:v",
                "libx264",
                "-threads",
                "2",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "23",
                "-movflags",
                "+faststart",
                str(OUT / f"{k}.mp4"),
            ],
            stdin=sp.PIPE,
        ) as proc:
            for i in range(30 * FPS):
                t = i / FPS
                proc.stdin.write(paint(t, 0.32 < t % 5 < 0.2 + durations[int(t // 5)]))
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError(k)
        print(k, "ready", flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(render, SCENES))
