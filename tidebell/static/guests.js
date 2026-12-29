(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.guests = async function () {
    let data;

    function draw() {
      $('#gs-used').textContent = data.allowed
        ? `${data.plan} includes ${F.plural(data.allowed, 'guest pass', 'guest passes')} until ${F.date(data.renews)}. Used so far: ${data.used}.`
        : `${data.plan} doesn't include guest passes.`;
      $('#gs-list').innerHTML = data.guests.map((g) => `<li><div class="main"><p><strong>${esc(g.name)}</strong></p><p class="muted small">Born ${F.date(g.born)} · visit on ${F.date(g.date)}</p></div>
          ${g.date >= data.today ? `<button type="button" class="btn btn-small btn-ghost" data-cancel="${g.id}">Cancel visit</button>` : '<span class="muted small">Visited</span>'}</li>`).join('')
        || '<li class="muted">No guests yet.</li>';
    }

    $('#gs-form').addEventListener('submit', async () => {
      const msg = $('#gs-msg');
      const name = $('#gs-name').value.trim();
      if (!name) return F.say(msg, "Enter your guest's name.", 'error');
      if (!$('#gs-born').value) return F.say(msg, "Enter your guest's date of birth.", 'error');
      if (!$('#gs-date').value) return F.say(msg, 'Choose the day of the visit.', 'error');
      const r = await F.api('/api/guests', { name, born: $('#gs-born').value, date: $('#gs-date').value });
      if (!r.ok) return F.say(msg, r.data.error || 'Could not book your guest in.', 'error');
      data = r.data;
      draw();
      $('#gs-form').reset();
      F.say(msg, `${name} is booked in.`, 'success');
    });
    $('#gs-list').addEventListener('click', async (e) => {
      const b = e.target.closest('[data-cancel]');
      if (!b) return;
      const g = data.guests.find((x) => String(x.id) === b.dataset.cancel);
      if (!(await F.ask('Cancel this visit?', `${g.name}, ${F.date(g.date)}. You get the pass back.`, 'Cancel visit'))) return;
      const r = await F.api(`/api/guests/${g.id}/cancel`, {});
      if (!r.ok) return F.say($('#gs-msg'), r.data.error || 'Could not cancel the visit.', 'error');
      data = r.data;
      draw();
      F.say($('#gs-msg'), 'Visit cancelled.', 'success');
    });

    const r = await F.api('/api/guests');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your guests.', 'error');
    data = r.data;
    draw();
  };
})();
