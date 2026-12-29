(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.reports = async function () {
    const r = await F.api('/api/reports');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your reports.', 'error');
    const d = r.data;
    $('#rp-rate').textContent = `${d.rate}%`;
    $('#rp-note').textContent = `${d.attended} check-ins, ${d.booked} bookings, ${F.plural(d.ran, 'class', 'classes')}`;
    $('#rp-rows').innerHTML = d.classes.map((c) => `<tr><td>${F.day(c.date)}, ${c.time}</td><td>${esc(c.name)}</td><td class="num">${c.booked}</td><td class="num">${c.attended}</td>
        <td>${c.cancelled ? F.status('cancelled') : c.done ? F.status('attended', 'Marked') : `<a href="/roster?id=${c.id}">Mark attendance</a>`}</td></tr>`).join('');
  };
})();
