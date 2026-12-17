const logs = Array.from(document.querySelectorAll('.log'));
const stage = document.querySelector('.stage');
let active = null, pinned = null, closeTimer = 0;
function clearClose() { clearTimeout(closeTimer); }
function show(log) {
  clearClose();
  if (active && active !== log) setOpen(active, false);
  active = log;
  if (log) setOpen(log, true);
  stage.classList.toggle("has-open", Boolean(log));
}
function setOpen(log, open) {
  log.classList.toggle('active', open);
  log.querySelector('button').setAttribute('aria-expanded', String(open));
  log.querySelector('.panel').hidden = !open;
}
function close() { pinned = null; show(null); }
for (const log of logs) {
  const button = log.querySelector('button');
  const panel = log.querySelector('.panel');
  function enter(event) { if (event.pointerType === 'mouse' && !pinned) show(log); }
  function leave(event) {
    if (event.pointerType !== 'mouse' || pinned || active !== log) return;
    clearClose();
    closeTimer = setTimeout(() => {
      if (active === log && !pinned && !log.contains(document.activeElement)) show(null);
    }, 180);
  }
  for (const node of [button, panel]) {
    node.addEventListener('pointerenter', enter);
    node.addEventListener('pointerleave', leave);
  }
  button.addEventListener('focus', () => {
    if (button.matches(':focus-visible')) {
      if (pinned && pinned !== log) pinned = null;
      show(log);
    }
  });
  button.addEventListener('click', () => {
    if (pinned === log) close();
    else {
      pinned = log; show(log);
      if (window.matchMedia("(max-width:760px)").matches) panel.scrollIntoView({block:"nearest"});
    }
  });
  log.addEventListener('focusout', (event) => {
    if (!log.contains(event.relatedTarget) && active === log && !pinned) show(null);
  });
}
document.addEventListener('pointerdown', (event) => {
  if (!event.target.closest('.log')) close();
});
document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape') return;
  if (active) {
    const button = active.querySelector('button');
    if (active.contains(document.activeElement)) button.focus();
    close();
  }
});

async function updateLatestPosts() {
  const status = document.querySelector('#feed-status');
  try {
    const response = await fetch('data/feeds.json', {mode:'same-origin', cache:'no-cache'});
    if (!response.ok) throw Error('Feed unavailable');
    const data = await response.json();
    let count = 0;
    let stale = false;
    for (const panel of document.querySelectorAll('.panel[data-channel]')) {
      const row = data.channels.find(item => item.id === panel.dataset.channel);
      if (!row || !Array.isArray(row.posts)) continue;
      const host = new URL(panel.querySelector('a[href]').href).hostname;
      const list = panel.querySelector('.latest');
      for (const post of row.posts.slice(0, 3)) {
        try {
          if (typeof post.title !== 'string' || !post.title.trim() || post.title.length > 140) continue;
          const url = new URL(post.url);
          if (url.protocol !== 'https:' || url.hostname !== host || url.username || url.password || (url.port && url.port !== '443')) continue;
          const li = document.createElement('li'), a = document.createElement('a');
          a.href = url.href; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = post.title;
          li.append(a); list.append(li); count += 1;
          if (row.status === 'stale') stale = true;
        } catch { /* Skip one invalid row, not the whole channel. */ }
      }
      list.hidden = !list.children.length;
    }
    if (count) {
      const date = new Date(data.generated_at);
      const updated = data.generated_at && !Number.isNaN(date.valueOf())
        ? 'Data updated: ' + new Intl.DateTimeFormat('en-GB', {timeZone:'Asia/Seoul', dateStyle:'medium', timeStyle:'short'}).format(date) + ' KST.'
        : 'Recent posts available.';
      status.textContent = (stale ? 'Some channels are showing their last available posts. ' : '') + updated;
    }
  } catch { /* Static descriptions and links remain available offline. */ }
}
if (location.protocol !== 'file:') updateLatestPosts();
