(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.home = async function () {
    const r = await F.api('/api/home');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your page.', 'error');
    const h = r.data;
    const m = h.membership;
    $('#hm-hello').textContent = `Hello, ${h.name}`;
    $('#hm-upcoming').textContent = h.upcoming;
    $('#hm-week').textContent = h.weekly ? `${h.week} of ${h.weekly}` : h.week;
    $('#hm-credits').textContent = h.credits;
    $('#hm-strikes').textContent = `${h.strikes.active} of ${h.strikes.max}`;
    $('#hm-block').hidden = !h.strikes.until;
    if (h.strikes.until) $('#hm-block').textContent = `You have ${h.strikes.active} strikes, so new bookings are paused until ${F.date(h.strikes.until)}.`;
    $('#hm-next').innerHTML = h.next
      ? `<p><strong>${esc(h.next.name)}</strong><br>${F.day(h.next.date)}, ${h.next.time} to ${h.next.end}<br><span class="muted">${esc(h.next.room)} · ${esc(h.next.trainer)}</span></p><p><a href="/class?id=${h.next.id}">See class</a></p>`
      : '<p class="muted">Nothing booked yet.</p>';
    $('#hm-plan').innerHTML = F.facts([['Plan', m.plan], ['Price', `${F.eur(m.price)} every 30 days`], m.ends ? ['Last day', F.date(m.ends)] : ['Renews on', F.date(m.renews)]]);
  };
})();
