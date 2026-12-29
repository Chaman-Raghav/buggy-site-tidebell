(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.bookings = async function () {
    let data;

    const main = (b, extra) => `<div class="main"><p><strong><a href="/class?id=${b.id}">${esc(b.name)}</a></strong>${b.credits ? ` <span class="pill">${F.plural(b.credits, 'credit')}</span>` : ''}</p>
        <p class="muted small">${F.day(b.date)}, ${b.time} to ${b.end} · ${esc(b.room)} · ${esc(b.trainer)}</p>${extra ? `<p class="small">${extra}</p>` : ''}</div>`;

    function draw() {
      $('#bk-booked').innerHTML = data.booked.map((b) => `<li>${main(b, b.free_until > data.now ? `Cancel by ${F.moment(b.free_until)} to avoid a strike` : 'Cancelling now is a late cancellation')}
          <button type="button" class="btn btn-small btn-ghost" data-cancel="${b.booking}">Cancel</button></li>`).join('') || '<li class="muted">No classes booked.</li>';
      $('#bk-waitlist').innerHTML = data.waitlist.map((b) => `<li>${main(b, `You're number ${b.ahead} in line`)}
          <button type="button" class="btn btn-small btn-ghost" data-leave="${b.booking}">Leave waitlist</button></li>`).join('') || '<li class="muted">You\'re not on a waitlist.</li>';
      $('#bk-closed').innerHTML = data.closed.map((b) => `<li>${main(b, b.status === 'gym-cancelled' ? esc(b.cancelled) : '')}${F.status(b.status)}</li>`).join('') || '<li class="muted">Nothing cancelled.</li>';
      const s = data.strikes;
      $('#bk-strikes').textContent = `${s.active} of ${s.max} in the last 30 days.`;
      $('#bk-strike-rows').innerHTML = s.rows.map((x) => `<li><div class="main"><p><strong>${esc(x.reason)}</strong></p><p class="muted small">${esc(x.class)} · ${F.date(x.date)}</p></div>${F.status(x.active ? 'strike' : 'expired', x.active ? 'Active' : 'Expired')}</li>`).join('');
      $('#bk-block').hidden = !s.until;
      if (s.until) $('#bk-block').textContent = `You have ${s.active} strikes, so new bookings are paused until ${F.date(s.until)}.`;
    }

    async function send(id) {
      const r = await F.api(`/api/bookings/${id}/cancel`, {});
      if (!r.ok) return F.say($('#bk-msg'), r.data.error || 'Could not cancel that.', 'error');
      data = r.data;
      draw();
      F.say($('#bk-msg'), data.note, 'success');
    }

    document.addEventListener('click', async (e) => {
      const cancel = e.target.closest('[data-cancel]');
      const leave = e.target.closest('[data-leave]');
      if (cancel) {
        const b = data.booked.find((x) => String(x.booking) === cancel.dataset.cancel);
        if (await F.ask('Cancel this class?', `${b.name}, ${F.day(b.date)} at ${b.time}. Less than 12 hours before the class counts as a strike.`, 'Cancel class')) send(b.booking);
      } else if (leave) {
        const b = data.waitlist.find((x) => String(x.booking) === leave.dataset.leave);
        if (await F.ask('Leave the waitlist?', `${b.name}, ${F.day(b.date)} at ${b.time}. You'll lose your place in line.`, 'Leave waitlist')) send(b.booking);
      }
    });

    const r = await F.api('/api/bookings');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your bookings.', 'error');
    data = r.data;
    draw();
  };
})();
