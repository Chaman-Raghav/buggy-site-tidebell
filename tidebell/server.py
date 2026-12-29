"""Tidebell Gym: a demo gym site with planted functional bugs, for checking what an AI QA scanner finds.

The bugs are listed in BUGS.md (the answer key), which is never served. Comments marking a planted bug (BUG-nn)
only appear in server-side code; the pages and scripts the scanner reads carry none.

Each visitor (cookie) gets a private copy of the demo world, kept in memory, so parallel scans never see each
other's changes. Logging in as the member or the trainer in the same browser shares that world.
"""

import datetime as dt
import hmac
import html
import json
import os
import re
import secrets
import threading
from collections import OrderedDict
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit

from . import data
from .data import MEMBER

HERE = Path(__file__).resolve().parent
PAGES_DIR = HERE / "pages"
STATIC_DIR = HERE / "static"
STATIC_TYPES = {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'"
    ),
}
MAX_BODY = 1024 * 1024
MAX_SESSIONS = 400

# path -> (page, title, who may open it)
PAGES = {
    "/": ("landing", "Welcome", None),
    "/login": ("login", "Log in", None),
    "/help": ("help", "Gym rules", None),
    "/home": ("home", "Home", "member"),
    "/timetable": ("timetable", "Timetable", "member"),
    "/class": ("class", "Class", "member"),
    "/bookings": ("bookings", "My bookings", "member"),
    "/credits": ("credits", "Class credits", "member"),
    "/training": ("training", "Personal training", "member"),
    "/guests": ("guests", "Guest passes", "member"),
    "/visits": ("visits", "My visits", "member"),
    "/membership": ("membership", "Membership", "member"),
    "/payments": ("payments", "Payments", "member"),
    "/receipt": ("receipt", "Receipt", "member"),
    "/profile": ("profile", "Profile", "member"),
    "/trainer": ("trainer", "Classes", "trainer"),
    "/roster": ("roster", "Roster", "trainer"),
    "/reports": ("reports", "Reports", "trainer"),
}


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


def _text(body: dict, key: str, limit: int = 200) -> str:
    value = body.get(key, "")
    return value.strip()[:limit] if isinstance(value, str) else ""


def _date(value, message: str) -> dt.date:
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        raise ApiError(400, message) from None


def _phone(value: str) -> bool:
    return bool(value)  # BUG-34: anything goes; phone numbers should have 8 to 15 digits


def money(x: float) -> float:
    return round(x + (1e-9 if x >= 0 else -1e-9), 2)


def nice(iso: str) -> str:
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.day} {d:%b %Y}"


def when(date: str, time: str) -> dt.datetime:
    return dt.datetime.fromisoformat(f"{date}T{time}")


def span(c: dict) -> tuple[dt.datetime, dt.datetime]:
    start = when(c["date"], c["time"])
    return start, start + dt.timedelta(minutes=c["minutes"])


def clash(a: tuple, b: tuple) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def booking_week(day: dt.date) -> tuple[int, int]:
    """The week a class counts towards for the weekly limit."""
    return (day + dt.timedelta(days=1)).isocalendar()[:2]  # BUG-08: weeks run Sunday to Saturday, not Monday to Sunday


def age_on(born: dt.date, day: dt.date) -> int:
    return (day - born).days // 365  # BUG-25: leap days make people a few days "older" than they are


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.sessions: OrderedDict[str, dict] = OrderedDict()

    def session(self, sid: str | None) -> tuple[str, dict]:
        if sid and sid in self.sessions:
            self.sessions.move_to_end(sid)
            return sid, self.sessions[sid]
        sid = secrets.token_urlsafe(24)
        self.sessions[sid] = {"world": None, "user": None}
        while len(self.sessions) > MAX_SESSIONS:
            self.sessions.popitem(last=False)
        return sid, self.sessions[sid]

    @staticmethod
    def world(sess: dict) -> dict:
        if sess["world"] is None:
            sess["world"] = data.world(today())
        return sess["world"]

    def user(self, sess: dict) -> dict | None:
        if sess["user"] is None:
            return None
        return next((u for u in self.world(sess)["users"] if u["id"] == sess["user"]), None)

    def signed_in(self, sess: dict, role: str = "member") -> dict:
        user = self.user(sess)
        if not user:
            raise ApiError(401, "Please log in.")
        if user["role"] != role:
            raise ApiError(403, "That is for " + ("members." if role == "member" else "trainers."))
        return self.world(sess)

    def me(self, sess: dict) -> dict:
        user = self.user(sess)
        out = {"today": self.world(sess)["today"], "now": data.NOW}
        return out | {"user": {k: user[k] for k in ("id", "name", "email", "role")} if user else None}

    def login(self, sess: dict, body: dict) -> dict:
        w = self.world(sess)
        email = _text(body, "email").lower()
        u = next((u for u in w["users"] if u["email"] == email), None)
        password = body.get("password")
        if not (u and isinstance(password, str)) or not hmac.compare_digest(
            u["hash"], data.password_hash(password, bytes.fromhex(u["salt"]))
        ):
            raise ApiError(401, "Incorrect email or password.")
        sess["user"] = u["id"]
        return self.me(sess)

    # shared helpers

    @staticmethod
    def day(w: dict) -> dt.date:
        return dt.date.fromisoformat(w["today"])

    @staticmethod
    def now(w: dict) -> dt.datetime:
        return when(w["today"], data.NOW)

    @staticmethod
    def find_class(w: dict, cid: int) -> dict:
        c = w["classes"].get(cid)
        if not c:
            raise ApiError(404, "We couldn't find that class.")
        return c

    @staticmethod
    def mine(w: dict, cid: int) -> dict | None:
        """Maya's live booking or waitlist place in a class."""
        return next((b for b in w["bookings"] if b["class"] == cid and b["status"] in ("booked", "waitlist")), None)

    def upcoming(self, w: dict, status: str = "booked") -> list[tuple[dict, dict]]:
        now = self.now(w)
        out = [(b, w["classes"][b["class"]]) for b in w["bookings"] if b["status"] == status]
        return sorted(((b, c) for b, c in out if span(c)[0] > now), key=lambda x: (x[1]["date"], x[1]["time"]))

    @staticmethod
    def pay(w: dict, item: str, amount: float):
        w["payments"].append(
            {
                "id": max(p["id"] for p in w["payments"]) + 1,
                "date": w["today"],
                "item": item,
                "amount": money(amount),
                "who": MEMBER,
                "email": "maya@tidebell.test",
                "card": "•••• 4471",
            }
        )
        return w["payments"][-1]

    def view(self, w: dict, c: dict) -> dict:
        """A class as members see it."""
        keys = "id date time name type minutes room trainer capacity credits induction about message cancelled".split()
        start, end = span(c)
        b = self.mine(w, c["id"])
        window = data.PLANS[w["membership"]["plan"]]["window"]
        ahead = (start.date() - self.day(w)).days
        # BUG-07: one day too many; a class 15 days away can be booked on a 14-day plan
        opens = None if ahead <= window + 1 else (start.date() - dt.timedelta(days=window)).isoformat()
        return {k: c[k] for k in keys} | {
            "end": f"{end:%H:%M}",
            "taken": len(c["going"]),
            "free": max(0, c["capacity"] - len(c["going"])),
            "waiting": len(c["waiting"]),
            "mine": b["status"] if b else None,
            "position": c["waiting"].index(MEMBER) + 1 if MEMBER in c["waiting"] else None,
            "opens": opens,
            "started": start <= self.now(w),
        }

    def strikes(self, w: dict) -> dict:
        now = self.day(w)
        rows = [
            s | {"active": (now - dt.date.fromisoformat(s["date"])).days <= data.STRIKE_DAYS}
            for s in sorted(w["strikes"], key=lambda s: s["date"], reverse=True)
        ]
        active = [s for s in rows if s["active"]]
        until = None
        if len(active) >= data.STRIKES_MAX:
            until = dt.date.fromisoformat(active[0]["date"]) + dt.timedelta(days=data.BLOCK_DAYS)
        return {
            "rows": rows,
            "active": len(active),
            "max": data.STRIKES_MAX,
            "until": until.isoformat() if until and until > now else None,
        }

    @staticmethod
    def balance(w: dict) -> int:
        return sum(p["left"] for p in w["packs"] if p["expires"] >= w["today"])

    @staticmethod
    def spend(w: dict, credits: int) -> dict[str, int]:
        """Take credits from the member's packs; returns how many came from each."""
        # BUG-15: takes them from the pack that expires last, not first
        live = sorted((p for p in w["packs"] if p["expires"] >= w["today"]), key=lambda p: p["expires"], reverse=True)
        used = {}
        for p in live:
            n = min(p["left"], credits)
            if n:
                p["left"] -= n
                credits -= n
                used[str(p["id"])] = n
        return used

    @staticmethod
    def give_back(w: dict, b: dict):
        for pid in b["packs"]:
            pack = next(p for p in w["packs"] if str(p["id"]) == pid)
            pack["left"] += 1  # BUG-16: one credit comes back even when the class cost two

    def in_week(self, w: dict, day: dt.date, week) -> int:
        """Classes that count towards the weekly limit in the week of that day."""
        n = 0
        for b in w["bookings"]:
            c = w["classes"][b["class"]]
            if b["status"] in ("booked", "attended", "no-show", "late") and not c["credits"]:
                n += week(dt.date.fromisoformat(c["date"])) == week(day)
        return n

    def check_day(self, w: dict, day: dt.date):
        m = w["membership"]
        f = m["freeze"]
        if f and f["from"] <= day.isoformat() <= f["to"]:
            raise ApiError(409, "Your membership is frozen on that day.")
        if m["ends"] and day.isoformat() > m["ends"]:
            raise ApiError(409, "Your membership ends before that day.")

    def promote(self, w: dict, c: dict):
        """Fill free places from the waitlist."""
        while c["waiting"] and len(c["going"]) < c["capacity"] and not c["cancelled"]:
            name = c["waiting"].pop()  # BUG-37: the last person to join gets the place, not the first
            if name == MEMBER:
                b = self.mine(w, c["id"])
                if c["credits"] and self.balance(w) < c["credits"]:
                    b["status"] = "cancelled"
                    continue
                b["status"] = "booked"
                if c["credits"]:
                    b["packs"] = self.spend(w, c["credits"])
            c["going"].append(name)

    # home and timetable

    def home(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        m = w["membership"]
        now = self.now(w)
        # BUG-04: classes she has cancelled are still candidates for "Next class"
        coming = [w["classes"][b["class"]] for b in w["bookings"] if b["status"] in ("booked", "cancelled")]
        coming = sorted((c for c in coming if span(c)[0] > now), key=lambda c: (c["date"], c["time"]))
        return {
            "name": self.user(sess)["name"].split()[0],
            "next": self.view(w, coming[0]) if coming else None,
            "upcoming": len(self.upcoming(w)),
            "credits": sum(p["left"] for p in w["packs"]),  # BUG-14: counts credits that have expired
            "week": self.in_week(w, self.day(w), lambda d: d.isocalendar()[:2]),
            "weekly": data.PLANS[m["plan"]]["weekly"],
            "strikes": self.strikes(w),
            "membership": self.membership(sess),
        }

    def timetable(self, sess: dict, week: str) -> dict:
        w = self.signed_in(sess)
        if week not in ("", "0", "1", "2"):
            raise ApiError(404, "The timetable covers the next three weeks.")
        first = int(week or 0) * 7
        days = [(self.day(w) + dt.timedelta(days=first + i)).isoformat() for i in range(7)]
        rows = [self.view(w, c) for c in w["classes"].values() if c["date"] in days]
        return {
            "week": int(week or 0),
            "days": days,
            "classes": sorted(rows, key=lambda c: (c["date"], c["time"])),
            "trainers": data.TRAINERS,
        }

    def class_page(self, sess: dict, cid: int) -> dict:
        w = self.signed_in(sess)
        c = self.find_class(w, cid)
        b = self.mine(w, cid)
        free_until = span(c)[0] - dt.timedelta(hours=data.LATE_HOURS)
        return self.view(w, c) | {
            "booking": b["id"] if b else None,
            "free_until": free_until.isoformat(),
            "now": self.now(w).isoformat(),
            "balance": self.balance(w),
            "inducted": not c["induction"] or w["profile"]["inductions"][c["induction"]],
        }

    def book(self, sess: dict, cid: int, body: dict) -> dict:
        w = self.signed_in(sess)
        c = self.find_class(w, cid)
        slot = span(c)
        day = slot[0].date()
        plan = data.PLANS[w["membership"]["plan"]]
        if c["cancelled"]:
            raise ApiError(409, "This class has been cancelled.")
        if slot[0] <= self.now(w):
            raise ApiError(409, "This class has already started.")
        if self.mine(w, cid):
            raise ApiError(409, "You already have a place or a waitlist spot in this class.")
        self.check_day(w, day)
        if self.view(w, c)["opens"]:
            raise ApiError(409, f"Booking for this class opens on {nice(self.view(w, c)['opens'])}.")
        # BUG-12: three strikes in 30 days should stop new bookings for 7 days
        # BUG-09: classes that need an induction can be booked without it
        for _, other in self.upcoming(w):
            if other["date"] == c["date"] and other["time"] == c["time"]:  # BUG-06: only the same start time clashes
                raise ApiError(409, f"That overlaps with {other['name']} at {other['time']}.")
        for s in w["sessions"]:
            if s["status"] == "booked" and clash(slot, span(s)):
                raise ApiError(409, f"That overlaps with your training session at {s['time']}.")
        if c["credits"]:
            if self.balance(w) < c["credits"]:
                raise ApiError(409, "You don't have enough credits for this class.")
        elif plan["weekly"] and self.in_week(w, day, booking_week) >= plan["weekly"]:
            raise ApiError(409, f"You've reached your {plan['weekly']} classes for that week.")
        full = len(c["going"]) >= c["capacity"]
        if full and not body.get("waitlist"):
            raise ApiError(409, "This class is full. You can join the waitlist.")
        b = {"id": w["next_id"], "class": cid, "status": "waitlist" if full else "booked", "booked": w["today"],
             "credits": c["credits"], "packs": {}}  # fmt: skip
        if full:
            c["waiting"].append(MEMBER)  # BUG-10: waitlists should stop at 5 people
        else:
            c["going"].append(MEMBER)
            if c["credits"]:
                b["packs"] = self.spend(w, c["credits"])
        w["next_id"] += 1
        w["bookings"].append(b)
        return self.class_page(sess, cid)

    def bookings(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        first = w["today"]

        def row(b: dict, c: dict) -> dict:
            start = span(c)[0]
            return self.view(w, c) | {
                "booking": b["id"],
                "status": b["status"],
                "free_until": (start - dt.timedelta(hours=data.LATE_HOURS)).isoformat(),
                "ahead": c["waiting"].index(MEMBER) if MEMBER in c["waiting"] else 0,
            }

        closed = [
            row(b, w["classes"][b["class"]])
            for b in w["bookings"]
            if b["status"] in ("cancelled", "late", "gym-cancelled") and w["classes"][b["class"]]["date"] >= first
        ]
        return {
            "booked": [row(b, c) for b, c in self.upcoming(w)],
            "waitlist": [row(b, c) for b, c in self.upcoming(w, "waitlist")],
            "closed": sorted(closed, key=lambda r: (r["date"], r["time"])),
            "strikes": self.strikes(w),
            "now": self.now(w).isoformat(),
        }

    def cancel_booking(self, sess: dict, bid: int) -> dict:
        w = self.signed_in(sess)
        b = next((b for b in w["bookings"] if b["id"] == bid), None)
        if not b:
            raise ApiError(404, "We couldn't find that booking.")
        c = w["classes"][b["class"]]
        if b["status"] == "waitlist":
            c["waiting"].remove(MEMBER)
            w["bookings"].remove(b)
            return self.bookings(sess) | {"note": "You've left the waitlist."}
        start = span(c)[0]
        if b["status"] != "booked" or start <= self.now(w):
            raise ApiError(409, "That booking can't be cancelled any more.")
        hours = (start - self.now(w)).total_seconds() / 3600
        c["going"].remove(MEMBER)
        if hours < 6:  # BUG-11: a cancellation is late from 12 hours before the class, not 6
            b["status"] = "late"
            w["strikes"].append({"date": w["today"], "reason": "Late cancellation", "class": c["name"]})
            note = "Cancelled late, so you've got a strike."
        else:
            b["status"] = "cancelled"
            self.give_back(w, b)
            note = "Cancelled in time: no strike." + (" Your credits are back." if b["credits"] else "")
        self.promote(w, c)
        return self.bookings(sess) | {"note": note}

    # credits

    def credits(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        packs = [p | {"expired": p["expires"] < w["today"]} for p in w["packs"]]
        return {
            "balance": self.balance(w),
            "packs": sorted(packs, key=lambda p: p["expires"], reverse=True),
            "shop": [{"id": k} | v for k, v in data.PACKS.items()],
        }

    def promo(self, sess: dict, body: dict) -> dict:
        self.signed_in(sess)
        if _text(body, "code", 20).upper() != data.PROMO:
            raise ApiError(400, "That code isn't valid.")
        return {"code": data.PROMO, "rate": data.PROMO_RATE}

    def buy_pack(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess)
        pack = data.PACKS.get(str(body.get("pack")))
        if not pack:
            raise ApiError(400, "Choose a pack.")
        price = pack["price"]
        codes = body.get("codes") if isinstance(body.get("codes"), list) else []
        for code in codes[:10]:
            if code == data.PROMO:
                price = money(price * (1 - data.PROMO_RATE))  # BUG-18: every repeat takes another 10% off
        days = 60 if pack["credits"] == 5 else 90  # BUG-17: the 20-credit pack should last 180 days
        w["packs"].append(
            {
                "id": w["next_id"],
                "size": pack["credits"],
                "bought": w["today"],
                "expires": (self.day(w) + dt.timedelta(days=days)).isoformat(),
                "left": pack["credits"],
            }
        )
        w["next_id"] += 1
        paid = self.pay(w, f"{pack['credits']} class credits", price)
        return self.credits(sess) | {"paid": paid["amount"], "receipt": paid["id"]}

    # membership

    def membership(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        m = w["membership"]
        renews = dt.date.fromisoformat(m["renews"])
        left = (renews - self.day(w)).days
        price = data.PLANS[m["plan"]]["price"]
        plans = []
        for name, p in data.PLANS.items():
            due = None
            if p["price"] > price:
                used = data.PERIOD_DAYS - left
                due = money((p["price"] - price) * used / data.PERIOD_DAYS)  # BUG-19: should charge for the days left
            plans.append({"name": name, "due": due} | p)
        return m | {"price": price, "left": left, "day": data.PERIOD_DAYS - left + 1, "plans": plans}

    def change_plan(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess)
        m = w["membership"]
        name = _text(body, "plan")
        plan = next((p for p in self.membership(sess)["plans"] if p["name"] == name), None)
        if not plan or name == m["plan"]:
            raise ApiError(400, "Choose a different plan.")
        if m["ends"]:
            raise ApiError(409, "Your membership is ending. Keep it first, then change plan.")
        if plan["due"] is not None:
            self.pay(w, f"Upgrade from {m['plan']} to {name}", plan["due"])
        m["plan"] = name  # BUG-23: a cheaper plan should wait in next_plan until the renewal date
        return self.membership(sess)

    def freeze(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess)
        m = w["membership"]
        start = _date(body.get("from"), "Choose the first day of the freeze.")
        end = _date(body.get("to"), "Choose the last day of the freeze.")
        if m["freeze"]:
            raise ApiError(409, "You already have a freeze planned.")
        if m["ends"]:
            raise ApiError(409, "Your membership is ending, so it can't be frozen.")
        if start <= self.day(w):
            raise ApiError(400, "A freeze can start tomorrow at the earliest.")
        if end < start:
            raise ApiError(400, "The last day can't be before the first day.")
        length = (end - start).days + 1
        if length > data.FREEZE_MAX:  # BUG-21: freezes shorter than 7 days are accepted
            raise ApiError(400, "A freeze can last 60 days at most.")
        held = [c for _, c in self.upcoming(w) + self.upcoming(w, "waitlist")]
        held += [s for s in w["sessions"] if s["status"] == "booked"]
        if any(start.isoformat() <= c["date"] <= end.isoformat() for c in held):
            raise ApiError(409, "You have bookings in those dates. Cancel them first.")
        m["freeze"] = {"from": start.isoformat(), "to": end.isoformat(), "days": length}
        # BUG-20: the renewal date should move later by the length of the freeze
        return self.membership(sess)

    def unfreeze(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        w["membership"]["freeze"] = None
        return self.membership(sess)

    def leave(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        m = w["membership"]
        if m["ends"]:
            raise ApiError(409, "You've already given notice.")
        # BUG-22: ends with the current period, not 30 days after notice is given
        m["ends"] = (dt.date.fromisoformat(m["renews"]) - dt.timedelta(days=1)).isoformat()
        return self.membership(sess)

    def stay(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        w["membership"]["ends"] = None
        return self.membership(sess)

    # guests

    def guests(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        m = w["membership"]
        used = sum(1 for g in w["guests"] if m["started"] <= g["date"] < m["renews"])
        return {
            "guests": sorted(w["guests"], key=lambda g: (g["date"], g["id"]), reverse=True),
            "used": used,
            "allowed": data.PLANS[m["plan"]]["guests"],
            "plan": m["plan"],
            "renews": m["renews"],
            "today": w["today"],
        }

    def add_guest(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess)
        name = _text(body, "name", 60)
        if not name:
            raise ApiError(400, "Enter your guest's name.")
        born = _date(body.get("born"), "Enter your guest's date of birth.")
        visit = _date(body.get("date"), "Choose the day of the visit.")
        now = self.day(w)
        if born >= now:
            raise ApiError(400, "Check the date of birth.")
        if not now <= visit <= now + dt.timedelta(days=14):
            raise ApiError(400, "Guests can be booked in from today up to 14 days ahead.")
        if age_on(born, visit) < data.GUEST_AGE:
            raise ApiError(400, "Guests must be 16 or older on the day they visit.")
        if not data.PLANS[w["membership"]["plan"]]["guests"]:
            raise ApiError(409, "Your plan doesn't include guest passes.")
        # BUG-24: the number of passes in the plan is not enforced
        w["guests"].append({"id": w["next_id"], "name": name, "born": born.isoformat(), "date": visit.isoformat()})
        w["next_id"] += 1
        return self.guests(sess)

    def cancel_guest(self, sess: dict, gid: int) -> dict:
        w = self.signed_in(sess)
        g = next((g for g in w["guests"] if g["id"] == gid), None)
        if not g or g["date"] < w["today"]:
            raise ApiError(404, "We couldn't find that visit.")
        w["guests"].remove(g)
        return self.guests(sess)

    # personal training

    def training(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        now = self.now(w)
        rate = data.PLANS[w["membership"]["plan"]]["pt"]
        slots = []
        for n in range(data.PT_WINDOW + 1):
            day = (self.day(w) + dt.timedelta(days=n)).isoformat()
            for trainer, times in data.PT_TIMES.items():
                for time in times:
                    if when(day, time) > now:
                        free = f"{trainer}|{day}|{time}" not in w["pt_taken"]
                        slots.append({"trainer": trainer, "date": day, "time": time, "free": free})
        return {
            "slots": slots,
            "sessions": sorted(w["sessions"], key=lambda s: (s["date"], s["time"])),
            "prices": {str(k): v for k, v in data.PT_PRICES.items()},
            "discount": rate,
            "plan": w["membership"]["plan"],
            "today": w["today"],
            "last": (self.day(w) + dt.timedelta(days=data.PT_WINDOW)).isoformat(),
        }

    def book_training(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess)
        trainer, time = _text(body, "trainer"), _text(body, "time")
        day = _date(body.get("date"), "Choose a day.").isoformat()
        minutes = body.get("minutes")
        slot = next(
            (s for s in self.training(sess)["slots"] if (s["trainer"], s["date"], s["time"]) == (trainer, day, time)),
            None,
        )
        if not slot or minutes not in (60, 90):
            raise ApiError(400, "Choose a time.")
        if not slot["free"]:
            raise ApiError(409, "That time has been taken.")
        self.check_day(w, dt.date.fromisoformat(day))
        s = {"id": w["next_id"], "trainer": trainer, "date": day, "time": time, "minutes": minutes, "status": "booked"}
        for _, c in self.upcoming(w):
            if clash(span(s), span(c)):
                raise ApiError(409, f"That overlaps with {c['name']} at {c['time']}.")
        for other in w["sessions"]:
            if other["status"] == "booked" and clash(span(s), span(other)):
                raise ApiError(409, f"That overlaps with your training session at {other['time']}.")
        rate = data.PLANS[w["membership"]["plan"]]["pt"]
        price = data.PT_PRICES[60] * (1 - rate)  # BUG-27: 90-minute sessions are charged as 60
        w["next_id"] += 1
        w["pt_taken"][f"{trainer}|{day}|{time}"] = MEMBER
        s["paid"] = self.pay(w, f"Personal training with {trainer}, {minutes} minutes", price)["amount"]
        w["sessions"].append(s)
        return self.training(sess)

    def cancel_training(self, sess: dict, sid: int) -> dict:
        w = self.signed_in(sess)
        s = next((s for s in w["sessions"] if s["id"] == sid), None)
        if not s or s["status"] != "booked":
            raise ApiError(404, "We couldn't find that session.")
        s["status"] = "cancelled"
        # BUG-26: the slot stays taken; nobody can book it again
        refund = s["paid"]  # BUG-28: less than 24 hours before, only half should come back
        self.pay(w, f"Refund: personal training with {s['trainer']}", -refund)
        return self.training(sess) | {"refund": refund}

    # visits, payments, profile

    def visits(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        rows = []
        for b in w["bookings"]:
            c = w["classes"][b["class"]]
            if c["date"] < w["today"] and b["status"] in ("attended", "no-show", "late"):
                rows.append({k: c[k] for k in ("date", "time", "name", "trainer", "minutes")} | {"status": b["status"]})
        rows.sort(key=lambda r: (r["date"], r["time"]), reverse=True)
        days = {r["date"] for r in rows if r["status"] != "late"}  # BUG-29: no-shows keep the streak going
        streak, day = 0, self.day(w) - dt.timedelta(days=1)
        while day.isoformat() in days:
            streak += 1
            day -= dt.timedelta(days=1)
        return {
            "visits": rows,
            "streak": streak,
            "attended": sum(r["status"] == "attended" for r in rows),
            "missed": sum(r["status"] == "no-show" for r in rows),
        }

    def payments(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        rows = [p for p in w["payments"] if p["who"] == MEMBER]
        return {"payments": sorted(rows, key=lambda p: p["id"], reverse=True)}

    def receipt(self, sess: dict, pid: int) -> dict:
        w = self.signed_in(sess)
        p = next((p for p in w["payments"] if p["id"] == pid), None)  # BUG-33: other members' receipts open too
        if not p:
            raise ApiError(404, "We couldn't find that receipt.")
        return p | {"vat": money(p["amount"] * data.VAT)}  # BUG-31: 20% of the total, not the VAT inside it

    def profile(self, sess: dict) -> dict:
        w = self.signed_in(sess)
        user = self.user(sess)
        return w["profile"] | {"name": user["name"], "email": user["email"], "since": w["membership"]["since"]}

    def save_profile(self, sess: dict, body: dict) -> dict:
        w = self.signed_in(sess)
        phone, contact, contact_phone = (_text(body, k, 60) for k in ("phone", "contact", "contact_phone"))
        if not contact:
            raise ApiError(400, "Enter an emergency contact.")
        if not _phone(phone) or not _phone(contact_phone):
            raise ApiError(400, "Enter a phone number.")
        w["profile"].update(
            phone=phone,
            contact=contact,
            contact_phone=contact_phone,
            reminders=bool(body.get("reminders")),
            news=bool(body.get("news")),
        )
        return self.profile(sess)

    # trainers

    def trainer(self, sess: dict) -> dict:
        w = self.signed_in(sess, "trainer")
        me = self.user(sess)["name"]
        first = (self.day(w) - dt.timedelta(days=2)).isoformat()
        last = (self.day(w) + dt.timedelta(days=7)).isoformat()
        rows = [
            {k: c[k] for k in ("id", "date", "time", "name", "room", "trainer", "capacity", "cancelled")}
            | {"booked": len(c["going"]), "waiting": len(c["waiting"]), "mine": c["trainer"] == me}
            for c in w["classes"].values()
            if first <= c["date"] <= last and (c["trainer"] == me or c["date"] >= w["today"])
        ]
        training = []
        for key, who in w["pt_taken"].items():
            trainer, day, time = key.split("|")
            if trainer == me and day <= last:
                training.append({"date": day, "time": time, "who": who})
        return {
            "name": me,
            "today": w["today"],
            "classes": sorted(rows, key=lambda c: (c["date"], c["time"])),
            "training": sorted(training, key=lambda s: (s["date"], s["time"])),
        }

    def markable(self, w: dict, c: dict) -> bool:
        start = span(c)[0]
        now = self.now(w)
        return start <= now + dt.timedelta(minutes=30) and start.date() >= now.date() - dt.timedelta(days=2)

    def roster(self, sess: dict, cid: int) -> dict:
        w = self.signed_in(sess, "trainer")
        c = self.find_class(w, cid)
        own = c["trainer"] == self.user(sess)["name"]
        start = span(c)[0]
        people = [
            {"name": n, "status": c["marks"].get(n, "booked"), "note": data.NOTES.get(n, "") if own else ""}
            for n in c["going"]
        ]
        keys = "id date time minutes name room trainer capacity credits message cancelled waiting".split()
        return {k: c[k] for k in keys} | {
            "end": f"{span(c)[1]:%H:%M}",
            "people": people,
            "own": own,
            "started": start <= self.now(w),
            "markable": own and not c["cancelled"] and self.markable(w, c),
            "trainers": [t for t in data.TRAINERS if t != c["trainer"]],
        }

    def own_class(self, sess: dict, cid: int) -> tuple[dict, dict]:
        w = self.signed_in(sess, "trainer")
        c = self.find_class(w, cid)
        if c["trainer"] != self.user(sess)["name"]:
            raise ApiError(403, "Only the trainer who teaches this class can do that.")
        if c["cancelled"]:
            raise ApiError(409, "This class is cancelled.")
        return w, c

    def not_started(self, w: dict, c: dict):
        if span(c)[0] <= self.now(w):
            raise ApiError(409, "This class has already started.")

    def edit_class(self, sess: dict, cid: int, body: dict) -> dict:
        w = self.signed_in(sess, "trainer")
        c = self.find_class(w, cid)  # BUG-35: no check that the class is the trainer's own
        if c["cancelled"]:
            raise ApiError(409, "This class is cancelled.")
        self.not_started(w, c)
        places = body.get("capacity")
        if isinstance(places, bool) or not isinstance(places, int) or not 1 <= places <= 30:
            raise ApiError(400, "Places can be 1 to 30.")
        # BUG-39: fewer places than people already booked is accepted
        room = _text(body, "room", 40)
        if not room:
            raise ApiError(400, "Enter a room.")
        c.update(capacity=places, room=room, message=_text(body, "message", 200))
        self.promote(w, c)
        return self.roster(sess, cid)

    def cancel_class(self, sess: dict, cid: int, body: dict) -> dict:
        w, c = self.own_class(sess, cid)
        self.not_started(w, c)
        reason = _text(body, "reason", 200)
        if not reason:
            raise ApiError(400, "Give members a reason.")
        b = self.mine(w, cid)
        if b:
            b["status"] = "gym-cancelled"  # BUG-36: the credits spent on the class never come back
        c.update(cancelled=reason, going=[], waiting=[])
        return self.roster(sess, cid)

    def substitute(self, sess: dict, cid: int, body: dict) -> dict:
        w, c = self.own_class(sess, cid)
        self.not_started(w, c)
        name = _text(body, "trainer")
        if name not in data.TRAINERS or name == c["trainer"]:
            raise ApiError(400, "Choose another trainer.")
        for other in w["classes"].values():
            if other["trainer"] == name and not other["cancelled"] and clash(span(c), span(other)):
                raise ApiError(409, f"{name} is teaching {other['name']} at {other['time']} that day.")
        c["trainer"] = name
        return self.roster(sess, cid)

    def mark(self, sess: dict, cid: int, body: dict) -> dict:
        w, c = self.own_class(sess, cid)
        name, status = _text(body, "name"), body.get("status")
        if name not in c["going"] or status not in ("attended", "no-show", "booked"):
            raise ApiError(400, "Choose someone on the roster.")
        if not self.markable(w, c):
            raise ApiError(409, "Check-in opens 30 minutes before the class and closes 2 days after it.")
        if status == "no-show" and span(c)[0] > self.now(w):
            raise ApiError(409, "You can mark a no-show once the class has started.")
        c["marks"].pop(name, None)
        if status != "booked":
            c["marks"][name] = status
        return self.roster(sess, cid)

    def remove(self, sess: dict, cid: int, body: dict) -> dict:
        w, c = self.own_class(sess, cid)
        self.not_started(w, c)
        name = _text(body, "name")
        if name not in c["going"]:
            raise ApiError(400, "Choose someone on the roster.")
        c["going"].remove(name)
        c["marks"].pop(name, None)
        if name == MEMBER:
            b = self.mine(w, cid)
            b["status"] = "cancelled"
            self.give_back(w, b)
        self.promote(w, c)
        return self.roster(sess, cid)

    def roster_csv(self, sess: dict, cid: int) -> bytes:
        r = self.roster(sess, cid)
        lines = ["Name,Status,Health note,Class,Date"]
        for p in r["people"]:
            lines.append(f"{p['name']},{p['status']},{p['note']},{r['name']},{r['date']}")  # BUG-38: commas not quoted
        return ("\n".join(lines) + "\n").encode()

    def reports(self, sess: dict) -> dict:
        w = self.signed_in(sess, "trainer")
        me = self.user(sess)["name"]
        first = (self.day(w) - dt.timedelta(days=14)).isoformat()
        rows = []
        for c in w["classes"].values():
            if c["trainer"] == me and first <= c["date"] < w["today"]:
                marks = list(c["marks"].values())
                done = bool(marks) and len(marks) == len(c["going"])
                rows.append(
                    {k: c[k] for k in ("id", "date", "time", "name", "cancelled")}
                    | {"booked": len(c["going"]), "attended": marks.count("attended"), "done": done}
                )
        rows.sort(key=lambda r: (r["date"], r["time"]), reverse=True)
        ran = [r for r in rows if r["done"]]
        # BUG-40: averages each class's percentage; the rule is all check-ins divided by all bookings
        rate = sum(r["attended"] / r["booked"] for r in ran) / len(ran) if ran else 0
        return {
            "classes": rows,
            "ran": len(ran),
            "booked": sum(r["booked"] for r in ran),
            "attended": sum(r["attended"] for r in ran),
            "rate": round(rate * 100),
        }


def render(path: str, store: Store, sess: dict, status_page: str | None = None) -> bytes:
    name, title, _ = PAGES[path] if not status_page else (status_page, "Page not found", None)
    if status_page == "403":
        title = "Not for this account"
    user = store.user(sess)
    if not user:
        links = [("/", "landing", "Welcome")]
        account = '<a href="/login" id="login-link">Log in</a>'
    else:
        if user["role"] == "member":
            links = [
                ("/home", "home", "Home"),
                ("/timetable", "timetable", "Timetable"),
                ("/bookings", "bookings", "My bookings"),
                ("/credits", "credits", "Credits"),
                ("/training", "training", "Training"),
                ("/guests", "guests", "Guests"),
                ("/visits", "visits", "Visits"),
                ("/membership", "membership", "Membership"),
                ("/payments", "payments", "Payments"),
            ]
        else:
            links = [("/trainer", "trainer", "Classes"), ("/reports", "reports", "Reports")]
        first = html.escape(user["name"].split()[0])
        account = (
            f'<a href="/profile" class="who">{first}</a>'
            if user["role"] == "member"
            else f'<span class="who">{first}</span>'
        )
        account += '<button type="button" id="logout" class="link">Log out</button>'
    links.append(("/help", "help", "Gym rules"))
    nav = "".join(f'<a href="{h}" data-nav="{k}">{t}</a>' for h, k, t in links)
    script = f'<script src="/static/{name}.js" defer></script>' if (STATIC_DIR / f"{name}.js").exists() else ""
    clock = store.day(store.world(sess))
    out = (PAGES_DIR / "_layout.html").read_text()
    values = {
        "title": html.escape(title),
        "page": name,
        "role": user["role"] if user else "",
        "nav": nav,
        "account": account,
        "clock": f"{clock:%A} {clock.day} {clock:%B}, {data.NOW}",
        "content": (PAGES_DIR / f"{name}.html").read_text(),
        "scripts": script,
    }
    for k, v in values.items():
        out = out.replace("{{" + k + "}}", v)
    return out.encode()


def make_handler(store: Store | None = None):
    store = store or Store()
    static = {f.name: f for f in STATIC_DIR.iterdir() if f.is_file() and f.suffix in STATIC_TYPES}

    class Handler(BaseHTTPRequestHandler):
        server_version = "tidebell"

        def log_message(self, fmt, *args):
            pass

        def _session(self) -> tuple[str, dict, bool]:
            sid = None
            try:
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
                sid = cookie["ti_sid"].value if "ti_sid" in cookie else None
            except CookieError:
                pass
            new_sid, sess = store.session(sid)
            return new_sid, sess, new_sid != sid

        def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in {**SECURITY_HEADERS, **(extra or {})}.items():
                self.send_header(k, v)
            if self._new_sid:
                secure = "; Secure" if self.headers.get("X-Forwarded-Proto") == "https" else ""
                self.send_header("Set-Cookie", f"ti_sid={self._sid}; Path=/; HttpOnly; SameSite=Lax{secure}")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, status: int, payload: dict):
            self._send(status, json.dumps(payload).encode(), "application/json")

        def _body(self) -> dict:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise ApiError(400, "Bad request.") from None
            if length > MAX_BODY:
                raise ApiError(413, "Request too large.")
            raw = self.rfile.read(length) if length > 0 else b""
            try:
                payload = json.loads(raw or b"{}")
            except ValueError:
                raise ApiError(400, "Send JSON.") from None
            if not isinstance(payload, dict):
                raise ApiError(400, "Send a JSON object.")
            return payload

        def do_HEAD(self):
            self._handle("GET")

        def do_GET(self):
            self._handle("GET")

        def do_POST(self):
            self._handle("POST")

        def _handle(self, method: str):
            self._sid, self._new_sid = None, False
            url = urlsplit(self.path)
            path = url.path.rstrip("/") or "/"
            query = parse_qs(url.query)
            try:
                if path == "/healthz":
                    return self._send(200, b"ok", "text/plain")
                if path == "/robots.txt":
                    return self._send(200, b"User-agent: *\nAllow: /\n", "text/plain")
                if path.startswith("/static/") and path[8:] in static:
                    f = static[path[8:]]
                    return self._send(200, f.read_bytes(), STATIC_TYPES[f.suffix])
                with store.lock:
                    self._sid, sess, self._new_sid = self._session()
                    if path.startswith("/api/"):
                        body = self._body() if method == "POST" else {}
                        result = self._api(sess, method, path, body, query)
                        if isinstance(result, bytes):
                            extra = {"Content-Disposition": 'attachment; filename="tidebell.csv"'}
                            return self._send(200, result, "text/csv; charset=utf-8", extra)
                        return self._json(200, result)
                    if method != "GET":
                        return self._send(405, b"Method not allowed", "text/plain", {"Allow": "GET, HEAD"})
                    if path not in PAGES:
                        return self._send(404, render("/", store, sess, "404"), "text/html; charset=utf-8")
                    role = PAGES[path][2]
                    user = store.user(sess)
                    if role and not user:
                        location = "/login?next=" + quote(self.path, safe="")
                        return self._send(302, b"", "text/plain", {"Location": location})
                    if role and user["role"] != role:
                        return self._send(403, render("/", store, sess, "403"), "text/html; charset=utf-8")
                    return self._send(200, render(path, store, sess), "text/html; charset=utf-8")
            except ApiError as err:
                return self._json(err.status, {"ok": False, "error": str(err)})
            except Exception:
                return self._json(500, {"ok": False, "error": "Internal Server Error"})

        def _api(self, sess: dict, method: str, path: str, body: dict, query: dict):
            if method == "GET":
                gets = {
                    "/api/me": lambda: store.me(sess),
                    "/api/home": lambda: store.home(sess),
                    "/api/timetable": lambda: store.timetable(sess, (query.get("week") or [""])[0]),
                    "/api/bookings": lambda: store.bookings(sess),
                    "/api/credits": lambda: store.credits(sess),
                    "/api/membership": lambda: store.membership(sess),
                    "/api/guests": lambda: store.guests(sess),
                    "/api/training": lambda: store.training(sess),
                    "/api/visits": lambda: store.visits(sess),
                    "/api/payments": lambda: store.payments(sess),
                    "/api/profile": lambda: store.profile(sess),
                    "/api/trainer": lambda: store.trainer(sess),
                    "/api/reports": lambda: store.reports(sess),
                }
                if path in gets:
                    return gets[path]()
                routes = (
                    (r"/api/classes/(\d+)", lambda i: store.class_page(sess, int(i))),
                    (r"/api/receipts/(\d+)", lambda i: store.receipt(sess, int(i))),
                    (r"/api/roster/(\d+)", lambda i: store.roster(sess, int(i))),
                    (r"/api/roster/(\d+)\.csv", lambda i: store.roster_csv(sess, int(i))),
                )
            else:
                posts = {
                    "/api/login": lambda: store.login(sess, body),
                    "/api/logout": lambda: sess.update(user=None) or {"ok": True},
                    "/api/credits": lambda: store.buy_pack(sess, body),
                    "/api/promo": lambda: store.promo(sess, body),
                    "/api/membership/plan": lambda: store.change_plan(sess, body),
                    "/api/membership/freeze": lambda: store.freeze(sess, body),
                    "/api/membership/unfreeze": lambda: store.unfreeze(sess),
                    "/api/membership/leave": lambda: store.leave(sess),
                    "/api/membership/stay": lambda: store.stay(sess),
                    "/api/guests": lambda: store.add_guest(sess, body),
                    "/api/training": lambda: store.book_training(sess, body),
                    "/api/profile": lambda: store.save_profile(sess, body),
                }
                if path in posts:
                    return posts[path]()
                routes = (
                    (r"/api/classes/(\d+)/book", lambda i: store.book(sess, int(i), body)),
                    (r"/api/bookings/(\d+)/cancel", lambda i: store.cancel_booking(sess, int(i))),
                    (r"/api/guests/(\d+)/cancel", lambda i: store.cancel_guest(sess, int(i))),
                    (r"/api/training/(\d+)/cancel", lambda i: store.cancel_training(sess, int(i))),
                    (r"/api/roster/(\d+)/edit", lambda i: store.edit_class(sess, int(i), body)),
                    (r"/api/roster/(\d+)/cancel", lambda i: store.cancel_class(sess, int(i), body)),
                    (r"/api/roster/(\d+)/substitute", lambda i: store.substitute(sess, int(i), body)),
                    (r"/api/roster/(\d+)/mark", lambda i: store.mark(sess, int(i), body)),
                    (r"/api/roster/(\d+)/remove", lambda i: store.remove(sess, int(i), body)),
                )
            for pattern, run in routes:
                m = re.fullmatch(pattern, path)
                if m:
                    return run(m.group(1))
            raise ApiError(404, "Not found.")

    return Handler


def serve(env: dict[str, str] | None = None) -> None:
    env = dict(os.environ if env is None else env)
    port = int(env.get("PORT", "8094"))
    httpd = ThreadingHTTPServer(("0.0.0.0", port), make_handler())
    print(f"Tidebell Gym listening on :{port}", flush=True)
    httpd.serve_forever()
