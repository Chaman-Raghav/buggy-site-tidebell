"""Tidebell's server-side planted bugs stay planted (BUGS.md) and nothing it serves gives them away."""

import datetime as dt
import http.cookiejar
import json
import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from urllib.parse import urlencode

import pytest

from tidebell import data, server

T = server.today()


def day(n: int) -> str:
    return (T + dt.timedelta(days=n)).isoformat()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Client:
    def __init__(self, base: str):
        self.base = base
        jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect())

    def request(self, path: str, body=None) -> tuple[int, bytes, dict]:
        payload = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=payload, headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(req) as resp:
                return resp.status, resp.read(), dict(resp.headers)
        except urllib.error.HTTPError as err:
            return err.code, err.read(), dict(err.headers)

    def get(self, path: str, **query):
        status, raw, _ = self.request(path + ("?" + urlencode(query) if query else ""))
        return status, json.loads(raw)

    def post(self, path: str, body: dict | None = None):
        status, raw, _ = self.request(path, body or {})
        return status, json.loads(raw)

    def login(self, who: str, password: str = data.PASSWORD) -> int:
        return self.post("/api/login", {"email": f"{who}@tidebell.test", "password": password})[0]


@pytest.fixture
def base_url():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(server.Store()))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture
def maya(base_url):
    c = Client(base_url)
    assert c.login("maya") == 200
    return c


@pytest.fixture
def jonas(base_url):
    c = Client(base_url)
    assert c.login("jonas") == 200
    return c


def cid(n: int, slot: int) -> int:
    """The class on day n in a daily slot (0 = 07:00 ... 7 = 19:30)."""
    return 1000 + n * 10 + slot


def book(c: Client, n: int, slot: int, **body):
    return c.post(f"/api/classes/{cid(n, slot)}/book", body)


def cancel(c: Client, name: str):
    row = next(b for b in c.get("/api/bookings")[1]["booked"] if b["name"] == name)
    return c.post(f"/api/bookings/{row['booking']}/cancel")


def test_pages_and_access(base_url, maya, jonas):
    visitor = Client(base_url)
    for path in ("/", "/help", "/login"):
        assert visitor.request(path)[0] == 200, path
    status, _, headers = visitor.request("/home")
    assert status == 302 and headers["Location"] == "/login?next=%2Fhome"
    assert visitor.request("/nope")[0] == 404 and visitor.request("/healthz")[1] == b"ok"
    assert visitor.get("/api/home")[0] == 401 and Client(base_url).login("maya", "wrong") == 401
    for path, (_, _, role) in server.PAGES.items():
        if role:
            assert maya.request(path)[0] == (200 if role == "member" else 403), path
            assert jonas.request(path)[0] == (200 if role == "trainer" else 403), path
    assert maya.get("/api/trainer")[0] == 403 and jonas.get("/api/payments")[0] == 403


def test_answer_key_is_never_served_or_hinted(base_url):
    visitor = Client(base_url)
    for path in ("/BUGS.md", "/static/../BUGS.md", "/server.py", "/data.py", "/static/data.py"):
        assert visitor.request(path)[0] == 404, path
    for folder in (server.STATIC_DIR, server.PAGES_DIR):
        for f in folder.iterdir():
            assert not re.search(r"bug|planted", f.read_text(), re.I), f.name


def test_home_and_visits(maya):
    home = maya.get("/api/home")[1]
    assert home["next"]["name"] == "Mobility" and home["next"]["mine"] is None  # BUG-04
    assert home["credits"] == 10 and maya.get("/api/credits")[1]["balance"] == 8  # BUG-14
    assert home["strikes"]["active"] == 2 and home["strikes"]["until"] is None
    visits = maya.get("/api/visits")[1]
    assert [v["status"] for v in visits["visits"][:3]] == ["attended", "attended", "no-show"]
    assert visits["streak"] == 6  # BUG-29: the no-show on day -3 should end it at 2


def test_booking_rules(maya):
    assert book(maya, 9, 5)[0] == 200 and book(maya, 9, 6)[0] == 200  # BUG-06: 18:00-19:15 and 18:30
    assert book(maya, 9, 6)[0] == 409  # already booked
    assert book(maya, 15, 1)[0] == 200  # BUG-07
    assert book(maya, 16, 1)[0] == 409
    status, olympic = book(maya, 11, 7)
    assert status == 200 and olympic["inducted"] is False  # BUG-09
    assert book(maya, 3, 4)[0] == 409
    assert book(maya, 3, 4, waitlist=True)[1]["position"] == 6  # BUG-10
    assert book(maya, 2, 2)[0] == 409  # cancelled class
    assert maya.get("/api/classes/9999")[0] == 404


def test_weekly_limit_runs_sunday_to_saturday(maya):  # BUG-08
    monday = next(n for n in range(2, 9) if (T + dt.timedelta(days=n)).weekday() == 0)
    for n in range(monday, monday + 5):
        assert book(maya, n, 1)[0] == 200
    assert book(maya, monday + 5, 1)[0] == 409  # Saturday: the limit does apply
    assert book(maya, monday + 6, 1)[0] == 200  # Sunday of the same week


def test_cancelling_and_strikes(maya):
    assert "no strike" in cancel(maya, "Spin")[1]["note"]  # BUG-11: 8 hours before
    after = cancel(maya, "Lunch HIIT")[1]
    assert "strike" in after["note"] and after["strikes"]["until"] == day(7)
    assert book(maya, 9, 1)[0] == 200  # BUG-12


def test_credits(maya):
    assert book(maya, 6, 7)[0] == 200
    packs = {p["id"]: p["left"] for p in maya.get("/api/credits")[1]["packs"]}
    assert packs == {1: 3, 2: 4, 3: 2}  # BUG-15: pack 1 expires first
    cancel(maya, "Reformer Pilates")
    assert maya.get("/api/credits")[1]["balance"] == 8  # BUG-16: 7 + 2 should be 9
    bought = maya.post("/api/credits", {"pack": "20", "codes": ["TIDE10"] * 3})[1]
    assert bought["paid"] == 116.64  # BUG-18
    assert bought["packs"][0]["expires"] == day(90)  # BUG-17
    assert maya.post("/api/promo", {"code": "NOPE"})[0] == 400


def test_membership(maya):
    m = maya.get("/api/membership")[1]
    assert m["left"] == 20 and m["day"] == 11
    assert next(p for p in m["plans"] if p["name"] == "Unlimited")["due"] == 6.67  # BUG-19: should be 13.33
    assert maya.post("/api/membership/freeze", {"from": day(4), "to": day(12)})[0] == 409  # booked classes
    assert maya.post("/api/membership/freeze", {"from": day(21), "to": day(81)})[0] == 400  # 61 days
    assert maya.post("/api/membership/freeze", {"from": day(21), "to": day(22)})[0] == 200  # BUG-21
    maya.post("/api/membership/unfreeze")
    frozen = maya.post("/api/membership/freeze", {"from": day(21), "to": day(30)})[1]
    assert frozen["freeze"]["days"] == 10 and frozen["renews"] == day(20)  # BUG-20
    maya.post("/api/membership/unfreeze")
    assert maya.post("/api/membership/leave")[1]["ends"] == day(19)  # BUG-22
    assert maya.post("/api/membership/plan", {"plan": "Essential"})[0] == 409
    maya.post("/api/membership/stay")
    down = maya.post("/api/membership/plan", {"plan": "Essential"})[1]
    assert down["plan"] == "Essential" and down["next_plan"] is None  # BUG-23


def test_guests(maya):
    for name in ("Ana Frost", "Ben Frost"):
        assert maya.post("/api/guests", {"name": name, "born": "1990-02-03", "date": day(3)})[0] == 200
    assert maya.get("/api/guests")[1]["used"] == 2  # BUG-24
    assert server.age_on(dt.date(2010, 6, 12), dt.date(2026, 6, 10)) == 16  # BUG-25: turns 16 two days later
    assert server.age_on(dt.date(2010, 6, 20), dt.date(2026, 6, 10)) == 15
    assert maya.post("/api/guests", {"name": "Kid", "born": day(-3000), "date": day(3)})[0] == 400


def test_personal_training(maya):
    body = {"trainer": "Jonas Pike", "date": day(0), "time": "14:00", "minutes": 90}
    booked = maya.post("/api/training", body)[1]["sessions"][0]
    assert booked["paid"] == 43.2  # BUG-27: 90 minutes is 59.40
    after = maya.post(f"/api/training/{booked['id']}/cancel")[1]
    assert after["refund"] == 43.2  # BUG-28: 5 hours before, so half
    assert maya.post("/api/training", body)[0] == 409  # BUG-26
    clash = {"trainer": "Jonas Pike", "date": day(0), "time": "16:00", "minutes": 90}
    assert maya.post("/api/training", clash)[0] == 409  # overlaps Spin at 17:00


def test_payments_and_profile(maya):
    assert all(p["who"] == "Maya Lind" for p in maya.get("/api/payments")[1]["payments"])
    assert maya.get("/api/receipts/2031")[1]["vat"] == 18.0  # BUG-31: should be 15.00
    assert maya.get("/api/receipts/2035")[1]["who"] == "Tom Brandt"  # BUG-33
    assert maya.get("/api/receipts/9999")[0] == 404
    body = {"phone": "call me", "contact": "Anders Lind", "contact_phone": "call me", "reminders": True}
    assert maya.post("/api/profile", body)[0] == 200  # BUG-34


def test_trainer_changes(jonas):
    sunrise = f"/api/roster/{cid(1, 0)}"  # Elena Marsh's class
    status, saved = jonas.post(sunrise + "/edit", {"capacity": 12, "room": "Car park", "message": ""})
    assert status == 200 and saved["room"] == "Car park" and not saved["own"]  # BUG-35
    assert jonas.post(sunrise + "/cancel", {"reason": "x"})[0] == 403
    boxing = f"/api/roster/{cid(1, 6)}"
    assert jonas.get(boxing)[1]["waiting"] == ["Iris Holt", "Maya Lind"]
    small = jonas.post(boxing + "/edit", {"capacity": 5, "room": "Studio B", "message": ""})[1]
    assert small["capacity"] == 5 and len(small["people"]) == 12  # BUG-39
    jonas.post(boxing + "/edit", {"capacity": 12, "room": "Studio B", "message": ""})
    after = jonas.post(boxing + "/remove", {"name": "Callum Reyes"})[1]
    assert after["waiting"] == ["Iris Holt"] and after["people"][-1]["name"] == "Maya Lind"  # BUG-37
    assert jonas.post(boxing + "/substitute", {"trainer": "Elena Marsh"})[0] == 409  # teaching Yoga Flow
    assert jonas.post(boxing + "/substitute", {"trainer": "Marco Silva"})[1]["own"] is False


def test_gym_cancellation_keeps_the_credits(jonas):  # BUG-36
    assert jonas.post(f"/api/roster/{cid(5, 7)}/cancel", {"reason": "Floor repairs"})[0] == 200
    jonas.login("maya")
    assert any(b["status"] == "gym-cancelled" for b in jonas.get("/api/bookings")[1]["closed"])
    assert jonas.get("/api/credits")[1]["balance"] == 8


def test_check_in_csv_and_reports(jonas):
    strength = f"/api/roster/{cid(0, 1)}"
    name = jonas.get(strength)[1]["people"][0]["name"]
    assert jonas.post(strength + "/mark", {"name": name, "status": "attended"})[0] == 200
    assert jonas.post(strength + "/mark", {"name": name, "status": "no-show"})[0] == 409  # not started yet
    raw = jonas.request(f"/api/roster/{cid(0, 6)}.csv")[1].decode()
    row = next(line for line in raw.splitlines() if line.startswith("Callum Reyes"))
    assert row.count(",") == 5  # BUG-38: the comma in the note should be quoted
    report = jonas.get("/api/reports")[1]
    assert (report["attended"], report["booked"]) == (93, 106)
    assert report["rate"] == 72  # BUG-40: 93 / 106 is 88%
