(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.credits = async function () {
    let data;
    let discounts = [];

    const pack = () => data.shop.find((p) => p.id === $('#cr-shop input:checked').value);

    function total() {
      const p = pack();
      const due = discounts.reduce((sum, d) => Math.round(sum * (1 - d.rate) * 100) / 100, p.price);
      const rows = [[F.plural(p.credits, 'credit'), F.eur(p.price)]];
      if (discounts.length) rows.push([`Discount (${esc(discounts[0].code)})`, F.eur(due - p.price)]);
      $('#cr-total').innerHTML = F.facts(rows) + `<div class="total"><dt>Total</dt><dd id="cr-due">${F.eur(due)}</dd></div>`;
    }

    function draw() {
      $('#cr-balance').textContent = F.plural(data.balance, 'credit');
      $('#cr-packs').innerHTML = data.packs.map((p) => `<li><div class="main"><p><strong>${p.left} of ${p.size} left</strong></p>
          <p class="muted small">Bought ${F.date(p.bought)} · ${p.expired ? 'expired' : 'expires'} ${F.date(p.expires)}</p></div>${F.status(p.expired ? 'expired' : 'active')}</li>`).join('');
    }

    $('#cr-apply').addEventListener('click', async () => {
      const code = $('#cr-code').value.trim();
      const msg = $('#cr-code-msg');
      if (!code) return F.say(msg, 'Enter a code.', 'error');
      $('#cr-apply').disabled = true;
      const r = await F.api('/api/promo', { code });
      $('#cr-apply').disabled = false;
      if (!r.ok) return F.say(msg, r.data.error || 'Could not check that code.', 'error');
      discounts.push(r.data);
      total();
      F.say(msg, `${r.data.code} applied: 10% off.`, 'success');
    });
    $('#cr-shop').addEventListener('change', total);
    $('#cr-form').addEventListener('submit', async () => {
      $('#cr-buy').disabled = true;
      const r = await F.api('/api/credits', { pack: pack().id, codes: discounts.map((d) => d.code) });
      $('#cr-buy').disabled = false;
      if (!r.ok) return F.say($('#cr-msg'), r.data.error || 'Could not buy credits.', 'error');
      data = r.data;
      discounts = [];
      $('#cr-code').value = '';
      F.say($('#cr-code-msg'), '');
      draw();
      total();
      F.say($('#cr-msg'), `Paid ${F.eur(data.paid)}. Your credits are ready to use.`, 'success');
    });

    const r = await F.api('/api/credits');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your credits.', 'error');
    data = r.data;
    $('#cr-shop').innerHTML += data.shop.map((p, i) => `<label class="check"><input type="radio" name="pack" value="${p.id}"${i === 1 ? ' checked' : ''}> ${p.credits} credits, ${F.eur(p.price)} <span class="muted small">(last ${p.days} days)</span></label>`).join('');
    draw();
    total();
  };
})();
