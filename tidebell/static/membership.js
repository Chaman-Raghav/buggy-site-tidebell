(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.membership = async function () {
    let m;

    function draw() {
      $('#mb-plan').textContent = `Your plan: ${m.plan}`;
      const facts = [['Price', `${F.eur(m.price)} every 30 days`], ['Member since', F.date(m.since)], ['This period', `Day ${m.day} of 30`]];
      facts.push(m.ends ? ['Last day', F.date(m.ends)] : ['Renews on', F.date(m.renews)]);
      if (!m.ends) facts.push(['Days left, counting today', m.left]);
      if (m.next_plan) facts.push(['From your renewal date', esc(m.next_plan)]);
      $('#mb-facts').innerHTML = F.facts(facts);
      $('#mb-ends').hidden = !m.ends;
      if (m.ends) $('#mb-ends').textContent = `We've got your notice. Your last day is ${F.date(m.ends)}.`;
      $('#mb-leave').hidden = Boolean(m.ends);
      $('#mb-stay').hidden = !m.ends;
      $('#mb-frozen').hidden = !m.freeze;
      if (m.freeze) $('#mb-frozen').textContent = `Frozen from ${F.date(m.freeze.from)} to ${F.date(m.freeze.to)} (${F.plural(m.freeze.days, 'day')}).`;
      $('#mb-freeze-fields').hidden = Boolean(m.freeze);
      $('#mb-unfreeze').hidden = !m.freeze;
      $('#mb-plans').innerHTML = m.plans.map((p) => `<article class="card${p.name === m.plan ? ' current' : ''}"><h3>${p.name}</h3><p class="price">${F.eur(p.price)} <span>every 30 days</span></p>
          <ul class="list"><li>Book ${p.window} days ahead</li><li>${p.weekly ? `${p.weekly} regular classes a week` : 'No weekly limit'}</li><li>${p.guests ? F.plural(p.guests, 'guest pass', 'guest passes') : 'No guest passes'}</li><li>${p.pt ? `${p.pt * 100}% off personal training` : 'Personal training at full price'}</li></ul>
          ${p.name === m.plan ? '<p><strong>Your plan</strong></p>' : `${p.due == null ? '' : `<p class="small">To pay today: <strong data-due="${p.name}">${F.eur(p.due)}</strong></p>`}<button type="button" class="btn btn-small${p.due == null ? ' btn-ghost' : ''}" data-plan="${p.name}">${p.due == null ? 'Switch' : 'Upgrade'} to ${p.name}</button>`}</article>`).join('');
    }

    async function send(path, body, el, text) {
      const r = await F.api(`/api/membership/${path}`, body);
      if (!r.ok) return F.say(el, r.data.error || 'Could not save that.', 'error');
      m = r.data;
      draw();
      F.say(el, text, 'success');
    }

    $('#mb-plans').addEventListener('click', async (e) => {
      const b = e.target.closest('[data-plan]');
      if (!b) return;
      const p = m.plans.find((x) => x.name === b.dataset.plan);
      const text = p.due == null
        ? `${p.name} starts when your membership renews on ${F.date(m.renews)}. You keep ${m.plan} until then.`
        : `${p.name} starts now. We'll charge ${F.eur(p.due)} to your saved card, •••• 4471.`;
      if (await F.ask(`${p.due == null ? 'Switch' : 'Upgrade'} to ${p.name}?`, text, 'Change plan')) send('plan', { plan: p.name }, $('#mb-msg'), 'Your plan change is saved.');
    });
    $('#mb-freeze').addEventListener('submit', () => {
      const msg = $('#mb-freeze-msg');
      if (!$('#mb-from').value || !$('#mb-to').value) return F.say(msg, 'Choose the first and last day.', 'error');
      send('freeze', { from: $('#mb-from').value, to: $('#mb-to').value }, msg, 'Your freeze is planned.');
    });
    $('#mb-unfreeze').addEventListener('click', () => send('unfreeze', {}, $('#mb-freeze-msg'), 'Freeze removed.'));
    $('#mb-leave').addEventListener('click', async () => {
      if (await F.ask('Cancel your membership?', "Leaving takes 30 days' notice, counted from today. You can use the gym until your last day.", 'Give notice')) send('leave', {}, $('#mb-msg'), "We've got your notice.");
    });
    $('#mb-stay').addEventListener('click', () => send('stay', {}, $('#mb-msg'), 'Good to have you back. Your membership carries on.'));

    const r = await F.api('/api/membership');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your membership.', 'error');
    m = r.data;
    draw();
    $('#loading').hidden = true;
    $('#membership').hidden = false;
  };
})();
