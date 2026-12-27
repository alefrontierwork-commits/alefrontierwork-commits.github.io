// Feed metadata is untrusted. Only render validated HTTPS links and text nodes.
const KST = 'Asia/Seoul';
const formatDay = new Intl.DateTimeFormat('en-CA', {
  timeZone: KST, year: 'numeric', month: '2-digit', day: '2-digit'
});
const formatUpdated = new Intl.DateTimeFormat('en-GB', {
  timeZone: KST, dateStyle: 'medium', timeStyle: 'short'
});
function validDate(value) {
  if (typeof value !== 'string' || !value.trim()) return null;
  // A feed date needs an explicit zone; don't interpret local browser time.
  if (!/(?:Z|[+-]\d{2}:\d{2})$/i.test(value)) return null;
  const date = new Date(value);
  return Number.isFinite(date.valueOf()) ? date : null;
}
function isoKstDay(date) {
  const parts = Object.fromEntries(formatDay.formatToParts(date).map(p => [p.type, p.value]));
  return [parts.year, parts.month, parts.day].join('-');
}
function validPost(post, host) {
  if (!post || typeof post.title !== 'string' || !post.title.trim() || post.title.length > 240 ||
      typeof post.url !== 'string' || !post.url.trim()) return null;
  try {
    const url = new URL(post.url);
    if (url.protocol !== 'https:' || url.hostname !== host || url.username || url.password ||
        (url.port && url.port !== '443')) return null;
    return {url, title: post.title, publishedAt: validDate(post.published_at)};
  } catch { return null; }
}
function emptyList(list, message) {
  const li = document.createElement('li');
  li.className = 'latest-empty';
  li.textContent = message;
  list.replaceChildren(li);
}
function renderFeed(data) {
  if (!data || !Array.isArray(data.channels)) throw new Error('Invalid feed shape');
  const cards = document.querySelectorAll('.channel-card[data-channel][data-host]');
  let stale = false, unavailable = false, count = 0;
  for (const card of cards) {
    const row = data.channels.find(item => item && item.id === card.dataset.channel);
    const list = card.querySelector('.latest');
    if (!row || !Array.isArray(row.posts)) {
      unavailable = true;
      emptyList(list,'No recent feed items yet — open the blog to browse.');
      continue;
    }
    if (row.status === 'stale') stale = true;
    if (row.status !== 'fresh' && row.status !== 'stale') unavailable = true;
    const children = [];
    for (const post of row.posts) {
      const safe = validPost(post,card.dataset.host);
      if (!safe) continue;
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = safe.url.href;
      a.target = '_blank'; a.rel = 'noopener noreferrer';
      const title = document.createElement('span');
      title.className = 'post-title';
      title.textContent = safe.title;
      a.append(title);
      li.append(a);
      if (safe.publishedAt) {
        const time = document.createElement('time');
        time.className = 'date';
        time.dateTime = safe.publishedAt.toISOString();
        time.textContent = isoKstDay(safe.publishedAt);
        a.append(time);
      }
      children.push(li);
      if (children.length === 3) break;
    }
    if (children.length) {
      list.replaceChildren(...children);
      count += children.length;
    } else {
      unavailable = true;
      emptyList(list,'No recent feed items yet — open the blog to browse.');
    }
  }
  const updatedAt = validDate(data.generated_at);
  const checkedAt = validDate(data.checked_at);
  const updated = updatedAt ? 'Data updated: ' + formatUpdated.format(updatedAt) + ' KST' +
    (checkedAt ? ' · Last checked: ' + formatUpdated.format(checkedAt) + ' KST' : '') :
    'Feed update time unavailable';
  const prefix = [stale ? 'Some channels showing last available posts' : '',
                  unavailable ? 'Some feeds unavailable' : ''].filter(Boolean).join(' · ');
  document.querySelector('#feed-status').textContent = count ?
    (prefix ? prefix + ' · ' : '') + updated :
    'No recent feed items available · Open each blog directly.';
  document.querySelector('#footer-updated').textContent = count && updatedAt ? updated : 'Static hub';
}
function renderUnavailable() {
  document.querySelector('#feed-status').textContent = 'Feed unavailable offline · Open each blog directly.';
  document.querySelector('#footer-updated').textContent = 'Static hub';
  // Permanent links and descriptions stay in place. Remove indefinite loading text.
  for (const list of document.querySelectorAll('.channel-card .latest')) {
    emptyList(list, 'Recent feed unavailable — open the blog to browse.');
  }
}
async function updateLatestPosts() {
  try {
    const response = await fetch('data/feeds.json', {mode:'same-origin', cache:'no-cache'});
    if (!response.ok) throw new Error('Feed unavailable');
    renderFeed(await response.json());
  } catch { renderUnavailable(); }
}
if (location.protocol === 'file:') renderUnavailable();
else updateLatestPosts();
