(function () {
  'use strict';

  const F = window.Tidebell;
  const { $, esc } = F;

  F.pages.class = async function () {
    const id = Number(F.params.get('id'));
    let c;

    function draw() {
      document.title = `${c.name} · Tidebell Gym`;
      const until = F.moment(c.free_until);
      $('#cl-hint').textContent = c.free_until > c.now ? `Cancel by ${until} to avoid a strike.` : 'This class is less than 12 hours away, so cancelling counts as a strike.';
      $('#cl-type').textContent = c.type;
      $('#cl-name').textContent = c.name;
      $('#cl-about').textContent = c.about;
      const facts = [
        ['When', `${F.day(c.date)}, ${c.time} to ${c.end}`], ['Length', `${c.minutes} minutes`], ['Trainer', esc(c.trainer)],
        ['Room', esc(c.room)], ['Places', `${c.taken} of ${c.capacity} taken`], ['Cost', c.credits ? F.plural(c.credits, 'credit') : 'Included in your plan'],
      ];
      if (c.waiting) facts.push(['Waitlist', F.plural(c.waiting, 'person', 'people')]);
      if (c.induction) facts.push(['Induction needed', esc(c.induction)]);
      $('#cl-facts').innerHTML = F.facts(facts);
      $('#cl-message').hidden = !c.message;
      $('#cl-message').textContent = c.message;
      $('#cl-needs').hidden = c.inducted;
      $('#cl-needs').textContent = `This class needs the ${c.induction} induction, which isn't on your profile yet.`;
      const book = $('#cl-book');
      book.hidden = Boolean(c.mine || c.cancelled || c.started || c.opens);
      book.textContent = c.free ? 'Book this class' : 'Join the waitlist';
      $('#cl-hint').hidden = book.hidden && c.mine !== 'booked';
      let state = c.free ? `${F.plural(c.free, 'place')} left.` : 'This class is full.';
      if (c.opens) state = `Booking opens on ${F.date(c.opens)}.`;
      if (c.started) state = 'This class has already started.';
      if (c.mine === 'booked') state = "You're booked in.";
      if (c.mine === 'waitlist') state = `You're number ${c.position} on the waitlist.`;
      if (c.cancelled) state = `This class is cancelled: ${c.cancelled}`;
      $('#cl-state').textContent = state;
    }

    $('#cl-book').addEventListener('click', async () => {
      $('#cl-book').disabled = true;
      const r = await F.api(`/api/classes/${id}/book`, { waitlist: !c.free });
      $('#cl-book').disabled = false;
      if (!r.ok) return F.say($('#cl-msg'), r.data.error || 'Could not book this class.', 'error');
      c = r.data;
      draw();
      F.say($('#cl-msg'), c.mine === 'booked' ? 'Booked. See you there!' : "You've joined the waitlist.", 'success');
    });

    const r = await F.api(`/api/classes/${id}`);
    c = r.data;
    draw();
    $('#loading').hidden = true;
    $('#class').hidden = false;
  };
})();
