/* Miasto Rozmów — logika panelu. Vanilla JS, bez zależności. */
(() => {
  'use strict';

  const CONFIG = window.MIASTO_ROZMOW_CONFIG || {};
  const TZ = 'Europe/Warsaw';
  const STALE_AFTER_MS = 36 * 60 * 60 * 1000;

  const AUDIENCES = ['ai', 'business', 'ngo', 'warsaw'];
  const AUDIENCE_META = {
    all: {
      label: 'Wszystkie',
      hint: 'Wszystkie darmowe wydarzenia: AI, biznes, NGO i miłośnicy Warszawy.'
    },
    ai: {
      label: 'AI',
      hint: 'Wydarzenia o sztucznej inteligencji: meetupy, warsztaty, hackathony, wykłady i demo.'
    },
    business: {
      label: 'Dla przedsiębiorców',
      hint: 'Spotkania dla firm i startupów: networking, sprzedaż, fundraising, AI w biznesie.'
    },
    ngo: {
      label: 'Dla NGO',
      hint: 'Wydarzenia dla organizacji społecznych: warsztaty, granty, wolontariat, zarządzanie.'
    },
    warsaw: {
      label: 'Miłośnicy Warszawy',
      hint: 'Spacery, historia, architektura, dzielnice i kultura — darmowe wydarzenia w Warszawie.'
    }
  };
  const AUDIENCE_BADGES = {
    ai: 'AI',
    business: 'Dla przedsiębiorców',
    ngo: 'Dla NGO',
    warsaw: 'Miłośnicy Warszawy'
  };
  const DATE_FILTERS = ['all', 'today', 'tomorrow', 'weekend', '7d', '30d'];
  const FORMAT_FILTERS = ['all', 'stacjonarne', 'online', 'hybrydowe'];
  const SORTS = ['date', 'title'];
  const MONTHS_SHORT = ['sty', 'lut', 'mar', 'kwi', 'maj', 'cze', 'lip', 'sie', 'wrz', 'paź', 'lis', 'gru'];
  const WEEKDAYS_SHORT = ['pn', 'wt', 'śr', 'czw', 'pt', 'sob', 'nd'];

  const state = {
    audience: 'all',
    q: '',
    date: 'all',
    format: 'all',
    source: 'all',
    sort: 'date'
  };

  let DATA = null;
  let EVENTS = [];
  let EVENTS_BY_ID = new Map();
  let todayKey = '';
  let searchTimer = 0;

  const $ = (id) => document.getElementById(id);
  const els = {
    tabs: Array.from(document.querySelectorAll('.audience-tab')),
    hint: $('audienceHint'),
    query: $('filterQuery'),
    date: $('filterDate'),
    modeButtons: Array.from(document.querySelectorAll('[data-format]')),
    source: $('filterSource'),
    sort: $('filterSort'),
    reset: $('resetFilters'),
    resultsCount: $('resultsCount'),
    grid: $('eventsGrid'),
    empty: $('emptyState'),
    emptyTitle: $('emptyTitle'),
    emptyText: $('emptyText'),
    emptyReset: $('emptyReset'),
    sourceGrid: $('sourceGrid'),
    staleNotice: $('staleNotice'),
    staleDate: $('staleDate'),
    statEvents: $('statEvents'),
    statSources: $('statSources'),
    statUpdated: $('statUpdated')
  };

  /* ---------- Helpers ---------- */

  function escapeHtml(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function stripText(value) {
    return String(value == null ? '' : value)
      .replace(/<[^>]*>/g, ' ')
      .replace(/\s+/g, ' ')
      .trim();
  }

  function normalizeText(value) {
    return stripText(value)
      .toLocaleLowerCase('pl')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/ł/g, 'l')
      .replace(/\s+/g, ' ');
  }

  function safeUrl(value) {
    try {
      const url = new URL(String(value || ''), window.location.href);
      if (url.protocol === 'http:' || url.protocol === 'https:') return url.href;
    } catch (error) {
      /* ignore */
    }
    return '#';
  }

  function safeClassToken(value) {
    return String(value || '').toLowerCase().replace(/[^a-z0-9_-]/g, '');
  }

  function pluralEvents(count) {
    if (count === 1) return 'wydarzenie';
    const mod10 = count % 10;
    const mod100 = count % 100;
    if (mod10 >= 2 && mod10 <= 4 && !(mod100 >= 12 && mod100 <= 14)) return 'wydarzenia';
    return 'wydarzeń';
  }

  const keyFormatter = new Intl.DateTimeFormat('en-GB', {
    timeZone: TZ,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit'
  });

  function keyFromDate(date) {
    const parts = keyFormatter.formatToParts(date);
    let year = '';
    let month = '';
    let day = '';
    for (const part of parts) {
      if (part.type === 'year') year = part.value;
      if (part.type === 'month') month = part.value;
      if (part.type === 'day') day = part.value;
    }
    return `${year}-${month}-${day}`;
  }

  function getTodayKey() {
    return keyFromDate(new Date());
  }

  function addDaysKey(key, days) {
    const parts = String(key).split('-').map(Number);
    const date = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2] + days, 12));
    return [
      date.getUTCFullYear(),
      String(date.getUTCMonth() + 1).padStart(2, '0'),
      String(date.getUTCDate()).padStart(2, '0')
    ].join('-');
  }

  // 0 = poniedziałek, 6 = niedziela
  function weekdayIndex(key) {
    const parts = String(key).split('-').map(Number);
    return (new Date(Date.UTC(parts[0], parts[1] - 1, parts[2], 12)).getUTCDay() + 6) % 7;
  }

  function weekendKeys(fromKey) {
    const wd = weekdayIndex(fromKey);
    if (wd === 5) return [fromKey, addDaysKey(fromKey, 1)];
    if (wd === 6) return [fromKey, fromKey];
    const saturday = addDaysKey(fromKey, 5 - wd);
    return [saturday, addDaysKey(saturday, 1)];
  }

  function formatShortTimestamp(value) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '—';
    const dateKey = keyFromDate(date);
    const time = new Intl.DateTimeFormat('pl-PL', {
      timeZone: TZ,
      hour: '2-digit',
      minute: '2-digit'
    }).format(date);
    if (dateKey === getTodayKey()) return `dzisiaj, ${time}`;
    const dayMonth = new Intl.DateTimeFormat('pl-PL', {
      timeZone: TZ,
      day: 'numeric',
      month: 'short'
    }).format(date).replace('.', '');
    return `${dayMonth}, ${time}`;
  }

  function formatFullTimestamp(value) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '—';
    return new Intl.DateTimeFormat('pl-PL', {
      timeZone: TZ,
      day: 'numeric',
      month: 'long',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    }).format(date);
  }

  function placeText(event) {
    const venue = stripText(event.venue);
    const city = stripText(event.city);
    const address = stripText(event.address);
    if (event.format === 'online' && !venue) return 'Online';
    if (venue && city) return `${venue}, ${city}`;
    if (venue) return venue;
    if (address) return address;
    if (city) return city;
    return event.format === 'online' ? 'Online' : 'Miejsce podane u organizatora';
  }

  /* ---------- URL state ---------- */

  function readStateFromUrl() {
    const params = new URLSearchParams(window.location.search);
    const audience = params.get('dla');
    const date = params.get('kiedy');
    const format = params.get('format');
    const sort = params.get('sort');
    const source = params.get('zrodlo');
    const q = params.get('q');

    state.audience = AUDIENCE_META[audience] ? audience : 'all';
    state.date = DATE_FILTERS.includes(date) ? date : 'all';
    state.format = FORMAT_FILTERS.includes(format) ? format : 'all';
    state.sort = SORTS.includes(sort) ? sort : 'date';
    state.source = source && /^[a-z0-9_-]{1,40}$/i.test(source) ? source : 'all';
    state.q = q ? String(q).slice(0, 120) : '';
  }

  function writeStateToUrl() {
    const params = new URLSearchParams();
    if (state.audience !== 'all') params.set('dla', state.audience);
    if (state.q.trim()) params.set('q', state.q.trim());
    if (state.date !== 'all') params.set('kiedy', state.date);
    if (state.format !== 'all') params.set('format', state.format);
    if (state.source !== 'all') params.set('zrodlo', state.source);
    if (state.sort !== 'date') params.set('sort', state.sort);
    const query = params.toString();
    try {
      window.history.replaceState(null, '', `${window.location.pathname}${query ? `?${query}` : ''}`);
    } catch (error) {
      /* Historia może być zablokowana w osadzonym podglądzie. */
    }
  }

  function syncControls() {
    els.query.value = state.q;
    els.date.value = state.date;
    els.source.value = state.source;
    els.sort.value = state.sort;

    for (const button of els.modeButtons) {
      const active = button.dataset.format === state.format;
      button.classList.toggle('is-active', active);
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
    }

    for (const tab of els.tabs) {
      const active = tab.dataset.audience === state.audience;
      tab.classList.toggle('is-active', active);
      tab.setAttribute('aria-pressed', active ? 'true' : 'false');
    }
    els.hint.textContent = AUDIENCE_META[state.audience].hint;

    const hasActiveFilter =
      state.audience !== 'all' ||
      state.q.trim() !== '' ||
      state.date !== 'all' ||
      state.format !== 'all' ||
      state.source !== 'all';
    els.reset.hidden = !hasActiveFilter;
  }

  function setAudience(audience) {
    if (!AUDIENCE_META[audience]) return;
    state.audience = audience;
    syncControls();
    writeStateToUrl();
    renderEvents();
    const panel = $('wydarzenia');
    if (panel && window.scrollY > panel.offsetTop + 260) {
      panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function resetAllFilters() {
    state.audience = 'all';
    state.q = '';
    state.date = 'all';
    state.format = 'all';
    state.source = 'all';
    state.sort = 'date';
    syncControls();
    writeStateToUrl();
    renderEvents();
  }

  /* ---------- Data loading ---------- */

  function addCacheBuster(url, cacheBust) {
    if (!cacheBust) return url;
    const bucket = Math.floor(Date.now() / (5 * 60 * 1000));
    return `${url}${url.includes('?') ? '&' : '?'}v=${bucket}`;
  }

  function candidateSources() {
    const candidates = [];
    const dataUrl = typeof CONFIG.dataUrl === 'string' ? CONFIG.dataUrl.trim() : '';
    const apiBase = typeof CONFIG.apiBase === 'string' ? CONFIG.apiBase.trim().replace(/\/+$/, '') : '';
    const host = window.location.hostname;
    const isLocal = host === 'localhost' || host === '127.0.0.1' || window.location.protocol === 'file:';

    if (dataUrl) {
      candidates.push({
        url: addCacheBuster(dataUrl, dataUrl.includes('raw.githubusercontent.com')),
        label: CONFIG.dataLabel || 'Hugging Face'
      });
    }
    if (apiBase && !isLocal) {
      candidates.push({ url: `${apiBase}/api/events`, label: 'Cloudflare API' });
    }
    candidates.push({ url: '/api/events', label: 'Cloudflare API' });
    candidates.push({ url: './data/events.json', label: 'Migawka danych' });
    if (apiBase && isLocal) {
      candidates.push({ url: `${apiBase}/api/events`, label: 'Cloudflare API (produkcja)' });
    }

    const seen = new Set();
    return candidates.filter((candidate) => {
      const absolute = new URL(candidate.url, window.location.href).href;
      if (seen.has(absolute)) return false;
      seen.add(absolute);
      return true;
    });
  }

  async function fetchData() {
    let lastError = null;
    for (const candidate of candidateSources()) {
      try {
        const response = await fetch(candidate.url, {
          headers: { Accept: 'application/json' },
          cache: 'no-store'
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (!payload || !Array.isArray(payload.events)) {
          throw new Error('Nieprawidłowy format danych');
        }
        return { payload, label: candidate.label };
      } catch (error) {
        lastError = error;
        console.warn(`[Miasto Rozmów] Nie udało się wczytać danych z ${candidate.url}:`, error.message || error);
      }
    }
    throw lastError || new Error('Brak dostępnych danych');
  }

  function prepareData(payload) {
    const validEvents = [];
    for (const raw of payload.events) {
      if (!raw || typeof raw !== 'object') continue;
      if (!raw.id || !raw.title || !raw.start || !raw.date) continue;
      const timestamp = Date.parse(raw.start);
      if (Number.isNaN(timestamp)) continue;
      const url = safeUrl(raw.url);
      if (url === '#') continue;
      const audiences = Array.isArray(raw.audiences)
        ? raw.audiences.filter((audience) => AUDIENCES.includes(audience))
        : [];
      if (!audiences.length) continue;

      const event = {
        ...raw,
        title: stripText(raw.title),
        description: stripText(raw.description).slice(0, 420),
        organizer: stripText(raw.organizer),
        venue: stripText(raw.venue),
        address: stripText(raw.address),
        city: stripText(raw.city),
        source_label: stripText(raw.source_label || raw.source || 'Źródło'),
        url,
        audiences,
        startMs: timestamp,
        date: String(raw.date),
        format: FORMAT_FILTERS.includes(raw.format) ? raw.format : 'stacjonarne',
        all_day: Boolean(raw.all_day),
        time_text: stripText(raw.time_text) || (raw.all_day ? 'cały dzień' : '')
      };
      event.searchText = normalizeText([
        event.title,
        event.description,
        event.organizer,
        event.venue,
        event.address,
        event.city,
        event.source_label,
        (event.topics || []).join(' '),
        event.audiences.map((a) => AUDIENCE_META[a].label).join(' ')
      ].join(' '));
      validEvents.push(event);
    }

    const sources = Array.isArray(payload.sources)
      ? payload.sources
          .filter((source) => source && source.id && source.name)
          .map((source) => ({
            ...source,
            count: Number.isFinite(Number(source.count)) ? Number(source.count) : 0,
            ok: source.ok !== false,
            homepage: source.homepage ? safeUrl(source.homepage) : ''
          }))
      : [];

    return { ...payload, events: validEvents, sources };
  }

  /* ---------- Filtering ---------- */

  function tokensFromQuery(query) {
    return normalizeText(query).split(' ').filter(Boolean);
  }

  function matchesDate(event, filter) {
    if (filter === 'all') return true;
    if (filter === 'today') return event.date === todayKey;
    if (filter === 'tomorrow') return event.date === addDaysKey(todayKey, 1);
    if (filter === 'weekend') {
      const [saturday, sunday] = weekendKeys(todayKey);
      return event.date === saturday || event.date === sunday;
    }
    if (filter === '7d') return event.date >= todayKey && event.date <= addDaysKey(todayKey, 6);
    if (filter === '30d') return event.date >= todayKey && event.date <= addDaysKey(todayKey, 29);
    return true;
  }

  function passesBaseFilters(event, tokens) {
    if (event.date < todayKey) return false;
    if (!matchesDate(event, state.date)) return false;
    if (tokens.length && !tokens.every((token) => event.searchText.includes(token))) return false;
    if (state.source !== 'all' && event.source !== state.source) return false;
    return true;
  }

  function filterAndSort() {
    const tokens = tokensFromQuery(state.q);
    const preFormat = EVENTS.filter((event) => passesBaseFilters(event, tokens));

    const formatCounts = { all: preFormat.length, stacjonarne: 0, online: 0, hybrydowe: 0 };
    for (const event of preFormat) {
      formatCounts[event.format] = (formatCounts[event.format] || 0) + 1;
    }

    const base = state.format === 'all'
      ? preFormat
      : preFormat.filter((event) => event.format === state.format);

    const counts = { all: base.length, ai: 0, business: 0, ngo: 0, warsaw: 0 };
    for (const event of base) {
      for (const audience of event.audiences) counts[audience] += 1;
    }

    const filtered = state.audience === 'all'
      ? base.slice()
      : base.filter((event) => event.audiences.includes(state.audience));

    if (state.sort === 'title') {
      filtered.sort((a, b) => a.title.localeCompare(b.title, 'pl', { sensitivity: 'base' }) || a.startMs - b.startMs);
    } else {
      filtered.sort((a, b) => a.startMs - b.startMs || a.title.localeCompare(b.title, 'pl', { sensitivity: 'base' }));
    }
    return { counts, formatCounts, filtered, baseCount: base.length };
  }

  /* ---------- Rendering ---------- */

  function icon(name) {
    const icons = {
      clock: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M12 7.5V12l3 2" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
      pin: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s6.5-5.6 6.5-11a6.5 6.5 0 1 0-13 0c0 5.4 6.5 11 6.5 11Z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><circle cx="12" cy="10" r="2.2" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>',
      user: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="3.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M5 20c.7-3.5 3.3-5.2 7-5.2s6.3 1.7 7 5.2" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>',
      arrow: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 17 17 7M8 7h9v9" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
      calendar: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="5" width="17" height="15.5" rx="3" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M8 3v4M16 3v4M3.5 10h17M12 13v5M9.5 15.5h5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>'
    };
    return icons[name] || '';
  }

  function soonBadge(event) {
    if (event.date === todayKey) return '<span class="badge badge--soon">Dzisiaj</span>';
    if (event.date === addDaysKey(todayKey, 1)) return '<span class="badge badge--soon">Jutro</span>';
    const [saturday, sunday] = weekendKeys(todayKey);
    if (event.date === saturday || event.date === sunday) return '<span class="badge badge--soon">Weekend</span>';
    return '';
  }

  function eventCardHtml(event) {
    const safeId = escapeHtml(event.id);
    const title = escapeHtml(event.title);
    const url = escapeHtml(safeUrl(event.url));
    const primaryAudience = event.audiences[0] || 'ai';
    const [year, month, day] = event.date.split('-').map(Number);
    const weekday = WEEKDAYS_SHORT[weekdayIndex(event.date)] || '';
    const monthName = MONTHS_SHORT[month - 1] || '';
    const isToday = event.date === todayKey;

    const audienceBadges = event.audiences
      .map((audience) => `<span class="badge badge--${audience}">${escapeHtml(AUDIENCE_BADGES[audience])}</span>`)
      .join('');
    const sourceBadge = `<span class="badge badge--source">${escapeHtml(event.source_label)}</span>`;

    const timeText = event.all_day ? 'cały dzień' : (event.time_text || 'godzina u organizatora');
    const meta = [
      `<span class="meta-item">${icon('clock')}${escapeHtml(timeText)}</span>`,
      `<span class="meta-item">${icon('pin')}${escapeHtml(placeText(event))}</span>`,
      event.organizer ? `<span class="meta-item meta-item--muted">${icon('user')}${escapeHtml(event.organizer)}</span>` : ''
    ].filter(Boolean).join('');

    const description = event.description
      ? `<p class="event-desc">${escapeHtml(event.description)}</p>`
      : '';

    return `
      <article class="event-card event-card--${primaryAudience}${isToday ? ' is-today' : ''}">
        <div class="event-date" aria-label="${escapeHtml(`${weekday}, ${day} ${monthName} ${year}`)}">
          <span class="event-weekday">${escapeHtml(weekday)}</span>
          <strong class="event-day">${day}</strong>
          <span class="event-month">${escapeHtml(monthName)}</span>
        </div>
        <div class="event-main">
          <div class="event-tags">
            ${soonBadge(event)}
            ${audienceBadges}
            ${sourceBadge}
          </div>
          <h3 class="event-title"><a href="${url}" target="_blank" rel="noopener noreferrer">${title}</a></h3>
          ${description}
          <div class="event-meta">${meta}</div>
        </div>
        <div class="event-actions">
          <a class="btn btn--primary btn--sm" href="${url}" target="_blank" rel="noopener noreferrer" aria-label="Zobacz wydarzenie: ${title} (otwiera się w nowej karcie)">Zobacz wydarzenie ${icon('arrow')}</a>
          <button type="button" class="btn btn--calendar" data-ics="${safeId}" aria-label="Dodaj do kalendarza: ${title}">${icon('calendar')}Do kalendarza</button>
        </div>
      </article>`;
  }

  function renderStats() {
    const upcoming = EVENTS.filter((event) => event.date >= todayKey);
    els.statEvents.textContent = String(upcoming.length);
    const activeSources = DATA.sources.filter((source) => source.ok).length;
    els.statSources.textContent = activeSources ? String(activeSources) : '—';
    els.statUpdated.textContent = DATA.generated_at ? formatShortTimestamp(DATA.generated_at) : '—';

    const generatedMs = Date.parse(DATA.generated_at || '');
    const isStale = Number.isFinite(generatedMs) && Date.now() - generatedMs > STALE_AFTER_MS;
    els.staleNotice.hidden = !isStale;
    if (isStale) els.staleDate.textContent = formatFullTimestamp(DATA.generated_at);
  }

  function renderSources() {
    if (!DATA.sources.length) {
      els.sourceGrid.innerHTML = '<p class="source-empty">Brak informacji o źródłach w tej migawce danych.</p>';
      return;
    }
    els.sourceGrid.innerHTML = DATA.sources.map((source) => {
      const token = safeClassToken(source.id);
      const href = source.homepage || '';
      const tag = href ? 'a' : 'article';
      const linkAttrs = href ? ` href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer"` : '';
      const arrow = href ? '<span class="source-arrow" aria-hidden="true">↗</span>' : '';
      const statusClass = source.ok ? 'source-status' : 'source-status source-status--warn';
      const statusText = source.ok ? 'Działa' : 'Chwilowo niedostępne';
      const note = !source.ok && source.note ? ` title="${escapeHtml(source.note)}"` : '';
      return `
        <${tag} class="source-card source-card--${token}"${linkAttrs}>
          <div class="source-head">
            <span class="source-name">${escapeHtml(source.name)}</span>
            ${arrow}
          </div>
          <div class="source-count"><strong>${source.count}</strong><span>${escapeHtml(pluralEvents(source.count))}</span></div>
          <p class="source-desc">${escapeHtml(source.description || 'Publiczne źródło wydarzeń.')}</p>
          <p class="${statusClass}"${note}>${statusText}</p>
        </${tag}>`;
    }).join('');
  }

  function populateSourceFilter() {
    const previous = state.source;
    const options = ['<option value="all">Wszystkie źródła</option>'];
    for (const source of DATA.sources) {
      options.push(`<option value="${escapeHtml(source.id)}">${escapeHtml(source.name)} (${source.count})</option>`);
    }
    els.source.innerHTML = options.join('');
    const exists = state.source === 'all' || DATA.sources.some((source) => source.id === state.source);
    if (!exists) {
      state.source = 'all';
      writeStateToUrl();
    }
    els.source.value = exists ? previous : 'all';
  }

  function renderEvents() {
    if (!DATA) return;
    todayKey = getTodayKey();
    const { counts, formatCounts, filtered, baseCount } = filterAndSort();

    for (const [key, count] of Object.entries(counts)) {
      const target = document.querySelector(`[data-count="${key}"]`);
      if (target) target.textContent = String(count);
    }
    for (const [key, count] of Object.entries(formatCounts)) {
      const target = document.querySelector(`[data-format-count="${key}"]`);
      if (target) target.textContent = String(count);
    }

    if (!filtered.length) {
      els.grid.innerHTML = '';
      els.grid.hidden = true;
      els.grid.setAttribute('aria-busy', 'false');
      els.empty.hidden = false;

      const upcomingAll = EVENTS.filter((event) => event.date >= todayKey).length;
      if (upcomingAll === 0) {
        els.emptyTitle.textContent = 'Brak nadchodzących wydarzeń';
        els.emptyText.textContent = 'Wszystkie wydarzenia z tej listy już się odbyły albo dane nie zostały jeszcze zaktualizowane. Zajrzyj do sprawdzonych źródeł poniżej — nowe terminy pojawią się automatycznie.';
        els.emptyReset.textContent = 'Zobacz źródła';
        els.emptyReset.dataset.action = 'sources';
      } else {
        els.emptyTitle.textContent = 'Nic nie pasuje do filtrów';
        els.emptyText.textContent = 'Zmień kategorię, termin albo wpisz krótszą frazę. Nowe wydarzenia dodajemy automatycznie kilka razy dziennie.';
        els.emptyReset.textContent = 'Pokaż wszystkie wydarzenia';
        els.emptyReset.dataset.action = 'reset';
      }
      els.resultsCount.textContent = upcomingAll === 0 ? 'Brak nadchodzących wydarzeń' : 'Brak wyników dla wybranych filtrów';
      return;
    }

    els.empty.hidden = true;
    els.grid.hidden = false;
    els.grid.setAttribute('aria-busy', 'false');
    els.grid.innerHTML = filtered.map(eventCardHtml).join('');

    const before = state.audience === 'all' ? baseCount : filtered.length;
    els.resultsCount.innerHTML = `Znaleziono <strong>${before}</strong> ${pluralEvents(before)}`;
  }

  function renderLoadError() {
    els.grid.hidden = true;
    els.grid.setAttribute('aria-busy', 'false');
    els.empty.hidden = false;
    els.emptyTitle.textContent = 'Nie udało się wczytać wydarzeń';
    els.emptyText.textContent = 'API i migawka danych są chwilowo niedostępne. Sprawdź połączenie z internetem i spróbuj ponownie za chwilę.';
    els.emptyReset.textContent = 'Spróbuj ponownie';
    els.emptyReset.dataset.action = 'reload';
    els.resultsCount.textContent = 'Błąd wczytywania danych';
    els.sourceGrid.innerHTML = '<p class="source-empty">Nie udało się wczytać listy źródeł.</p>';
    els.statEvents.textContent = '—';
    els.statSources.textContent = '—';
    els.statUpdated.textContent = '—';
  }

  /* ---------- Calendar (.ics) ---------- */

  function icsEscape(value) {
    return String(value == null ? '' : value)
      .replace(/\\/g, '\\\\')
      .replace(/\r?\n/g, '\\n')
      .replace(/,/g, '\\,')
      .replace(/;/g, '\\;');
  }

  function icsUtc(isoString) {
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return null;
    return date.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z');
  }

  function foldIcsLine(line) {
    if (line.length <= 73) return line;
    const chunks = [line.slice(0, 73)];
    let rest = line.slice(73);
    while (rest.length > 0) {
      chunks.push(` ${rest.slice(0, 72)}`);
      rest = rest.slice(72);
    }
    return chunks.join('\r\n');
  }

  function buildIcs(event) {
    const startUtc = icsUtc(event.start);
    if (!startUtc) return '';
    const nowUtc = icsUtc(new Date().toISOString());
    const lines = [
      'BEGIN:VCALENDAR',
      'VERSION:2.0',
      'PRODID:-//Miasto Rozmów//Darmowe wydarzenia//PL',
      'CALSCALE:GREGORIAN',
      'METHOD:PUBLISH',
      'BEGIN:VEVENT',
      `UID:${icsEscape(event.id)}@miasto-rozmow`,
      `DTSTAMP:${nowUtc}`
    ];

    if (event.all_day) {
      lines.push(`DTSTART;VALUE=DATE:${event.date.replace(/-/g, '')}`);
      lines.push(`DTEND;VALUE=DATE:${addDaysKey(event.date, 1).replace(/-/g, '')}`);
    } else {
      const endIso = event.end || new Date(new Date(event.start).getTime() + 2 * 60 * 60 * 1000).toISOString();
      const endUtc = icsUtc(endIso) || icsUtc(new Date(new Date(event.start).getTime() + 2 * 60 * 60 * 1000).toISOString());
      lines.push(`DTSTART:${startUtc}`);
      lines.push(`DTEND:${endUtc}`);
    }

    const descriptionParts = [
      event.description || '',
      event.organizer ? `Organizator: ${event.organizer}` : '',
      `Źródło: ${event.source_label}`,
      `Więcej informacji: ${safeUrl(event.url)}`
    ].filter(Boolean);

    lines.push(`SUMMARY:${icsEscape(event.title)}`);
    lines.push(`DESCRIPTION:${icsEscape(descriptionParts.join('\n'))}`);
    lines.push(`URL:${safeUrl(event.url)}`);
    lines.push(`LOCATION:${icsEscape([placeText(event), event.address].filter(Boolean).join(', '))}`);
    lines.push('END:VEVENT', 'END:VCALENDAR');

    return lines.map(foldIcsLine).join('\r\n') + '\r\n';
  }

  function downloadIcs(event) {
    const content = buildIcs(event);
    if (!content) return;
    const slug = normalizeText(event.title).replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 54) || 'wydarzenie';
    const blob = new Blob([content], { type: 'text/calendar;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `miasto-rozmow-${slug}.ics`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1500);
  }

  /* ---------- Events ---------- */

  function bindEvents() {
    for (const tab of els.tabs) {
      tab.addEventListener('click', () => setAudience(tab.dataset.audience));
    }

    document.querySelectorAll('[data-jump-audience]').forEach((button) => {
      button.addEventListener('click', () => {
        setAudience(button.dataset.jumpAudience);
        const panel = $('wydarzenia');
        if (panel) panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    });

    els.query.addEventListener('input', () => {
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        state.q = els.query.value.slice(0, 120);
        syncControls();
        writeStateToUrl();
        renderEvents();
      }, 110);
    });

    els.date.addEventListener('change', () => {
      state.date = DATE_FILTERS.includes(els.date.value) ? els.date.value : 'all';
      syncControls();
      writeStateToUrl();
      renderEvents();
    });

    for (const button of els.modeButtons) {
      button.addEventListener('click', () => {
        const value = button.dataset.format;
        state.format = FORMAT_FILTERS.includes(value) ? value : 'all';
        syncControls();
        writeStateToUrl();
        renderEvents();
      });
    }

    els.source.addEventListener('change', () => {
      state.source = els.source.value;
      syncControls();
      writeStateToUrl();
      renderEvents();
    });

    els.sort.addEventListener('change', () => {
      state.sort = SORTS.includes(els.sort.value) ? els.sort.value : 'date';
      syncControls();
      writeStateToUrl();
      renderEvents();
    });

    els.reset.addEventListener('click', resetAllFilters);

    els.emptyReset.addEventListener('click', () => {
      const action = els.emptyReset.dataset.action;
      if (action === 'sources') {
        const sources = $('zrodla');
        if (sources) sources.scrollIntoView({ behavior: 'smooth', block: 'start' });
      } else if (action === 'reload') {
        window.location.reload();
      } else {
        resetAllFilters();
      }
    });

    els.grid.addEventListener('click', (event) => {
      const button = event.target.closest('[data-ics]');
      if (!button) return;
      const target = EVENTS_BY_ID.get(button.dataset.ics);
      if (target) downloadIcs(target);
    });
  }

  async function init() {
    todayKey = getTodayKey();
    readStateFromUrl();
    syncControls();
    bindEvents();

    try {
      const { payload, label } = await fetchData();
      DATA = prepareData(payload);
      EVENTS = DATA.events;
      EVENTS_BY_ID = new Map(EVENTS.map((event) => [event.id, event]));
      populateSourceFilter();
      syncControls();
      renderStats();
      renderSources();
      renderEvents();
      if (label) {
        document.documentElement.dataset.dataSource = label;
      }
    } catch (error) {
      console.error('[Miasto Rozmów] Błąd wczytywania danych:', error);
      renderLoadError();
    }
  }

  init();
})();
