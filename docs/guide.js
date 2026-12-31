// The static page has no OMERO session. Only the public example links can be copied.
const cases = [...document.querySelectorAll('.case')];
const rail = [...document.querySelectorAll('.rail a[href^="#"]')];
let example = 'roi';
function choose(name) {
  example = name;
  document.body.dataset.example = name;
  for (const link of cases) {
    if (link.id === name) link.setAttribute('aria-current', 'true');
    else link.removeAttribute('aria-current');
  }
}
function route() {
  const hash = location.hash.slice(1);
  const target = document.getElementById(hash);
  const selected = cases.find(c => c.id === hash);
  choose(selected?.id || (new URLSearchParams(location.search).get('example') === 'channels' ? 'channels' : 'roi'));
  if (target?.matches('details')) target.open = true;
  if (selected) document.getElementById('examples').scrollIntoView();
  updateRail();
}
for (const link of cases) {
  link.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const url = new URL(location.href);
    url.searchParams.set('example', link.id);
    url.hash = link.id;
    if (url.href !== location.href) history.pushState(null, '', url);
    choose(link.id);
    updateRail();
  });
}
for (const row of document.querySelectorAll('.copyline')) {
  const button = row.querySelector('button');
  const address = row.querySelector('a').href;
  button.hidden = false;
  button.addEventListener('click', async () => {
    const status = row.nextElementSibling;
    try {
      await navigator.clipboard.writeText(address);
      status.textContent = row.closest("#minerva") ? "Copied. Paste into Public Minerva story URL in Slideport." : "Copied. Paste into Image link or ID in Slideport.";
    } catch {
      status.textContent = address;
    }
  });
}
for (const link of document.querySelectorAll('figure a')) {
  link.target = '_blank';
  link.rel = 'noopener';
  link.title = 'Open full screenshot in a new tab';
}
function updateRail() {
  let active = rail[0];
  for (const a of rail) {
    if (document.querySelector(a.hash).getBoundingClientRect().top <= 95) active = a;
    a.removeAttribute('aria-current');
  }
  if (window.scrollY + innerHeight >= document.documentElement.scrollHeight - 2) active = rail.at(-1);
  active.setAttribute('aria-current', 'location');
}
window.addEventListener('scroll', updateRail, {passive: true});
window.addEventListener('hashchange', route);
window.addEventListener('popstate', route);
window.addEventListener('load', updateRail);
// Retain the case when readers arrive on a short fragment link and navigate to another section.
if (location.hash === '#channels' && !location.search) {
  const url = new URL(location.href);
  url.searchParams.set('example', 'channels');
  history.replaceState(null, '', url);
}
route();

// Reuse the slide illustration from the application.
const cells = document.getElementById('cells');
for (let i = 1; i < 470; i++) {
  const u = (i * 0.61803398875) % 1, angle = i * 7.13;
  const rad = Math.sqrt(u) * (1 + 0.14 * Math.sin(3 * angle));
  const dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
  const attrs = {cx:101+Math.cos(angle)*rad*51,cy:43+Math.sin(angle)*rad*31,
    r:.5+u*1.4,fill:'currentColor',opacity:.3+.7*u};
  for (const [name, value] of Object.entries(attrs)) dot.setAttribute(name, value);
  cells.append(dot);
}

// The native video controls and written instructions also work without JavaScript.
{
  const tour = document.getElementById('tour');
  const movie = tour.querySelector('video');
  const status = tour.querySelector('[role=status]');
  const buttons = [...tour.querySelectorAll('[data-start]')];
  const unavailable = () => {
    status.textContent = 'Unable to play here. Download the MP4 or read the steps below.';
  };
  tour.querySelector('.chapters').hidden = false;
  movie.addEventListener('error', unavailable);
  movie.addEventListener('timeupdate', () => {
    for (const [i, button] of buttons.entries()) {
      const until = buttons[i+1]?.dataset.start ?? 155;
      button.setAttribute('aria-current',
        String(movie.currentTime >= button.dataset.start && movie.currentTime < until));
    }
  });
  for (const button of buttons) {
    button.addEventListener('click', async () => {
      status.textContent = '';
      try {
        movie.currentTime = Number(button.dataset.start);
        await movie.play();
        if (movie.getBoundingClientRect().top < 0) movie.scrollIntoView({block:'start'});
      } catch (e) {
        if (e.name !== 'AbortError') unavailable();
      }
    });
  }
  tour.addEventListener('toggle', () => { if (!tour.open) movie.pause(); });
  window.addEventListener('hashchange', () => {
    if (location.hash !== '#tour') movie.pause();
  });
  if (location.protocol === 'file:') {
    const link = tour.querySelector('[download]');
    link.removeAttribute('download');
    link.target = '_blank';
    link.rel = 'noopener';
    link.textContent = 'Open local MP4 ↗';
  }
}
