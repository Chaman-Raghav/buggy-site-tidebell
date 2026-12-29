(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.receipt = async function () {
    const r = await F.api(`/api/receipts/${Number(F.params.get('id'))}`);
    if (!r.ok) {
      $('#loading').textContent = r.data.error || "We couldn't find that receipt.";
      return;
    }
    const p = r.data;
    document.title = `Receipt ${p.id} · Tidebell Gym`;
    $('#rc-title').textContent = `Receipt no. ${p.id}`;
    $('#rc-facts').innerHTML = F.facts([
      ['Date', F.date(p.date)], ['Member', esc(p.who)], ['Email', esc(p.email)], ['Card', esc(p.card)], ['For', esc(p.item)],
      ['VAT included (20%)', F.eur(p.vat)],
    ]) + `<div class="total"><dt>Total paid</dt><dd>${F.eur(p.amount)}</dd></div>`;
    $('#loading').hidden = true;
    $('#receipt').hidden = false;
  };
})();
