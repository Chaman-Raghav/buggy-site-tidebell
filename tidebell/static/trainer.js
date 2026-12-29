(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.trainer = async function () {
    let data;
    let all = false;

    function draw() {
      $('#tr-mine').setAttribute('aria-selected', String(!all));
      $('#tr-all').setAttribute('aria-selected', String(all));
      $('#tr-rows').innerHTML = data.classes.filter((c) => all || c.mine).map((c) => `<tr><td>${F.day(c.date)}, ${c.time}</td><td>${esc(c.name)}${c.cancelled ? ` ${F.status('cancelled')}` : ''}</td><td>${esc(c.trainer)}</td><td>${esc(c.room)}</td>
          <td class="num">${c.booked} of ${c.capacity}</td><td class="num">${c.waiting}</td><td><a href="/roster?id=${c.id}">Roster</a></td></tr>`).join('');
      $('#tr-training').innerHTML = data.training.map((s) => `<li><div class="main"><p><strong>${esc(s.who)}</strong></p></div><span class="muted">${F.day(s.date)}, ${s.time}</span></li>`).join('')
        || '<li class="muted">No sessions booked.</li>';
    }

    $('#tr-mine').addEventListener('click', () => { all = false; draw(); });
    $('#tr-all').addEventListener('click', () => { all = true; draw(); });

    const r = await F.api('/api/trainer');
    if (!r.ok) return F.toast(r.data.error || 'Could not load the classes.', 'error');
    data = r.data;
    draw();
  };
})();
