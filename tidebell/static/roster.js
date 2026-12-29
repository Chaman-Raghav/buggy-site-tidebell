(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.roster = async function () {
    const id = Number(F.params.get('id'));
    let c;

    function actions(p) {
      if (!c.own || c.cancelled) return '';
      const name = esc(p.name);
      const out = [];
      if (c.markable && p.status !== 'attended') out.push(`<button type="button" class="btn btn-small" data-mark="attended" data-name="${name}">Check in</button>`);
      if (c.markable && c.started && p.status !== 'no-show') out.push(`<button type="button" class="btn btn-small btn-ghost" data-mark="no-show" data-name="${name}">No-show</button>`);
      if (c.markable && p.status !== 'booked') out.push(`<button type="button" class="link" data-mark="booked" data-name="${name}">Undo</button>`);
      if (!c.started) out.push(`<button type="button" class="link" data-remove="${name}">Remove</button>`);
      return `<div class="actions">${out.join('')}</div>`;
    }

    function draw() {
      const open = !c.cancelled && !c.started;
      document.title = `${c.name} roster · Tidebell Gym`;
      $('#ro-name').textContent = c.name;
      $('#ro-when').textContent = `${F.day(c.date)}, ${c.time} to ${c.end} · ${c.room} · taught by ${c.trainer}`;
      $('#ro-cancelled').hidden = !c.cancelled;
      $('#ro-cancelled').textContent = `This class is cancelled: ${c.cancelled}`;
      $('#ro-count').textContent = `${c.people.length} of ${c.capacity} places booked`;
      $('#ro-hint').textContent = c.own ? '' : `Health notes are only shown to ${c.trainer}.`;
      $('#ro-rows').innerHTML = c.people.map((p) => `<tr><td>${esc(p.name)}</td><td>${F.status(p.status)}</td><td class="wrap-cell">${esc(p.note) || '–'}</td><td>${actions(p)}</td></tr>`).join('')
        || '<tr><td colspan="4" class="muted">Nobody is booked.</td></tr>';
      $('#ro-csv').href = `/api/roster/${c.id}.csv`;
      $('#ro-csv').setAttribute('download', `roster-${c.name.toLowerCase().replace(/\s+/g, '-')}-${c.date}.csv`);
      $('#ro-waiting').innerHTML = c.waiting.map((n) => `<li>${esc(n)}</li>`).join('');
      $('#ro-nobody').hidden = c.waiting.length > 0;
      $('#ro-form').hidden = !open;
      $('#ro-sub').hidden = !(open && c.own);
      $('#ro-cancel').hidden = !(open && c.own);
      $('#ro-capacity').value = c.capacity;
      $('#ro-room').value = c.room;
      $('#ro-message').value = c.message;
      $('#ro-trainer').innerHTML = c.trainers.map((t) => `<option>${esc(t)}</option>`).join('');
    }

    async function send(path, body, el, text) {
      const r = await F.api(`/api/roster/${id}/${path}`, body);
      if (!r.ok) return F.say(el, r.data.error || 'Could not save that.', 'error');
      c = r.data;
      draw();
      F.say(el, text, 'success');
    }

    $('#ro-rows').addEventListener('click', async (e) => {
      const mark = e.target.closest('[data-mark]');
      const remove = e.target.closest('[data-remove]');
      if (mark) send('mark', { name: mark.dataset.name, status: mark.dataset.mark }, $('#ro-msg'), `${mark.dataset.name}: saved.`);
      if (remove && await F.ask('Remove from this class?', `${remove.dataset.remove} will lose their place.`, 'Remove')) send('remove', { name: remove.dataset.remove }, $('#ro-msg'), `${remove.dataset.remove} removed.`);
    });
    $('#ro-form').addEventListener('submit', () => {
      const capacity = Number($('#ro-capacity').value.trim());
      if (!Number.isInteger(capacity) || capacity < 1) return F.say($('#ro-form-msg'), 'Places can be 1 to 30.', 'error');
      send('edit', { capacity, room: $('#ro-room').value, message: $('#ro-message').value }, $('#ro-form-msg'), 'Class details saved.');
    });
    $('#ro-sub').addEventListener('submit', async () => {
      const trainer = $('#ro-trainer').value;
      await send('substitute', { trainer }, $('#ro-sub-msg'), '');
      if (c.trainer === trainer) F.say($('#ro-msg'), `${trainer} is teaching this class now.`, 'success');
    });
    $('#ro-cancel').addEventListener('submit', async () => {
      const reason = $('#ro-reason').value.trim();
      if (!reason) return F.say($('#ro-cancel-msg'), 'Give members a reason.', 'error');
      if (!(await F.ask('Cancel this class?', `${c.people.length} booked members will be told why.`, 'Cancel class'))) return;
      await send('cancel', { reason }, $('#ro-cancel-msg'), '');
      if (c.cancelled) F.say($('#ro-msg'), 'Class cancelled.', 'success');
    });

    const r = await F.api(`/api/roster/${id}`);
    if (!r.ok) {
      $('#loading').textContent = r.data.error || "We couldn't find that class.";
      return;
    }
    c = r.data;
    draw();
    $('#loading').hidden = true;
    $('#roster').hidden = false;
  };
})();
