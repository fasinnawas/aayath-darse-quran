"""Adds new classes from the YouTube channel to new-lessons.csv. GitHub runs this every hour
(.github/workflows/new-classes.yml). It needs no password or key.

It reads the channel's public feed, which lists the 15 newest uploads. The surah comes from the
title. The teacher comes from the name printed on the thumbnail, matched against tools/names/.
Videos already handled are kept in tools/seen.txt, so a line you delete or correct stays that way.
"""
import csv, datetime, io, json, os, re, sys, time, unicodedata, urllib.request
from xml.etree import ElementTree
from PIL import Image, ImageChops, ImageStat

CHANNEL = "UCsmJTENBMdUB8ISTkmfZa9A"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME_BOX = (155, 258, 312, 284)  # where the teacher's name is printed on a 480 x 360 thumbnail


def path(*parts):
    return os.path.join(ROOT, *parts)


def get(url):
    for attempt in range(6):
        if attempt:
            time.sleep(3 * attempt)
        try:
            with urllib.request.urlopen(url, timeout=20) as answer:
                return answer.read()
        except OSError as e:
            error = e
    raise error


def key(name):
    """Folds the many English spellings of a surah name into one."""
    s = "".join(c for c in unicodedata.normalize("NFD", name.lower()) if not unicodedata.combining(c)).strip()
    s = re.sub(r"^(surah|surath|surat|sura|soorah|soora)(ul)?[\s-]+", "", s)
    s = re.sub(r"^(aal-i|aalu|aal|ali|al|an|ar|ash|as|at|adh|ad|az)[\s-]+(?=\S)", "", s)
    s = re.sub(r"[^a-z]", "", s).replace("ee", "i").replace("oo", "u")
    s = re.sub(r"([kstdg])h", r"\1", s).replace("q", "k")
    return re.sub(r"(?<=..)h$", "", re.sub(r"(.)\1+", r"\1", s))


with open(path("tools", "surah-names.json"), encoding="utf-8") as f:
    SURAHS = {}
    for number, names in enumerate(json.load(f), 1):
        for name in names:
            SURAHS.setdefault(key(name), number)


def surah_of(title):
    """The surah number, or 0 when the title is not a surah class."""
    if not re.search(r"episode|verses?\b|\bsur(ah?|ath?)\b|\bsoorah?\b", title, re.I):
        return 0
    for part in re.split(r"[|/:]| I (?=verse)| [-–] ", title):
        part = re.sub(r"\(.*?\)", "", re.sub(r"\bverses?\b.*$", "", part, flags=re.I))
        if key(part) in SURAHS:
            return SURAHS[key(part)]
    words = re.search(r"\b(?:surah?|surath?|soorah?)\s+(\S+)(?:\s+(\S+))?", title, re.I)
    if words:
        for guess in (f"{words[1]} {words[2] or ''}", words[1]):
            if key(guess) in SURAHS:
                return SURAHS[key(guess)]
    return 0


def name_strip(data):
    return Image.open(io.BytesIO(data)).convert("L").resize((480, 360)).crop(NAME_BOX)


def teacher_of(video):
    """The teacher's code, or blank when the printed name is not one of the saved ones."""
    try:
        strip = name_strip(get(f"https://i.ytimg.com/vi/{video}/hqdefault.jpg"))
    except OSError:
        return ""
    best, code = 8, ""
    for file in sorted(os.listdir(path("tools", "names"))):
        with Image.open(path("tools", "names", file)) as known:
            difference = ImageStat.Stat(ImageChops.difference(strip, known.convert("L"))).mean[0]
        if difference < best:
            best, code = difference, file.split(".")[0].split("-")[0]
    return code


def order(video):
    """By day, then episode number: two classes of one day are not always uploaded in order."""
    published, _, title = video
    episode = re.search(r"episodes?\s*:?\s*(\d+)", title, re.I)
    return published[:10], int(episode[1]) if episode else 0, published


def main():
    try:
        feed = ElementTree.fromstring(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL}"))
    except (OSError, ElementTree.ParseError) as e:
        print(f"::warning::YouTube did not answer ({e}). The next run tries again.")
        # Report a failure once a day at most, so that the owner hears of a lasting problem.
        sys.exit(datetime.datetime.now(datetime.timezone.utc).hour == 4)
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    videos = [(e.findtext("a:published", "", ns), e.findtext("yt:videoId", "", ns), e.findtext("a:title", "", ns))
              for e in feed.findall("a:entry", ns)]

    with open(path("tools", "seen.txt")) as f:
        seen = set(f.read().split())
    with open(path("new-lessons.csv"), encoding="utf-8") as f:
        lessons = f.read()
    with open(path("index.html"), encoding="utf-8") as f:
        built_in = f.read()
    for _, video, title in sorted(videos, key=order):
        if video in seen or not re.fullmatch(r"[\w-]{11}", video):
            continue
        title = " ".join(title.split())
        if title and video not in lessons and f'"{video}"' not in built_in:
            row = io.StringIO()
            csv.writer(row, lineterminator="\n").writerow(
                [f"https://youtu.be/{video}", title, surah_of(title), teacher_of(video)])
            lessons = lessons.rstrip("\n") + "\n" + row.getvalue()
            print("Added", row.getvalue().strip())
        seen.add(video)
    with open(path("new-lessons.csv"), "w", encoding="utf-8") as f:
        f.write(lessons)
    with open(path("tools", "seen.txt"), "w") as f:
        f.write("\n".join(sorted(seen)) + "\n")


if __name__ == "__main__":
    main()
