(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  const LENGTH = 60;
  const inPart = {
    morning: (t) => t < '12:00',
    midday: (t) => t >= '12:00' && t < '17:00',
    evening: (t) => t > '17:00',
  };

  F.pages.timetable = async function () {
    let data;
    let view = { day: '', type: '', trainer: '', time: '' };
    let request = 0;

    function tag(c) {
      if (c.cancelled) return F.status('cancelled');
      if (c.mine) return F.status(c.mine);
      if (c.started) return F.status('expired', 'Started');
      if (c.opens) return `<span class="muted small">Opens ${F.day(c.opens)}</span>`;
      if (!c.free) return `<span class="muted small">Full · ${F.plural(c.waiting, 'person', 'people')} waiting</span>`;
      return `<span class="muted small">${F.plural(c.free, 'place')} left</span>`;
    }

    function draw() {
      $('#tt-week').textContent = `${F.day(data.days[0])} to ${F.day(data.days[6])}`;
      $('#tt-prev').disabled = data.week === 0;
      $('#tt-next').disabled = data.week === 2;
      $('#tt-days').innerHTML = data.days.map((d) => {
        const [name, ...rest] = F.day(d).replace(',', '').split(' ');
        return `<button type="button" data-day="${d}" aria-pressed="${d === view.day}">${name}<span>${rest.join(' ')}</span></button>`;
      }).join('');
      const rows = data.classes.filter((c) => c.date === view.day)
        .filter((c) => !view.type || c.type === view.type)
        .filter((c) => !view.trainer || c.trainer === view.trainer)
        .filter((c) => !view.time || inPart[view.time](c.time));
      $('#tt-title').textContent = F.day(view.day);
      $('#tt-count').textContent = F.plural(rows.length, 'class', 'classes');
      $('#tt-rows').innerHTML = rows.map((c) => `<li><span class="when">${c.time}–${F.clock(c.time, Math.min(c.minutes, LENGTH))}</span>
          <div class="main"><p><strong><a href="/class?id=${c.id}">${esc(c.name)}</a></strong>${c.credits ? ` <span class="pill">${F.plural(c.credits, 'credit')}</span>` : ''}</p>
          <p class="muted small">${esc(c.type)} · ${esc(c.trainer)} · ${esc(c.room)}</p></div>${tag(c)}</li>`).join('')
        || '<li class="muted">No classes match.</li>';
    }

    async function load(week) {
      const mine = ++request;
      const r = await F.api(`/api/timetable?week=${week}`);
      if (mine !== request) return;
      if (!r.ok) return F.toast(r.data.error || 'Could not load the timetable.', 'error');
      data = r.data;
      view = { day: data.days[0], type: '', trainer: view.trainer, time: view.time };
      draw();
    }

    ['type', 'trainer', 'time'].forEach((k) => $(`#tt-${k}`).addEventListener('change', (e) => { view[k] = e.target.value; draw(); }));
    $('#tt-days').addEventListener('click', (e) => {
      const b = e.target.closest('[data-day]');
      if (!b) return;
      view.day = b.dataset.day;
      draw();
      $(`#tt-days [data-day="${view.day}"]`).focus();
    });
    $('#tt-prev').addEventListener('click', () => load(data.week - 1));
    $('#tt-next').addEventListener('click', () => load(data.week + 1));
    $('#tt-filters').reset();
    await load(0);
    if (!data) return;
    $('#tt-trainer').innerHTML += data.trainers.map((t) => `<option>${esc(t)}</option>`).join('');
  };
})();
