(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.training = async function () {
    let data;

    const minutes = () => Number($('#pt-minutes').value);
    const picked = () => $('#pt-slots input:checked');

    function price() {
      const full = data.prices[minutes()];
      const off = full * data.discount;
      const rows = [[`${minutes()} minutes`, F.eur(full)]];
      if (off) rows.push([`${data.plan} member, ${data.discount * 100}% off`, F.eur(-off)]);
      $('#pt-price').innerHTML = F.facts(rows) + `<div class="total"><dt>To pay</dt><dd id="pt-due">${F.eur(full - off)}</dd></div>`;
    }

    function slots() {
      const rows = data.slots.filter((s) => s.trainer === $('#pt-trainer').value && s.date === $('#pt-date').value);
      $('#pt-slots').innerHTML = rows.map((s) => `<label class="check"><input type="radio" name="slot" value="${s.time}"${s.free ? '' : ' disabled'}> ${s.time}${s.free ? '' : ' <span class="muted small">Taken</span>'}</label>`).join('')
        || '<p class="muted">Pick a day from today up to 14 days ahead.</p>';
    }

    function draw() {
      $('#pt-list').innerHTML = data.sessions.map((s) => `<li><div class="main"><p><strong>${esc(s.trainer)}</strong>, ${s.minutes} minutes</p><p class="muted small">${F.day(s.date)}, ${s.time} to ${F.clock(s.time, s.minutes)}</p></div>
          ${s.status === 'booked' ? `<button type="button" class="btn btn-small btn-ghost" data-cancel="${s.id}">Cancel</button>` : F.status('cancelled')}</li>`).join('')
        || '<li class="muted">No sessions booked.</li>';
      slots();
      price();
    }

    $('#pt-trainer').addEventListener('change', slots);
    $('#pt-date').addEventListener('change', slots);
    $('#pt-minutes').addEventListener('change', price);
    $('#pt-form').addEventListener('submit', async () => {
      const msg = $('#pt-msg');
      if (!picked()) return F.say(msg, 'Choose a start time.', 'error');
      $('#pt-book').disabled = true;
      const r = await F.api('/api/training', { trainer: $('#pt-trainer').value, date: $('#pt-date').value, time: picked().value, minutes: minutes() });
      $('#pt-book').disabled = false;
      if (!r.ok) return F.say(msg, r.data.error || 'Could not book the session.', 'error');
      data = r.data;
      draw();
      F.say(msg, 'Session booked and paid. Your receipt is under Payments.', 'success');
    });
    $('#pt-list').addEventListener('click', async (e) => {
      const b = e.target.closest('[data-cancel]');
      if (!b) return;
      const s = data.sessions.find((x) => String(x.id) === b.dataset.cancel);
      if (!(await F.ask('Cancel this session?', `${s.trainer}, ${F.day(s.date)} at ${s.time}.`, 'Cancel session'))) return;
      const r = await F.api(`/api/training/${s.id}/cancel`, {});
      if (!r.ok) return F.say($('#pt-msg'), r.data.error || 'Could not cancel the session.', 'error');
      data = r.data;
      draw();
      F.say($('#pt-msg'), `Session cancelled. We've refunded ${F.eur(data.refund)}.`, 'success');
    });

    const r = await F.api('/api/training');
    if (!r.ok) return F.toast(r.data.error || 'Could not load personal training.', 'error');
    data = r.data;
    $('#pt-date').value = data.today;
    $('#pt-date').min = data.today;
    $('#pt-date').max = data.last;
    draw();
  };
})();
