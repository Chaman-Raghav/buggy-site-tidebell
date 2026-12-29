(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.visits = async function () {
    const SIZE = 8;
    let data;
    let page = 0;

    function draw() {
      const pages = Math.ceil(data.visits.length / SIZE);
      const start = page * (SIZE + 1);
      $('#vs-rows').innerHTML = data.visits.slice(start, start + SIZE).map((v) => `<tr><td>${F.date(v.date)}, ${v.time}</td><td>${esc(v.name)}</td><td>${esc(v.trainer)}</td><td>${F.status(v.status)}</td></tr>`).join('');
      $('#vs-page').textContent = `Page ${page + 1} of ${pages}`;
      $('#vs-prev').disabled = page === 0;
      $('#vs-next').disabled = page >= pages - 1;
    }

    $('#vs-prev').addEventListener('click', () => { page -= 1; draw(); });
    $('#vs-next').addEventListener('click', () => { page += 1; draw(); });

    const r = await F.api('/api/visits');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your visits.', 'error');
    data = r.data;
    $('#vs-streak').textContent = F.plural(data.streak, 'day');
    $('#vs-attended').textContent = data.attended;
    $('#vs-missed').textContent = data.missed;
    $('#vs-count').textContent = F.plural(data.visits.length, 'class', 'classes');
    draw();
  };
})();
