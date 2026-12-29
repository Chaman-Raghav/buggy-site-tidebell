(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.profile = async function () {
    function draw(p) {
      $('#pf-facts').innerHTML = F.facts([['Name', esc(p.name)], ['Email', esc(p.email)], ['Member since', F.date(p.since)]]);
      $('#pf-phone').value = p.phone;
      $('#pf-contact').value = p.contact;
      $('#pf-contact-phone').value = p.contact_phone;
      $('#pf-reminders').checked = p.reminders;
      $('#pf-news').checked = p.news;
      $('#pf-inductions').innerHTML = Object.entries(p.inductions).map(([k, done]) => `<li><div class="main"><p><strong>${esc(k)}</strong></p></div>${F.status(done ? 'active' : 'expired', done ? 'Done' : 'Not done')}</li>`).join('');
    }

    $('#pf-form').addEventListener('submit', async () => {
      const msg = $('#pf-msg');
      const r = await F.api('/api/profile', {
        phone: $('#pf-phone').value, contact: $('#pf-contact').value, contact_phone: $('#pf-contact-phone').value,
        reminders: $('#pf-reminders').checked, news: $('#pf-news').checked,
      });
      if (!r.ok) return F.say(msg, r.data.error || 'Could not save your details.', 'error');
      draw(r.data);
      F.say(msg, 'Saved.', 'success');
    });

    const r = await F.api('/api/profile');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your profile.', 'error');
    draw(r.data);
  };
})();
