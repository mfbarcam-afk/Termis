# Understands phrases such as "remind me tomorrow at 9 to call mum"
# Dates are worked out by the code, not by the AI, so nothing gets made up
import re
from datetime import date, datetime, timedelta
from sheet import DAYS

EXAMPLE = "Example: remind me tomorrow at 9 to call mum"
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
PART_OF_DAY = r"(morning|afternoon|evening|night)"


# Something is missing (when or what): the assistant will ask you for it
class Missing(ValueError):
    pass


# Lower case and plain apostrophes, without changing the length of the text
def clean(text):
    return text.lower().replace("’", "'")


UNITS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
TEENS = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
         "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
        "eighty": 80, "ninety": 90}
_units, _teens, _tens = ("|".join(d) for d in (UNITS, TEENS, TENS))
_below_100 = rf"(?:(?:{_tens})(?:[ -](?:{_units}))?|{_teens}|{_units})"

# "thirty-five", "one hundred and twenty", "six"
NUMBER = re.compile(rf"\b(?:(?:a|{_units}) hundred(?:(?: and)? {_below_100})?|{_below_100})\b")
BEFORE = re.compile(r"(?:\bat|\bin|\bon the|\bhalf past|\bquarter past|\bquarter to|\bpaid|\bspent|\bgot"
                    r"|\breceived|\bearned|\bwas|\bwere) $|€ ?$")
AFTER = re.compile(r"^ ?€|^ (?:euros?|quid|minutes?|mins?|hours?|days?|weeks?|o'clock|am|pm"
                   rf"|(?:of )?(?:{'|'.join(MONTHS)}))\b")


def value_of(words):
    total = 0
    for word in re.split(r"[ -]", words):
        if word == "hundred":
            total = (total or 1) * 100
        else:
            total += UNITS.get(word) or TEENS.get(word) or TENS.get(word) or 0
    return total


# Turns written numbers into digits, only when they are times, dates or money
def figures(text):
    plain = clean(text)
    for r in reversed(list(NUMBER.finditer(plain))):
        before, after = plain[:r.start()], plain[r.end():]
        alone = not before.strip() and not after.strip(" .!")
        if r[0] == "one":  # "one of them" is not a 1
            valid = re.search(r"\b(?:at|half past|quarter past|quarter to) $", before) or AFTER.search(after)
        else:
            valid = alone or BEFORE.search(before) or AFTER.search(after)
        if valid:
            text = text[:r.start()] + str(value_of(r[0])) + text[r.end():]
    return text


class Phrase:
    def __init__(self, text):
        self.text = text
        self.plain = clean(text)

    # Looks for a pattern and, if found, removes it from the phrase
    def take(self, pattern):
        r = re.search(pattern, self.plain)
        if r:
            a, b = r.span()
            self.text = self.text[:a] + " " + self.text[b:]
            self.plain = self.plain[:a] + " " + self.plain[b:]
        return r


def count(word):
    return 1 if word in ("a", "an", "one") else int(word)


def make_date(year, month, day):
    try:
        return date(year, month, day)
    except ValueError:
        raise ValueError("That date doesn't exist.")


# A day and month without a year means the next one that comes
def upcoming(today, month, day, year):
    result = make_date(int(year or today.year), month, day)
    if result < today and not year:
        result = make_date(today.year + 1, month, day)
    return result


# Reads the time: (hour, minutes, part of day, am/pm, "half past"..., leading zero)
def take_time(f):
    r = f.take(r"\bat (noon|midday|midnight)\b")
    if r:
        return (0 if r[1] == "midnight" else 12), 0, None, "24h", None, False
    r = f.take(r"\bat (?:(half past|quarter past|quarter to) )?(\d{1,2})(?:[:.h](\d{2}))?"
               r"(?: ?(a\.?m\.?|p\.?m\.?)(?![a-z]))?(?: o'clock)?"
               rf"(?: (?:in the|at) {PART_OF_DAY})?(?![\w:/])")
    if r:
        return int(r[2]), int(r[3] or 0), r[5], r[4], r[1], r[2].startswith("0")
    r = f.take(r"(?<![\w:/.])(\d{1,2})(?:[:.](\d{2}))? ?(am|pm)(?![a-z])")
    if r:
        return int(r[1]), int(r[2] or 0), None, r[3], None, False
    return None, 0, None, None, None, False


def take_date(f, today):
    r = f.take(r"\bin (\d{1,3}|a|an|one) (days?|weeks?)\b")
    if r:
        return today + timedelta(days=count(r[1]) * (7 if r[2].startswith("week") else 1)), None
    if f.take(r"\b(?:the )?day after tomorrow\b"):
        return today + timedelta(days=2), None
    r = f.take(r"\b(?:on )?(?:the )?(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b")  # day/month
    if r:
        return upcoming(today, int(r[2]), int(r[1]), r[3]), None
    months = "|".join(MONTHS)
    r = f.take(rf"\b(?:on )?(?:the )?(\d{{1,2}})(?:st|nd|rd|th)?(?: of)? ({months})(?:,? (\d{{4}}))?\b")
    if r:
        return upcoming(today, MONTHS.index(r[2]) + 1, int(r[1]), r[3]), None
    r = f.take(rf"\b(?:on )?({months}) (?:the )?(\d{{1,2}})(?:st|nd|rd|th)?(?![\w:/])(?:,? (\d{{4}}))?")
    if r:
        return upcoming(today, MONTHS.index(r[1]) + 1, int(r[2]), r[3]), None
    r = f.take(r"\b(?:on )?the (\d{1,2})(?:st|nd|rd|th)\b")
    if r:
        # "on the 5th": the next 5th that exists
        for jump in range(62):
            if (today + timedelta(days=jump)).day == int(r[1]):
                return today + timedelta(days=jump), None
        raise ValueError("That date doesn't exist.")
    days = [d.lower() for d in DAYS]
    r = f.take(rf"\b(?:(?:on|next|this) )?({'|'.join(days)})(?: {PART_OF_DAY})?\b")
    if r:
        return today + timedelta(days=(days.index(r[1]) - today.weekday()) % 7 or 7), r[2]
    r = f.take(r"\bthis (morning|afternoon|evening)\b")
    if r:
        return today, r[1]
    if f.take(r"\btonight\b"):
        return today, "night"
    r = f.take(rf"\btoday(?: {PART_OF_DAY})?\b")
    if r:
        return today, r[1]
    r = f.take(rf"\btomorrow(?: {PART_OF_DAY})?\b")
    if r:
        return today + timedelta(days=1), r[1]
    return None, None


# Returns (date, time, text, moment) or raises ValueError with a message for you
def understand(rest, now):
    f = Phrase(figures(rest))
    today = now.date()
    day = hour = moment = None

    # "in 20 minutes", "in 2 hours", "in half an hour"
    r = f.take(r"\bin (half an hour|a quarter of an hour|(\d{1,3}|a|an|one) (minutes?|mins?|hours?))\b")
    if r:
        if r[1] == "half an hour":
            jump = timedelta(minutes=30)
        elif r[1] == "a quarter of an hour":
            jump = timedelta(minutes=15)
        elif r[3].startswith("h"):
            jump = timedelta(hours=count(r[2]))
        else:
            jump = timedelta(minutes=count(r[2]))
        moment = (now + jump + timedelta(seconds=59)).replace(second=0, microsecond=0)
        day, hour = moment.date(), moment.strftime("%H:%M")
    else:
        h, m, part, ampm, offset, leading_zero = take_time(f)
        if h is not None and (h > 23 or m > 59 or (ampm not in (None, "24h") and not 1 <= h <= 12)):
            raise ValueError("That time doesn't exist.")

        day, day_part = take_date(f, today)
        part = part or day_part
        r = f.take(rf"\b(?:in the|at) {PART_OF_DAY}\b")
        if r:
            part = part or r[1]

        if h is not None:
            if ampm == "24h":
                pass
            elif ampm:
                h = h % 12 + (12 if ampm.startswith("p") else 0)
            elif part in ("afternoon", "evening", "night") and h < 12:
                h += 12
            elif part == "night" and h == 12:
                h = 0
            elif part is None and not leading_zero and 1 <= h <= 6:
                h += 12  # "at 5" means 17:00
            back = 0
            if offset == "half past":
                m = 30
            elif offset == "quarter past":
                m = 15
            elif offset == "quarter to":
                back = 15
            clock = datetime(2000, 1, 1, h, m) - timedelta(minutes=back)
            hour = clock.strftime("%H:%M")
            if day is None:
                day = today
                if datetime.combine(today, clock.time()) <= now:
                    day = today + timedelta(days=1)
            moment = datetime.combine(day, clock.time())

    if day is None:
        raise Missing("When? " + EXAMPLE)
    if day < today or (moment and moment <= now):
        raise ValueError("That moment has already passed.")

    text = " ".join(f.text.split()).strip(" ,.;:")
    text = re.sub(r"^(?:(?:to|that|about|of)\b[ ,]*)+", "", text, flags=re.I)
    text = re.sub(r"(?:\s*\b(?:on|at|in|by))+$", "", text, flags=re.I).strip(" ,.;:")
    if not text:
        raise Missing("What should I remind you about? " + EXAMPLE)
    return day, hour, text, moment
