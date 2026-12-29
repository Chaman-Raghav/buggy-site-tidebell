(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.payments = async function () {
    const [r, me] = await Promise.all([F.api('/api/payments'), F.api('/api/me')]);
    if (!r.ok) return F.toast(r.data.error || 'Could not load your payments.', 'error');
    const rows = r.data.payments;
    const from = F.addDays(me.data.today, -90);
    const total = rows.filter((p) => p.date >= from).reduce((sum, p) => sum + Math.abs(p.amount), 0);
    $('#py-total').textContent = F.eur(total);
    $('#py-rows').innerHTML = rows.map((p) => `<tr><td>${F.date(p.date)}</td><td class="wrap-cell">${esc(p.item)}</td><td class="num amt">${F.eur(p.amount)}</td>
        <td>${p.amount > 0 ? `<a href="/receipt?id=${p.id}">No. ${p.id}</a>` : `No. ${p.id}`}</td></tr>`).join('');
  };
})();
