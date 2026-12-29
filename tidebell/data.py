"""Tidebell Gym's demo world: timetable, bookings, credits, membership, payments and rosters, dated from today.

Every visitor gets a fresh copy (see server.Store), so scans never disturb each other. The gym's clock is fixed at
09:00 on the day the visitor arrives, so what can be booked or cancelled never depends on the time of day.
"""

import datetime as dt
import hashlib

PASSWORD = "Tidebell@2026"
SALT = b"tidebell-demo-salt"

MEMBER = "Maya Lind"
TRAINER = "Jonas Pike"
NOW = "09:00"
TIMETABLE_DAYS = 21
PERIOD_DAYS = 30
PLANS = {
    "Essential": {"price": 39.0, "window": 7, "weekly": 3, "guests": 0, "pt": 0.0},
    "Plus": {"price": 59.0, "window": 14, "weekly": 5, "guests": 1, "pt": 0.10},
    "Unlimited": {"price": 79.0, "window": 20, "weekly": None, "guests": 3, "pt": 0.20},
}
PACKS = {
    "5": {"credits": 5, "price": 50.0, "days": 60},
    "10": {"credits": 10, "price": 90.0, "days": 90},
    "20": {"credits": 20, "price": 160.0, "days": 180},
}
PROMO, PROMO_RATE = "TIDE10", 0.10
PT_PRICES = {60: 48.0, 90: 66.0}
PT_TIMES = {TRAINER: ("10:30", "14:00", "16:00"), "Priya Nair": ("11:00", "14:00", "16:00")}
PT_WINDOW = 14
WAITLIST_MAX = 5
LATE_HOURS = 12
STRIKES_MAX, STRIKE_DAYS, BLOCK_DAYS = 3, 30, 7
FREEZE_MIN, FREEZE_MAX = 7, 60
NOTICE_DAYS = 30
GUEST_AGE = 16
VAT = 0.20
TRAINERS = ("Elena Marsh", "Jonas Pike", "Marco Silva", "Priya Nair")

# key -> name, type, minutes, room, trainer, places, credits, induction, description
KINDS = {
    "sunrise": ("Sunrise Yoga", "Yoga", 60, "Studio A", "Elena Marsh", 12, 0, None,
                "A slow, warming start to the day. Mats provided."),
    "strength": ("Morning Strength", "Strength", 45, "Weights floor", "Jonas Pike", 10, 0, None,
                 "Squats, presses and rows in small groups, for every level."),
    "mobility": ("Mobility", "Mobility", 45, "Studio B", "Priya Nair", 14, 0, None,
                 "Loosen hips, shoulders and back with guided drills."),
    "core": ("Core and Stretch", "Mobility", 45, "Studio B", "Priya Nair", 14, 0, None,
             "Half core work, half stretching. Good after a desk day."),
    "hiit": ("Lunch HIIT", "Cardio", 30, "Studio A", "Jonas Pike", 16, 0, None,
             "Thirty quick minutes: work for 40 seconds, rest for 20."),
    "spin": ("Spin", "Cardio", 45, "Cycle room", "Marco Silva", 14, 0, None,
             "Climbs and sprints on the bike, with the lights down."),
    "flow": ("Yoga Flow", "Yoga", 75, "Studio A", "Elena Marsh", 12, 0, None,
             "A longer flowing class that ends with ten quiet minutes."),
    "boxing": ("Boxing Basics", "Boxing", 60, "Studio B", "Jonas Pike", 12, 0, None,
               "Footwork, pads and combinations. Gloves to borrow."),
    "reformer": ("Reformer Pilates", "Signature", 50, "Reformer studio", "Elena Marsh", 8, 2, None,
                 "Small-group Pilates on the reformer machines."),
    "strongman": ("Strongman Lab", "Signature", 60, "Weights floor", "Jonas Pike", 8, 2, None,
                  "Sleds, carries and logs, with coaching for every lift."),
    "aerial": ("Aerial Silks", "Signature", 60, "Studio A", "Priya Nair", 8, 1, None,
               "Climbs and wraps on the silks. No experience needed."),
    "olympic": ("Olympic Lifting", "Strength", 60, "Weights floor", "Jonas Pike", 8, 0, "Olympic lifting",
                "The snatch and the clean and jerk, with a full barbell."),
}  # fmt: skip
EVENING = ("reformer", "strongman", "aerial", "olympic")
SLOTS = (("07:00", "sunrise"), ("09:15", "strength"), ("10:00", "mobility"), ("12:15", "hiit"), ("17:00", "spin"),
         ("18:00", "flow"), ("18:30", "boxing"), ("19:30", "evening"))  # fmt: skip

PEOPLE = (
    "Iris Holt", "Tom Brandt", "Sanne Vroom", "Callum Reyes", "Dita Novak", "Femi Adeyo", "Greta Lunde",
    "Hugo Marchetti", "Ines Carvo", "Joel Tamsin", "Kaya Bergstrom", "Leo Fenwick", "Mina Sorel", "Nils Abbot",
    "Orla Kinsey", "Pavel Dunmore", "Quinn Astley", "Rosa Delmar", "Stig Hallow", "Tara Winslow",
)  # fmt: skip
NOTES = {
    "Iris Holt": "Asthma, keeps an inhaler in the locker",
    "Callum Reyes": "Knee injury, no jumps",
    "Greta Lunde": "Pregnant (second trimester), no lying on her back",
    "Nils Abbot": "Left shoulder, light weights only",
    MEMBER: "Old ankle sprain, tape before jumps",
}

# Maya's past classes: day, class, how it went.
PAST = (
    (-1, "flow", "attended"), (-2, "aerial", "attended"), (-3, "aerial", "no-show"), (-4, "strength", "attended"),
    (-5, "aerial", "attended"), (-6, "mobility", "attended"), (-8, "spin", "attended"), (-10, "strength", "attended"),
    (-12, "flow", "attended"), (-15, "spin", "attended"), (-17, "aerial", "attended"), (-19, "aerial", "attended"),
    (-21, "hiit", "late"), (-24, "aerial", "attended"), (-26, "sunrise", "attended"), (-28, "mobility", "attended"),
    (-31, "spin", "attended"), (-33, "flow", "attended"), (-36, "hiit", "attended"), (-38, "spin", "attended"),
    (-41, "boxing", "no-show"), (-44, "sunrise", "attended"),
)  # fmt: skip
# Jonas's classes in the last 14 days: day -> (booked, attended). Day -7 was cancelled.
TAUGHT = {
    -14: (10, 10), -13: (3, 1), -12: (9, 9), -11: (2, 1), -10: (10, 9), -9: (4, 2), -8: (8, 8), -7: (0, 0),
    -6: (3, 1), -5: (16, 15), -4: (10, 9), -3: (14, 14), -2: (2, 0), -1: (15, 14),
}  # fmt: skip


def password_hash(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 20_000).hex()


DEMO_HASH = password_hash(PASSWORD, SALT)


def start_time(key: str) -> str:
    return next((t for t, k in SLOTS if k == key), "10:00" if key == "core" else "19:30")


def new_class(cid: int, day: dt.date, key: str) -> dict:
    name, kind, minutes, room, trainer, places, credits, induction, text = KINDS[key]
    return {"id": cid, "date": day.isoformat(), "time": start_time(key), "name": name, "type": kind,
            "minutes": minutes, "room": room, "trainer": trainer, "capacity": places, "credits": credits,
            "induction": induction, "about": text, "message": "", "cancelled": "", "going": [], "waiting": [],
            "marks": {}}  # fmt: skip


def crowd(count: int, turn: int) -> list[str]:
    return [PEOPLE[(turn + i) % len(PEOPLE)] for i in range(count)]


def world(today: dt.date) -> dict:
    """A fresh copy of everything one visitor can see and change."""

    def day(n: int) -> str:
        return (today + dt.timedelta(days=n)).isoformat()

    classes: dict[int, dict] = {}
    for n in range(TIMETABLE_DAYS):
        for k, (_, slot) in enumerate(SLOTS):
            key = EVENING[n % 4] if slot == "evening" else "core" if slot == "mobility" and n % 2 else slot
            c = new_class(1000 + n * 10 + k, today + dt.timedelta(days=n), key)
            c["going"] = crowd(2 + (n * 3 + k * 5) % (c["capacity"] - 4), n * 7 + k * 3)
            classes[c["id"]] = c

    bookings: list[dict] = []

    def book(c: dict, status: str, booked: int, taken: dict | None = None):
        bookings.append({"id": len(bookings) + 1, "class": c["id"], "status": status, "booked": day(booked),
                         "credits": c["credits"], "packs": taken or {}})  # fmt: skip

    past_id = 500
    for n, (booked, came) in TAUGHT.items():
        past_id += 1
        c = new_class(past_id, today + dt.timedelta(days=n), "hiit" if n % 2 else "strength")
        if not booked:
            c["cancelled"] = "Burst pipe on the weights floor."
        names = crowd(booked, -n * 5)
        if n in (-4, -10):
            names[0] = MEMBER
        c["going"] = names
        c["marks"] = {name: "attended" if i < came else "no-show" for i, name in enumerate(names)}
        classes[c["id"]] = c
    yesterday = new_class(520, today - dt.timedelta(days=1), "boxing")
    yesterday["going"] = crowd(6, 0)
    classes[520] = yesterday

    for i, (n, key, status) in enumerate(PAST):
        c = next((c for c in classes.values() if c["date"] == day(n) and MEMBER in c["going"]), None)
        if not c:
            c = new_class(600 + i, today + dt.timedelta(days=n), key)
            classes[c["id"]] = c
        book(c, status, n - 5)

    def at(n: int, slot: int) -> dict:
        return classes[1000 + n * 10 + slot]

    book(at(0, 2), "cancelled", -6)
    for n, slot, packs in ((0, 3, {}), (0, 4, {}), (4, 7, {"1": 2}), (5, 7, {"1": 2})):
        at(n, slot)["going"] = crowd(5, slot) + [MEMBER]
        book(at(n, slot), "booked", -3, packs)
    full = at(1, 6)  # Boxing Basics tomorrow: full, with Maya second in line
    full["going"] = crowd(12, 1)
    full["waiting"] = ["Iris Holt", MEMBER]
    book(full, "waitlist", -1)
    busy = at(3, 4)  # Spin on day 3: full, and the waitlist is full too
    busy["going"] = crowd(14, 2)
    busy["waiting"] = crowd(5, 16)
    at(2, 2).update(cancelled="Priya is away that morning.", going=[])

    payments = []
    history = (
        (-80, 90.0, "10 class credits", MEMBER), (-78, 79.0, "Unlimited membership, 30 days", "Orla Kinsey"),
        (-75, 50.0, "5 class credits", MEMBER), (-70, 59.0, "Plus membership, 30 days", MEMBER),
        (-62, 39.0, "Essential membership, 30 days", "Tom Brandt"),
        (-55, 48.0, "Personal training with Jonas Pike, 60 minutes", "Tom Brandt"),
        (-51, 160.0, "20 class credits", "Rosa Delmar"), (-40, 59.0, "Plus membership, 30 days", MEMBER),
        (-37, 50.0, "5 class credits", "Leo Fenwick"), (-32, 39.0, "Essential membership, 30 days", "Tom Brandt"),
        (-30, 43.2, "Personal training with Priya Nair, 60 minutes", MEMBER),
        (-28, -43.2, "Refund: personal training with Priya Nair", MEMBER),
        (-25, 90.0, "10 class credits", "Mina Sorel"), (-23, 79.0, "Unlimited membership, 30 days", "Hugo Marchetti"),
        (-20, 50.0, "5 class credits", MEMBER), (-14, 79.0, "Unlimited membership, 30 days", "Orla Kinsey"),
        (-12, 160.0, "20 class credits", "Kaya Bergstrom"), (-11, 48.0, "Personal training with Jonas Pike, 60 minutes",
                                                              "Leo Fenwick"),
        (-10, 59.0, "Plus membership, 30 days", MEMBER),
    )  # fmt: skip
    for i, (n, amount, item, who) in enumerate(history):
        payments.append({"id": 2031 + i, "date": day(n), "item": item, "amount": amount, "who": who,
                         "email": f"{who.split()[0].lower()}.{who.split()[1].lower()}@tidebell.test"
                         if who != MEMBER else "maya@tidebell.test",
                         "card": f"•••• {4471 if who == MEMBER else 5100 + i * 37}"})  # fmt: skip

    taken = {}
    for t, (trainer, times) in enumerate(PT_TIMES.items()):
        for n in range(PT_WINDOW + 1):
            for i, time in enumerate(times):
                if (n * 3 + i + t) % 4 == 3:
                    taken[f"{trainer}|{day(n)}|{time}"] = PEOPLE[(n * 5 + i + t) % len(PEOPLE)]
    return {
        "today": today.isoformat(),
        "users": [
            {"id": 1, "name": MEMBER, "email": "maya@tidebell.test", "role": "member", "salt": SALT.hex(),
             "hash": DEMO_HASH},
            {"id": 2, "name": TRAINER, "email": "jonas@tidebell.test", "role": "trainer", "salt": SALT.hex(),
             "hash": DEMO_HASH},
        ],
        "classes": classes,
        "bookings": bookings,
        "strikes": [
            {"date": day(-3), "reason": "No-show", "class": "Aerial Silks"},
            {"date": day(-21), "reason": "Late cancellation", "class": "Lunch HIIT"},
            {"date": day(-41), "reason": "No-show", "class": "Boxing Basics"},
        ],
        "packs": [
            {"id": 1, "size": 10, "bought": day(-80), "expires": day(10), "left": 3},
            {"id": 2, "size": 5, "bought": day(-20), "expires": day(40), "left": 5},
            {"id": 3, "size": 5, "bought": day(-75), "expires": day(-15), "left": 2},
        ],
        "membership": {"plan": "Plus", "since": day(-250), "started": day(-10), "renews": day(20), "next_plan": None,
                       "freeze": None, "ends": None},
        "guests": [{"id": 1, "name": "Lotte Winther", "born": "1994-05-17", "date": day(-15)}],
        "pt_taken": taken,
        "sessions": [],
        "payments": payments,
        "profile": {"phone": "+44 20 7946 0181", "contact": "Anders Lind", "contact_phone": "+44 20 7946 0182",
                    "reminders": True, "news": False, "inductions": {"Weights floor": True, "Olympic lifting": False}},
        "next_id": 3000,
    }  # fmt: skip
