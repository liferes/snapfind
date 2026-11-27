(() => {
  const ALLOWED_LIMITS = [24, 60, 120];
  const DEFAULT_LIMIT = 60;

  const searchInput = document.getElementById("search-input");
  const statusLine = document.getElementById("status-line");
  const liveBtn = document.getElementById("live-btn");
  const rescanBtn = document.getElementById("rescan-btn");
  const noticeBar = document.getElementById("notice-bar");
  const grid = document.getElementById("grid");
  const emptyState = document.getElementById("empty-state");

  const pager = document.getElementById("pager");
  const pagerInfo = document.getElementById("pager-info");
  const prevPageBtn = document.getElementById("prev-page-btn");
  const pageLabel = document.getElementById("page-label");
  const nextPageBtn = document.getElementById("next-page-btn");
  const limitSelect = document.getElementById("limit-select");

  const lightbox = document.getElementById("lightbox");
  const lbImg = document.getElementById("lb-img");
  const lbName = document.getElementById("lb-name");
  const lbMeta = document.getElementById("lb-meta");
  const lbText = document.getElementById("lb-text");
  const lbError = document.getElementById("lb-error");
  const lbPrev = document.getElementById("lb-prev");
  const lbNext = document.getElementById("lb-next");
  const lbClose = document.getElementById("lb-close");
  const lbOpen = document.getElementById("lb-open");
  const lbReveal = document.getElementById("lb-reveal");
  const lbCopy = document.getElementById("lb-copy");

  let currentResults = [];
  let selectedIndex = -1;
  let activeItem = null;
  let currentPage = 1;
  let currentLimit = DEFAULT_LIMIT;
  let lastMatchTotal = 0;
  let lastHasMore = false;
  let lastGridSignature = "";

  let debounceTimer = null;
  let pollTimer = null;
  let sseReconnectTimer = null;
  let noticeTimer = null;
  let searchAbort = null;
  let eventSource = null;

  let liveEnabled = true;
  let wasIndexing = false;
  let lastRevision = null;

  function parseUrlState() {
    const params = new URLSearchParams(window.location.search);
    const q = params.get("q") || "";
    const rawPage = parseInt(params.get("page") || "1", 10);
    const rawLimit = parseInt(params.get("limit") || String(DEFAULT_LIMIT), 10);
    const page = Number.isFinite(rawPage) && rawPage >= 1 ? rawPage : 1;
    const limit = ALLOWED_LIMITS.includes(rawLimit) ? rawLimit : DEFAULT_LIMIT;
    return { q, page, limit };
  }

  function syncUrl(q, page, limit) {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (page > 1) params.set("page", String(page));
    if (limit !== DEFAULT_LIMIT) params.set("limit", String(limit));
    const qs = params.toString();
    const target = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
    const current = `${window.location.pathname}${window.location.search}`;
    if (target !== current) {
      window.history.replaceState(null, "", target);
    }
  }

  function showNotice(message, isError = false) {
    clearTimeout(noticeTimer);
    if (!message) {
      noticeBar.hidden = true;
      noticeBar.textContent = "";
      noticeBar.classList.remove("is-error");
      return;
    }
    noticeBar.textContent = message;
    noticeBar.classList.toggle("is-error", isError);
    noticeBar.hidden = false;
    noticeTimer = setTimeout(() => {
      noticeBar.hidden = true;
    }, 5000);
  }

  function showLightboxError(message) {
    if (!message) {
      lbError.hidden = true;
      lbError.textContent = "";
      return;
    }
    lbError.textContent = message;
    lbError.hidden = false;
  }

  function formatDate(ts) {
    if (!ts) return "";
    const d = new Date(ts * 1000);
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const dd = String(d.getDate()).padStart(2, "0");
    const hh = String(d.getHours()).padStart(2, "0");
    const min = String(d.getMinutes()).padStart(2, "0");
    return `${yyyy}-${mm}-${dd} ${hh}:${min}`;
  }

  function formatAgo(ts) {
    if (!ts) return "never";
    const diff = Math.max(0, Math.floor(Date.now() / 1000 - ts));
    if (diff < 60) return "just now";
    if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)} hr ago`;
    return `${Math.floor(diff / 86400)} d ago`;
  }

  function renderHighlighted(container, text, ranges) {
    container.textContent = "";
    if (!text) return;
    if (!ranges || ranges.length === 0) {
      container.textContent = text;
      return;
    }
    let pos = 0;
    for (const [start, end] of ranges) {
      if (start > pos) {
        container.appendChild(document.createTextNode(text.slice(pos, start)));
      }
      const mark = document.createElement("mark");
      mark.textContent = text.slice(start, end);
      container.appendChild(mark);
      pos = end;
    }
    if (pos < text.length) {
      container.appendChild(document.createTextNode(text.slice(pos)));
    }
  }

  function findRangesInFullText(text, query) {
    const terms = query.trim().split(/\s+/).filter(Boolean);
    if (!text || terms.length === 0) return [];
    const escaped = terms.map((t) => t.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    const re = new RegExp(escaped.join("|"), "gi");
    const raw = [];
    let m;
    while ((m = re.exec(text)) !== null) {
      raw.push([m.index, m.index + m[0].length]);
      if (raw.length >= 200) break;
    }
    if (raw.length === 0) return [];
    const merged = [raw[0]];
    for (let i = 1; i < raw.length; i++) {
      const [s, e] = raw[i];
      if (s <= merged[merged.length - 1][1]) {
        merged[merged.length - 1][1] = Math.max(merged[merged.length - 1][1], e);
      } else {
        merged.push([s, e]);
      }
    }
    return merged;
  }

  function updateSelection(newIndex, focusCard = false, scrollIntoView = true) {
    const cards = grid.querySelectorAll(".card");
    cards.forEach((c) => {
      c.classList.remove("selected");
      c.setAttribute("aria-selected", "false");
    });
    if (newIndex < 0 || newIndex >= cards.length) {
      selectedIndex = -1;
      return;
    }
    selectedIndex = newIndex;
    const card = cards[selectedIndex];
    card.classList.add("selected");
    card.setAttribute("aria-selected", "true");
    if (focusCard) {
      card.focus({ preventScroll: false });
    } else if (scrollIntoView) {
      card.scrollIntoView({ block: "nearest" });
    }
  }

  function updatePager(data) {
    const matchTotal = Number(data.match_total ?? data.results?.length ?? 0);
    const limit = Number(data.limit || currentLimit);
    const offset = Number(data.offset || 0);
    const count = (data.results || []).length;
    lastMatchTotal = matchTotal;
    lastHasMore = Boolean(data.has_more);

    if (matchTotal === 0) {
      pager.hidden = true;
      return;
    }

    const totalPages = Math.max(1, Math.ceil(matchTotal / limit));
    const startItem = offset + 1;
    const endItem = offset + count;

    pager.hidden = false;
    pagerInfo.textContent = count > 0
      ? `Showing ${startItem}-${endItem} of ${matchTotal}`
      : `0 of ${matchTotal}`;
    pageLabel.textContent = `Page ${currentPage} / ${totalPages}`;
    prevPageBtn.disabled = currentPage <= 1;
    nextPageBtn.disabled = !lastHasMore;
    limitSelect.value = String(limit);
  }

  function computeSignature(data) {
    const items = (data.results || [])
      .map((r) => `${r.id}:${r.mtime}:${r.snippet}`)
      .join("|");
    return `${data.query || ""}::${data.offset || 0}::${data.limit || currentLimit}::${data.match_total || 0}::${items}`;
  }

  function renderGrid(data, { preserveView = false } = {}) {
    const sig = computeSignature(data);
    updatePager(data);

    if (preserveView && sig === lastGridSignature) {
      return;
    }
    lastGridSignature = sig;

    const prevSelectedId =
      selectedIndex >= 0 && currentResults[selectedIndex]
        ? currentResults[selectedIndex].id
        : null;
    const prevScrollY = preserveView ? window.scrollY : 0;

    currentResults = data.results || [];
    selectedIndex = -1;
    grid.textContent = "";

    if (currentResults.length === 0) {
      emptyState.hidden = false;
      const q = (data.query || "").trim();
      if (data.total === 0) {
        emptyState.textContent = "No screenshots indexed yet. Click Rescan or run snapfind add-folder <path>.";
      } else if (q) {
        emptyState.textContent = `No matches for "${q}".`;
      } else {
        emptyState.textContent = "No screenshots found.";
      }
      return;
    }

    emptyState.hidden = true;
    const frag = document.createDocumentFragment();
    currentResults.forEach((item, idx) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "card";
      card.setAttribute("role", "listitem");
      card.dataset.index = String(idx);
      card.dataset.id = String(item.id);

      const frame = document.createElement("div");
      frame.className = "thumb-frame";
      const img = document.createElement("img");
      img.loading = "lazy";
      img.alt = item.name;
      img.src = `/api/thumb?id=${item.id}&v=${Math.floor(item.mtime || 0)}`;
      frame.appendChild(img);

      const body = document.createElement("div");
      body.className = "card-body";

      const meta = document.createElement("div");
      meta.className = "card-meta";
      const nameEl = document.createElement("span");
      nameEl.className = "card-name";
      nameEl.textContent = item.name;
      const dateEl = document.createElement("span");
      dateEl.className = "card-date";
      dateEl.textContent = formatDate(item.mtime);
      meta.append(nameEl, dateEl);

      const snippetEl = document.createElement("div");
      snippetEl.className = "card-snippet";
      if (item.snippet) {
        renderHighlighted(snippetEl, item.snippet, item.matches);
      } else {
        snippetEl.textContent = "(no text recognized)";
      }

      body.append(meta, snippetEl);
      card.append(frame, body);
      card.addEventListener("click", () => {
        updateSelection(idx);
        openLightbox(item.id, item);
      });
      frag.appendChild(card);
    });
    grid.appendChild(frag);

    if (prevSelectedId !== null) {
      const newIdx = currentResults.findIndex((r) => r.id === prevSelectedId);
      if (newIdx >= 0) {
        updateSelection(newIdx, false, !preserveView);
      }
    }
    if (preserveView) {
      window.scrollTo(0, prevScrollY);
    }

    if (!lightbox.hidden && activeItem) {
      const updated = currentResults.find((r) => r.id === activeItem.id);
      if (updated && updated.mtime !== activeItem.mtime) {
        openLightbox(updated.id, updated);
      } else {
        updateLightboxNavButtons();
      }
    }
  }

  async function runSearch(query, { page = currentPage, limit = currentLimit, preserveView = false, updateUrl = true } = {}) {
    currentPage = Math.max(1, page);
    currentLimit = ALLOWED_LIMITS.includes(limit) ? limit : DEFAULT_LIMIT;
    if (updateUrl) {
      syncUrl(query, currentPage, currentLimit);
    }

    if (searchAbort) {
      searchAbort.abort();
    }
    searchAbort = new AbortController();

    const offset = (currentPage - 1) * currentLimit;
    const url = `/api/search?q=${encodeURIComponent(query)}&limit=${currentLimit}&offset=${offset}`;
    let res;
    try {
      res = await fetch(url, { signal: searchAbort.signal });
    } catch (err) {
      if (err && err.name === "AbortError") return;
      showNotice("Couldn't reach snapfind server.", true);
      return;
    }
    if (!res.ok) {
      showNotice(`Search failed (HTTP ${res.status}).`, true);
      return;
    }
    const data = await res.json();
    const matchTotal = Number(data.match_total ?? 0);
    if (currentPage > 1 && (data.results || []).length === 0 && matchTotal > 0) {
      const clamped = Math.max(1, Math.ceil(matchTotal / currentLimit));
      return runSearch(query, { page: clamped, limit: currentLimit, preserveView, updateUrl });
    }
    renderGrid(data, { preserveView });
  }

  function applyStatus(st, fromEvent = false) {
    if (!st) return;
    const revChanged = lastRevision !== null && st.revision !== undefined && st.revision !== lastRevision;
    if (st.revision !== undefined) {
      lastRevision = st.revision;
    }

    if (st.indexing) {
      wasIndexing = true;
      rescanBtn.disabled = true;
      rescanBtn.textContent = "Scanning...";
      const p = st.progress || { done: 0, total: 0 };
      if (p.total > 0) {
        statusLine.textContent = `Scanning ${p.done}/${p.total} screenshots...`;
      } else {
        statusLine.textContent = "Scanning screenshots...";
      }
    } else {
      rescanBtn.disabled = false;
      rescanBtn.textContent = "Rescan";
      const noun = st.total === 1 ? "screenshot" : "screenshots";
      const watchTag = st.watching ? " · watching" : "";
      statusLine.textContent = `${st.total} ${noun} indexed · updated ${formatAgo(st.last_indexed_at)}${watchTag}`;
      const finishedIndex = wasIndexing;
      wasIndexing = false;
      if (liveEnabled && (revChanged || finishedIndex || fromEvent)) {
        runSearch(searchInput.value, { preserveView: true, updateUrl: false });
      }
    }
  }

  async function refreshStatus() {
    try {
      const res = await fetch("/api/status");
      if (!res.ok) return;
      const st = await res.json();
      applyStatus(st, false);
      if (liveEnabled) {
        schedulePoll(st.indexing ? 900 : 5000);
      }
    } catch {
      if (liveEnabled) {
        schedulePoll(5000);
      }
    }
  }

  function schedulePoll(ms) {
    clearTimeout(pollTimer);
    if (!liveEnabled) return;
    pollTimer = setTimeout(refreshStatus, ms);
  }

  function stopLiveTransport() {
    clearTimeout(pollTimer);
    clearTimeout(sseReconnectTimer);
    if (eventSource) {
      eventSource.close();
      eventSource = null;
    }
  }

  function startLiveTransport() {
    stopLiveTransport();
    if (!liveEnabled) return;

    if (typeof EventSource === "undefined") {
      refreshStatus();
      return;
    }

    eventSource = new EventSource("/api/events");
    eventSource.addEventListener("status", (ev) => {
      try {
        applyStatus(JSON.parse(ev.data), false);
      } catch {
      }
    });
    eventSource.addEventListener("update", (ev) => {
      try {
        applyStatus(JSON.parse(ev.data), true);
      } catch {
      }
    });
    eventSource.onerror = () => {
      if (eventSource) {
        eventSource.close();
        eventSource = null;
      }
      if (!liveEnabled) return;
      refreshStatus();
      clearTimeout(sseReconnectTimer);
      sseReconnectTimer = setTimeout(() => {
        if (liveEnabled && !eventSource) {
          startLiveTransport();
        }
      }, 15000);
    };
  }

  function updateLiveButton() {
    liveBtn.classList.toggle("is-live", liveEnabled);
    liveBtn.setAttribute("aria-pressed", String(liveEnabled));
    liveBtn.textContent = liveEnabled ? "Live" : "Paused";
  }

  function updateLightboxNavButtons() {
    if (lightbox.hidden || !activeItem) return;
    const idx = currentResults.findIndex((r) => r.id === activeItem.id);
    lbPrev.disabled = idx <= 0;
    lbNext.disabled = idx < 0 || idx >= currentResults.length - 1;
  }

  async function openLightbox(id, previewItem = null) {
    showLightboxError("");
    const reqItem = previewItem || currentResults.find((r) => r.id === id) || null;
    if (reqItem) {
      activeItem = reqItem;
      lbImg.src = `/api/image?id=${reqItem.id}&v=${Math.floor(reqItem.mtime || 0)}`;
      lbImg.alt = reqItem.name;
      lbName.textContent = reqItem.name;
      const dims = reqItem.width && reqItem.height ? `${reqItem.width}x${reqItem.height} · ` : "";
      lbMeta.textContent = `${dims}${formatDate(reqItem.mtime)}`;
      lbText.textContent = "Loading text...";
      lbCopy.textContent = "Copy text";
      lightbox.hidden = false;
      updateLightboxNavButtons();
      lightbox.focus({ preventScroll: true });
    }

    let res;
    try {
      res = await fetch(`/api/item?id=${id}`);
    } catch {
      showLightboxError("Failed to load screenshot details.");
      return;
    }
    if (!res.ok) {
      showLightboxError(`Failed to load screenshot details (HTTP ${res.status}).`);
      return;
    }
    const item = await res.json();
    if (lightbox.hidden || (activeItem && activeItem.id !== item.id)) return;
    activeItem = item;
    if (!reqItem) {
      lbImg.src = `/api/image?id=${item.id}&v=${Math.floor(item.mtime || 0)}`;
      lbImg.alt = item.name;
      lbName.textContent = item.name;
      const dims = item.width && item.height ? `${item.width}x${item.height} · ` : "";
      lbMeta.textContent = `${dims}${formatDate(item.mtime)}`;
      lbCopy.textContent = "Copy text";
      lightbox.hidden = false;
      updateLightboxNavButtons();
      lightbox.focus({ preventScroll: true });
    }

    const ranges = findRangesInFullText(item.text || "", searchInput.value);
    if (item.text) {
      renderHighlighted(lbText, item.text, ranges);
    } else {
      lbText.textContent = item.error ? `OCR error: ${item.error}` : "(no text recognized)";
    }
  }

  function stepLightbox(delta) {
    if (lightbox.hidden || currentResults.length === 0) return;
    const curIdx = activeItem
      ? currentResults.findIndex((r) => r.id === activeItem.id)
      : selectedIndex;
    const nextIdx = curIdx + delta;
    if (nextIdx < 0 || nextIdx >= currentResults.length) return;
    updateSelection(nextIdx, false, true);
    const target = currentResults[nextIdx];
    openLightbox(target.id, target);
  }

  function closeLightbox() {
    lightbox.hidden = true;
    lbImg.src = "";
    activeItem = null;
    showLightboxError("");
    if (selectedIndex >= 0) {
      const card = grid.querySelectorAll(".card")[selectedIndex];
      if (card) card.focus();
    }
  }

  async function postAction(url, { inLightbox = false } = {}) {
    try {
      const res = await fetch(url, { method: "POST" });
      if (!res.ok) {
        let msg = `Request failed (HTTP ${res.status}).`;
        try {
          const body = await res.json();
          if (body && body.error) msg = `${body.error} (HTTP ${res.status})`;
        } catch {
        }
        if (inLightbox) {
          showLightboxError(msg);
        } else {
          showNotice(msg, true);
        }
        return null;
      }
      if (inLightbox) {
        showLightboxError("");
      }
      return await res.json();
    } catch {
      const msg = "Couldn't reach snapfind server.";
      if (inLightbox) {
        showLightboxError(msg);
      } else {
        showNotice(msg, true);
      }
      return null;
    }
  }

  function gridColumns() {
    const style = window.getComputedStyle(grid);
    const cols = style.gridTemplateColumns.split(" ").filter(Boolean).length;
    return Math.max(1, cols);
  }

  function goToPage(page) {
    const next = Math.max(1, page);
    if (next === currentPage) return;
    runSearch(searchInput.value, { page: next, limit: currentLimit });
    window.scrollTo(0, 0);
  }

  searchInput.addEventListener("input", () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      runSearch(searchInput.value, { page: 1, limit: currentLimit });
    }, 150);
  });

  liveBtn.addEventListener("click", () => {
    liveEnabled = !liveEnabled;
    updateLiveButton();
    if (liveEnabled) {
      startLiveTransport();
      runSearch(searchInput.value, { preserveView: true, updateUrl: false });
    } else {
      stopLiveTransport();
    }
  });

  rescanBtn.addEventListener("click", async () => {
    const data = await postAction("/api/reindex");
    if (data !== null) {
      refreshStatus();
    }
  });

  prevPageBtn.addEventListener("click", () => {
    if (currentPage > 1) {
      goToPage(currentPage - 1);
    }
  });

  nextPageBtn.addEventListener("click", () => {
    if (lastHasMore) {
      goToPage(currentPage + 1);
    }
  });

  limitSelect.addEventListener("change", () => {
    const parsed = parseInt(limitSelect.value, 10);
    const nextLimit = ALLOWED_LIMITS.includes(parsed) ? parsed : DEFAULT_LIMIT;
    runSearch(searchInput.value, { page: 1, limit: nextLimit });
    window.scrollTo(0, 0);
  });

  window.addEventListener("popstate", () => {
    const st = parseUrlState();
    searchInput.value = st.q;
    runSearch(st.q, { page: st.page, limit: st.limit, updateUrl: false });
  });

  lightbox.addEventListener("click", (e) => {
    if (e.target && e.target.dataset && e.target.dataset.close) {
      closeLightbox();
    }
  });
  lbClose.addEventListener("click", closeLightbox);
  lbPrev.addEventListener("click", () => stepLightbox(-1));
  lbNext.addEventListener("click", () => stepLightbox(1));

  lbOpen.addEventListener("click", async () => {
    if (!activeItem) return;
    await postAction(`/api/open?id=${activeItem.id}`, { inLightbox: true });
  });

  lbReveal.addEventListener("click", async () => {
    if (!activeItem) return;
    await postAction(`/api/reveal?id=${activeItem.id}`, { inLightbox: true });
  });

  lbCopy.addEventListener("click", async () => {
    if (!activeItem) return;
    const text = activeItem.text || "";
    try {
      await navigator.clipboard.writeText(text);
      lbCopy.textContent = "Copied";
      setTimeout(() => {
        lbCopy.textContent = "Copy text";
      }, 1400);
    } catch {
      lbCopy.textContent = "Copy failed";
    }
  });

  document.addEventListener("keydown", (e) => {
    if (!lightbox.hidden) {
      if (e.key === "Escape") {
        e.preventDefault();
        closeLightbox();
      } else if (e.key === "ArrowLeft") {
        e.preventDefault();
        stepLightbox(-1);
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        stepLightbox(1);
      }
      return;
    }

    const active = document.activeElement;
    const inSearch = active === searchInput;
    const inSelect = active === limitSelect;

    if (e.key === "/" && !inSearch && !inSelect) {
      e.preventDefault();
      e.stopPropagation();
      setTimeout(() => {
        searchInput.focus();
        searchInput.select();
      }, 0);
      return;
    }

    if (e.key === "Escape" && inSearch) {
      if (searchInput.value) {
        searchInput.value = "";
        runSearch("", { page: 1, limit: currentLimit });
      } else {
        searchInput.blur();
      }
      return;
    }

    if (!inSearch && !inSelect) {
      if (e.key === "[" && currentPage > 1) {
        e.preventDefault();
        goToPage(currentPage - 1);
        return;
      }
      if (e.key === "]" && lastHasMore) {
        e.preventDefault();
        goToPage(currentPage + 1);
        return;
      }
    }

    if (currentResults.length === 0) return;

    const cols = gridColumns();
    if (e.key === "ArrowRight") {
      if (inSearch && searchInput.selectionStart !== searchInput.value.length) return;
      e.preventDefault();
      updateSelection(Math.min(currentResults.length - 1, selectedIndex < 0 ? 0 : selectedIndex + 1), true);
    } else if (e.key === "ArrowLeft") {
      if (inSearch) return;
      e.preventDefault();
      updateSelection(Math.max(0, selectedIndex <= 0 ? 0 : selectedIndex - 1), true);
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      const next = selectedIndex < 0 ? 0 : Math.min(currentResults.length - 1, selectedIndex + cols);
      updateSelection(next, true);
    } else if (e.key === "ArrowUp") {
      if (inSearch) return;
      e.preventDefault();
      const prev = selectedIndex - cols;
      if (prev < 0) {
        updateSelection(-1);
        searchInput.focus();
      } else {
        updateSelection(prev, true);
      }
    } else if (e.key === "Enter" && !inSearch && !inSelect) {
      const focusedCard = active && active.closest ? active.closest(".card") : null;
      const idx = selectedIndex >= 0 ? selectedIndex : (focusedCard ? Number(focusedCard.dataset.index) : -1);
      if (idx >= 0 && currentResults[idx]) {
        e.preventDefault();
        e.stopPropagation();
        updateSelection(idx);
        openLightbox(currentResults[idx].id, currentResults[idx]);
      }
    }
  });

  const initial = parseUrlState();
  searchInput.value = initial.q;
  currentPage = initial.page;
  currentLimit = initial.limit;
  limitSelect.value = String(initial.limit);
  updateLiveButton();
  startLiveTransport();
  runSearch(initial.q, { page: initial.page, limit: initial.limit, updateUrl: false });
})();
