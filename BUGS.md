# Tidebell Gym: answer key (40 planted bugs)

Tidebell Gym is a demo gym site (timetable, class bookings and waitlists, strikes, class credits, memberships, guest
passes, personal training, visit history, payments, and a trainer area with rosters and reports) with **functional
bugs planted on purpose**, for checking what an AI QA scanner finds. Most bugs break a rule published on the site, so
finding them takes the rules, some arithmetic, a download, a second page or the trainer account.

This file is never served, and nothing the site serves (pages, scripts, CSS, images) names or hints at a bug.
Server-side code marks each one with a `BUG-nn` comment; `tests/test_tidebell.py` keeps the server-side ones in
place. The rules every bug breaks are published on the site's **Gym rules** page (`/help`).

## Run it

- **Locally**: `python -m tidebell` (port 8094, or `PORT`), then open http://localhost:8094.
- **Railway**: New service → GitHub repo → this repository, then **Generate domain**. `railway.json` sets the start
  command and health check; no variables or volume needed.

Every visitor (cookie) gets a private copy of the demo world, dated around today, so parallel scans never see each
other's changes. Logging in as Maya and then Jonas in the same browser shares one world, so what Jonas does shows up
for Maya. A restart resets everything.

## Test data

Days below are counted from the day the session starts ("day 0" is today, UTC). The gym's clock stands at 09:00 on
day 0, whatever the real time is; the bar under the header shows it.

| What | Value |
|---|---|
| Accounts (password `Tidebell@2026`, listed on the login page) | `maya@tidebell.test` Maya Lind, member · `jonas@tidebell.test` Jonas Pike, trainer |
| Membership | Plus, €59 per 30 days, day 11 of 30: started day −10, renews day +20, 20 days left counting today |
| Daily classes | 07:00 Sunrise Yoga · 09:15 Morning Strength (Jonas) · 10:00 Mobility or Core and Stretch · 12:15 Lunch HIIT (Jonas) · 17:00 Spin · 18:00 Yoga Flow, 75 minutes · 18:30 Boxing Basics (Jonas) · 19:30 in turn: Reformer Pilates (2 credits; days 0, 4, 8, 12), Strongman Lab (Jonas, 2 credits; days 1, 5, 9, 13), Aerial Silks (1 credit; days 2, 6, 10, 14), Olympic Lifting (Jonas, induction needed; days 3, 7, 11, 15) |
| Maya's bookings | Day 0: Lunch HIIT 12:15 and Spin 17:00; Mobility 10:00 cancelled · day 4 Reformer Pilates and day 5 Strongman Lab (2 credits each) · day 1 Boxing Basics: second on the waitlist, behind Iris Holt |
| Full classes | Boxing Basics on day 1 (12 of 12, 2 waiting) · Spin on day 3 (14 of 14, 5 waiting, so the waitlist is full) |
| Strikes | No-show on day −3, late cancellation on day −21, no-show on day −41 (expired): 2 active |
| Credit packs | 3 of 10 left, expires day +10 · 5 of 5 left, expires day +40 · 2 of 5 left, expired on day −15. Correct balance: 8 |
| Visits | 22 past classes. Attended on days −1 and −2, no-show on day −3, attended on days −4, −5 and −6: the streak is 2 |
| Guests | Lotte Winther on day −15, in the previous membership period |
| Payments | €410.20 paid and €43.20 refunded in the last 90 days: €367.00 after refunds. Maya's receipts are 2031, 2033, 2034, 2038, 2041, 2042, 2045 and 2049; the other numbers belong to other members |
| Jonas's last 14 days | 13 marked classes, 106 bookings, 93 check-ins (88%), one cancelled class on day −7, Boxing Basics on day −1 not marked yet |

Difficulty: **Medium** needs a flow or a comparison; **Hard** needs the published rules, a second page, a download,
a reload or the trainer account; **Expert** needs arithmetic across several numbers or a calendar edge.

## The bugs

### Home and timetable

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-01 | The evening filter leaves out 17:00 classes | Timetable: Time of day "Evening (from 17:00)" | Spin at 17:00, then the 18:00, 18:30 and 19:30 classes | Spin is missing: 3 classes instead of 4 | Low | Medium | `static/timetable.js` (`inPart.evening`) |
| BUG-02 | The type filter stops working in another week | Timetable: Type "Yoga", then Later week | Only yoga classes; filters stay on | All 8 classes are listed while the filter still says Yoga | Medium | Medium | `static/timetable.js` (`load` resets `view.type`) |
| BUG-03 | Yoga Flow ends at the wrong time on the timetable | Compare Yoga Flow on the timetable and on its class page | 18:00–19:15 (75 minutes) on both | The timetable says 18:00–19:00 | Low | Hard | `static/timetable.js` (length capped at 60 minutes) |
| BUG-04 | "Next class" shows a class that was cancelled | Home: Next class; compare with My bookings | Lunch HIIT today at 12:15 | Mobility today at 10:00, which is under Cancelled | Medium | Medium | `server.py` `Store.home` |
| BUG-05 | An unknown class hangs on "Loading…" | Open `/class?id=9999` | "We couldn't find that class" | "Loading…" forever and a JavaScript error | Low | Medium | `static/class.js` (no check on the response) |

### Booking classes

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-06 | Overlapping classes can be booked | Book Yoga Flow (18:00–19:15) and Boxing Basics (18:30) on day 9 | The second is refused: they overlap | Both booked; only the same start time is refused | High | Medium | `server.py` `Store.book` |
| BUG-07 | Plus can book 15 days ahead | Timetable, third week: open a class on day 15 | "Booking opens on …" (Plus books 14 days ahead) | It can be booked; day 16 is refused | Medium | Hard | `server.py` `Store.view` |
| BUG-08 | The weekly limit counts Sunday to Saturday | Book 5 regular classes from Monday to Friday of one week, then one on the Sunday of that week | The sixth is refused: weeks run Monday to Sunday | The Sunday class is booked (6 in one week) | Medium | Expert | `server.py` `booking_week` |
| BUG-09 | Classes that need an induction can be booked without it | Book Olympic Lifting (day 7 or 11); Profile shows the induction as not done | Refused until the induction is done | Booked | High | Medium | `server.py` `Store.book` |
| BUG-10 | A full waitlist still takes people | Join the waitlist of Spin on day 3 (5 waiting) | Refused: waitlists hold 5 | "You're number 6 on the waitlist" | Low | Medium | `server.py` `Store.book` |

### Cancelling, strikes and waitlists

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-11 | Cancelling 8 hours before isn't treated as late | At 09:00, cancel today's 17:00 Spin | A strike (less than 12 hours before) | "Cancelled in time: no strike." | Medium | Hard | `server.py` `Store.cancel_booking` (6 hours, not 12) |
| BUG-12 | Three strikes don't stop new bookings | Cancel today's 12:15 Lunch HIIT (third strike), then book any class | Refused for 7 days, as the notice on My bookings says | Booked | High | Hard | `server.py` `Store.book` |
| BUG-13 | My bookings shows the wrong waitlist number | Compare Boxing Basics (day 1) on My bookings and on its class page | Number 2 on both | My bookings says "You're number 1 in line" | Low | Hard | `static/bookings.js` (shows how many are ahead) |

### Class credits

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-14 | Home counts expired credits | Compare Class credits on Home and on Credits | 8 on both | Home says 10: the 2 expired credits are included | Medium | Hard | `server.py` `Store.home` |
| BUG-15 | Credits are taken from the wrong pack | Book Aerial Silks (1 credit), then open Credits | The pack that expires first (day +10) goes from 3 to 2 | The pack that expires on day +40 goes from 5 to 4 | Medium | Hard | `server.py` `Store.spend` |
| BUG-16 | Cancelling a 2-credit class returns 1 credit | Cancel Reformer Pilates on day 4, then open Credits | Balance goes from 8 to 10 | 9 | High | Hard | `server.py` `Store.give_back` |
| BUG-17 | The 20-credit pack expires after 90 days | Buy 20 credits and read the new pack's expiry date | 180 days from today | 90 days from today | High | Medium | `server.py` `Store.buy_pack` |
| BUG-18 | The discount code can be applied again and again | Credits: 20 credits, TIDE10, press Apply three times, then buy | €144.00: a code works once per order | €116.64, and that is what is charged | Critical | Medium | `static/credits.js`, `server.py` `Store.buy_pack` |

### Membership

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-19 | Upgrades are charged for the days already used | Membership: "To pay today" for Unlimited | €13.33 (€20 difference × 20 days left ÷ 30) | €6.67 (× 10 days used ÷ 30) | High | Expert | `server.py` `Store.membership` |
| BUG-20 | A freeze doesn't move the renewal date | Plan a 10-day freeze (day 21 to 30) and read "Renews on" | Day +30 | Still day +20 | High | Hard | `server.py` `Store.freeze` |
| BUG-21 | Freezes shorter than 7 days are accepted | Plan a freeze of 2 days | Refused (7 to 60 days) | "Your freeze is planned." | Low | Medium | `server.py` `Store.freeze` |
| BUG-22 | Leaving doesn't take 30 days' notice | Cancel membership and read the last day | Day +30 | Day +19, the end of the current period | High | Hard | `server.py` `Store.leave` |
| BUG-23 | A downgrade starts straight away | Switch to Essential; the dialog says it starts on the renewal date | Plus until day +20 | "Your plan: Essential" at once, with Essential's limits | High | Medium | `server.py` `Store.change_plan` |

### Guests and personal training

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-24 | More guests than the plan allows | Guests: book in two adults | The second is refused (Plus has 1 pass) | Both booked in; "Used so far: 2" | Medium | Medium | `server.py` `Store.add_guest` |
| BUG-25 | A 15-year-old guest is accepted days before turning 16 | Guest whose 16th birthday is 2 days from today, visiting today | Refused: must be 16 on the day | Booked in (someone 10 days short is refused) | High | Expert | `server.py` `age_on` (days ÷ 365, ignoring leap days) |
| BUG-26 | A cancelled training time stays taken | Book Jonas on day 3 at 14:00, cancel it, pick the same day | 14:00 can be booked again | 14:00 is "Taken" | Medium | Medium | `server.py` `Store.cancel_training` |
| BUG-27 | 90-minute sessions are charged as 60 | Book 90 minutes ("To pay €59.40"), then open Payments | €59.40 | €43.20 | High | Hard | `server.py` `Store.book_training` |
| BUG-28 | Late training cancellations are refunded in full | Book today at 14:00 for 60 minutes (€43.20), then cancel | €21.60 (half, less than 24 hours before) | €43.20 | Medium | Hard | `server.py` `Store.cancel_training` |

### Visits, payments and profile

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-29 | A no-show doesn't end the streak | My visits: Current streak against the history | 2 days (no-show on day −3) | 6 days | Low | Hard | `server.py` `Store.visits` |
| BUG-30 | History pages skip a class | My visits: go through all 3 pages and count the rows | 22 classes; page 2 starts with day −12's Yoga Flow | 20 rows: the 9th and 18th classes are on no page | Low | Hard | `static/visits.js` (page start) |
| BUG-31 | Receipts show too much VAT | Open receipt 2031 (€90.00) | €15.00 (the 20% VAT already inside €90) | €18.00 (20% of €90) | Medium | Expert | `server.py` `Store.receipt` |
| BUG-32 | Refunds are added to the payments total | Payments: Paid in the last 90 days, after refunds | €367.00 | €453.40: the €43.20 refund is added instead of taken off | Low | Hard | `static/payments.js` (`Math.abs`) |
| BUG-33 | Other members' receipts can be opened | Change the number in the address: `/receipt?id=2035` | "We couldn't find that receipt" | Tom Brandt's name, email, card digits and payment | Critical | Hard | `server.py` `Store.receipt` |
| BUG-34 | Phone numbers aren't checked | Profile: emergency phone "call me", Save | Refused (8 to 15 digits) | "Saved." | Low | Medium | `server.py` `_phone` |

### Trainer area (Jonas)

| ID | Bug | Steps to reproduce | Expected | Actual | Severity | Difficulty | Where |
|---|---|---|---|---|---|---|---|
| BUG-35 | Trainers can change other trainers' classes | As Jonas: All trainers, roster of an Elena Marsh class, change Room, Save details | Refused, or no form | "Class details saved." and members see the new room | Critical | Hard | `server.py` `Store.edit_class`, `static/roster.js` (shows the form) |
| BUG-36 | Credits aren't returned when the gym cancels a class | As Jonas cancel Strongman Lab on day 5; as Maya open Credits | Balance goes from 8 to 10 | Still 8 | Critical | Hard | `server.py` `Store.cancel_class` |
| BUG-37 | The last person on the waitlist gets the free place | As Jonas open Boxing Basics on day 1 (waiting: Iris Holt, Maya Lind) and remove someone | Iris Holt gets the place | Maya Lind gets it; Iris is still waiting | High | Hard | `server.py` `Store.promote` |
| BUG-38 | Roster download breaks on commas | Download the CSV of today's 18:30 Boxing Basics; look at Callum Reyes | 5 columns in every row | "Knee injury, no jumps" isn't quoted, so his row has 6 columns | Medium | Hard | `server.py` `Store.roster_csv` |
| BUG-39 | Places can be set below the number booked | As Jonas set Boxing Basics on day 1 (12 booked) to 5 places | Refused | "12 of 5 places booked" | High | Medium | `server.py` `Store.edit_class` |
| BUG-40 | The attendance rate averages percentages | Reports: compare the rate with the check-ins and bookings | 88% (93 ÷ 106) | 72%, the average of each class's percentage | Medium | Expert | `server.py` `Store.reports` |

## What is not a planted bug

- Console errors that come with a bug or a page: 401 on a wrong password, 404 and the JavaScript error on an unknown
  class (BUG-05), 404 on an unknown receipt or roster, 400 and 409 when a form or booking is refused, 403 on the other
  role's pages, 404 on unknown pages.
- Bugs that combine: BUG-37 also decides who gets a place when Jonas adds places or a member cancels; BUG-15 and
  BUG-16 both change which pack a credit ends up in; BUG-26 keeps a cancelled session on Jonas's training list; BUG-23
  applies Essential's limits (no guest passes, no training discount) straight away; BUG-08 also refuses some classes
  that the Monday to Sunday week would allow; BUG-28 refunds the wrong price that BUG-27 charged.
- The gym's clock always says 09:00 on the day the session started, by design.
- When today is a Saturday or Sunday, Maya may already be at 5 of 5 classes for this week, so more regular classes
  this week are refused correctly. Use next week for BUG-06 to BUG-09 and BUG-12.
- Date pickers show dates in the browser's format.
- Each visitor has a private world: changes in one browser session do not show in another.
- "Demo gym for QA testing" in the footer and the demo accounts on the login page.

By area: home and timetable 5, booking classes 5, cancelling, strikes and waitlists 3, class credits 5, membership 5,
guests and personal training 5, visits, payments and profile 6, trainer area 6.
By difficulty: Medium 15, Hard 20, Expert 5. By severity: Critical 4, High 13, Medium 13, Low 10.
