(() => {
  const ALLOWED_LIMITS = [24, 60, 120];
  const DEFAULT_LIMIT = 60;
  const DENSITY_KEY = "snapfind-density";
  const THEME_KEY = "snapfind-theme";
  const DESKTOP_INSPECTOR_MIN_W = 860;
  const KIND_LABELS = {
    url: "Link",
    email: "Email",
    path: "Path",
    code: "Code",
  };
  const FAVICON_DARK =
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect x='1' y='1' width='30' height='30' rx='7' fill='%23181c24' stroke='%232f384a' stroke-width='1.5'/%3E%3Cpath d='M7 11.5V7h4.5M20.5 7H25v4.5M7 20.5V25h4.5M20.5 25H25v-4.5' fill='none' stroke='%234da6ff' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='16' cy='16' r='3.2' fill='%234da6ff'/%3E%3C/svg%3E";
  const FAVICON_LIGHT =
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect x='1' y='1' width='30' height='30' rx='7' fill='%23ffffff' stroke='%23cbd5e1' stroke-width='1.5'/%3E%3Cpath d='M7 11.5V7h4.5M20.5 7H25v4.5M7 20.5V25h4.5M20.5 25H25v-4.5' fill='none' stroke='%232563eb' stroke-width='2.5' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='16' cy='16' r='3.2' fill='%232563eb'/%3E%3C/svg%3E";

  const appFavicon = document.getElementById("app-favicon");
  const appShell = document.getElementById("app-shell");
  const searchInput = document.getElementById("search-input");
  const resultBadge = document.getElementById("result-badge");
  const clearSearchBtn = document.getElementById("clear-search");
  const dateFilters = document.getElementById("date-filters");
  const folderList = document.getElementById("folder-list");
  const densityToggle = document.getElementById("density-toggle");
  const versionBtn = document.getElementById("version-btn");
  const themeBtn = document.getElementById("theme-btn");
  const helpBtn = document.getElementById("help-btn");
  const statusCount = document.getElementById("status-count");
  const statusUpdated = document.getElementById("status-updated");
  const statusWatch = document.getElementById("status-watch");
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

  const inspector = document.getElementById("inspector");
  const insName = document.getElementById("ins-name");
  const insDims = document.getElementById("ins-dims");
  const insDate = document.getElementById("ins-date");
  const insExpand = document.getElementById("ins-expand");
  const insClose = document.getElementById("ins-close");
  const insPreviewBtn = document.getElementById("ins-preview-btn");
  const insImg = document.getElementById("ins-img");
  const insCopyImg = document.getElementById("ins-copy-img");
  const insCopy = document.getElementById("ins-copy");
  const insOpen = document.getElementById("ins-open");
  const insReveal = document.getElementById("ins-reveal");
  const insError = document.getElementById("ins-error");
  const insEntitiesWrap = document.getElementById("ins-entities-wrap");
  const insEntities = document.getElementById("ins-entities");
  const insText = document.getElementById("ins-text");

  const lightbox = document.getElementById("lightbox");
  const lbMedia = document.getElementById("lb-media");
  const lbZoom = document.getElementById("lb-zoom");
  const lbCounter = document.getElementById("lb-counter");
  const lbImg = document.getElementById("lb-img");
  const lbName = document.getElementById("lb-name");
  const lbDims = document.getElementById("lb-dims");
  const lbDate = document.getElementById("lb-date");
  const lbText = document.getElementById("lb-text");
  const lbError = document.getElementById("lb-error");
  const lbEntitiesWrap = document.getElementById("lb-entities-wrap");
  const lbEntities = document.getElementById("lb-entities");
  const lbPrev = document.getElementById("lb-prev");
  const lbNext = document.getElementById("lb-next");
  const lbClose = document.getElementById("lb-close");
  const lbOpen = document.getElementById("lb-open");
  const lbReveal = document.getElementById("lb-reveal");
  const lbCopy = document.getElementById("lb-copy");
  const lbCopyImg = document.getElementById("lb-copy-img");

  const infoModal = document.getElementById("info-modal");
  const infoClose = document.getElementById("info-close");

  let currentResults = [];
  let selectedIndex = -1;
  let activeItem = null;
  let inspectedItem = null;
  let currentPage = 1;
  let currentLimit = DEFAULT_LIMIT;
  let currentDays = "";
  let currentFolder = "";
  let currentDensity = "normal";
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
  let returnFocusEl = null;
  let currentTheme = "dark";

  function loadTheme() {
    try {
      const saved = window.localStorage.getItem(THEME_KEY);
      return saved === "light" ? "light" : "dark";
    } catch {
      return "dark";
    }
  }

  function applyTheme(theme) {
    currentTheme = theme === "light" ? "light" : "dark";
    if (currentTheme === "light") {
      document.documentElement.dataset.theme = "light";
      themeBtn.textContent = "Dark";
    } else {
      delete document.documentElement.dataset.theme;
      themeBtn.textContent = "Light";
    }
    if (appFavicon) {
      appFavicon.href = currentTheme === "light" ? FAVICON_LIGHT : FAVICON_DARK;
    }
    try {
      window.localStorage.setItem(THEME_KEY, currentTheme);
    } catch {
    }
  }

  function loadDensity() {
    try {
      const saved = window.localStorage.getItem(DENSITY_KEY);
      return saved === "dense" ? "dense" : "normal";
    } catch {
      return "normal";
    }
  }

  function applyDensity(density) {
    currentDensity = density === "dense" ? "dense" : "normal";
    grid.classList.toggle("is-dense", currentDensity === "dense");
    densityToggle.querySelectorAll(".seg-btn").forEach((btn) => {
      const active = btn.dataset.density === currentDensity;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    try {
      window.localStorage.setItem(DENSITY_KEY, currentDensity);
    } catch {
    }
  }

  function parseUrlState() {
    const params = new URLSearchParams(window.location.search);
    const q = params.get("q") || "";
    const rawPage = parseInt(params.get("page") || "1", 10);
    const rawLimit = parseInt(params.get("limit") || String(DEFAULT_LIMIT), 10);
    const rawDays = (params.get("days") || "").trim().toLowerCase();
    const days = ["", "today", "7", "30"].includes(rawDays) ? rawDays : "";
    const folder = params.get("folder") || "";
    const page = Number.isFinite(rawPage) && rawPage >= 1 ? rawPage : 1;
    const limit = ALLOWED_LIMITS.includes(rawLimit) ? rawLimit : DEFAULT_LIMIT;
    return { q, page, limit, days, folder };
  }

  function syncUrl(q, page, limit, days, folder) {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (days) params.set("days", days);
    if (folder) params.set("folder", folder);
    if (page > 1) params.set("page", String(page));
    if (limit !== DEFAULT_LIMIT) params.set("limit", String(limit));
    const qs = params.toString();
    const target = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
    const current = `${window.location.pathname}${window.location.search}`;
    if (target !== current) {
      window.history.replaceState(null, "", target);
    }
  }

  function updateFilterControls() {
    dateFilters.querySelectorAll(".nav-item").forEach((btn) => {
      const active = (btn.dataset.days || "") === currentDays;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    folderList.querySelectorAll(".nav-item").forEach((btn) => {
      const active = (btn.dataset.folder || "") === currentFolder;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    clearSearchBtn.hidden = searchInput.value.length === 0;
  }

  function syncFolderOptions(folders) {
    if (!Array.isArray(folders)) return;
    folderList.textContent = "";

    const makeBtn = (value, label, titleText) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "nav-item";
      btn.dataset.folder = value;
      btn.textContent = label;
      if (titleText) btn.title = titleText;
      const active = value === currentFolder;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
      return btn;
    };

    folderList.appendChild(makeBtn("", "All folders", ""));
    const seen = new Set([""]);

    folders.forEach((f) => {
      if (seen.has(f)) return;
      seen.add(f);
      const parts = f.replace(/[\\/]+$/, "").split(/[\\/]/);
      const label = parts[parts.length - 1] || f;
      folderList.appendChild(makeBtn(f, label, f));
    });

    if (currentFolder && !seen.has(currentFolder)) {
      const parts = currentFolder.replace(/[\\/]+$/, "").split(/[\\/]/);
      const label = parts[parts.length - 1] || currentFolder;
      folderList.appendChild(makeBtn(currentFolder, label, currentFolder));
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

  function showError(targetEl, message) {
    if (!message) {
      targetEl.hidden = true;
      targetEl.textContent = "";
      return;
    }
    targetEl.textContent = message;
    targetEl.hidden = false;
  }

  function formatFullDate(ts) {
    if (!ts) return "";
    const d = new Date(ts * 1000);
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const dd = String(d.getDate()).padStart(2, "0");
    const hh = String(d.getHours()).padStart(2, "0");
    const min = String(d.getMinutes()).padStart(2, "0");
    return `${yyyy}-${mm}-${dd} ${hh}:${min}`;
  }

  function formatCardTime(ts, groupedByDay) {
    if (!ts) return "";
    const d = new Date(ts * 1000);
    const hh = String(d.getHours()).padStart(2, "0");
    const min = String(d.getMinutes()).padStart(2, "0");
    if (groupedByDay) {
      return `${hh}:${min}`;
    }
    const now = new Date();
    const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    if (d.getFullYear() === now.getFullYear()) {
      return `${months[d.getMonth()]} ${d.getDate()}`;
    }
    return `${months[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}`;
  }

  function dateGroupInfo(ts) {
    const d = new Date(ts * 1000);
    const now = new Date();
    const dayStart = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    const diffDays = Math.round((todayStart - dayStart) / 86400000);

    const key = `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
    if (diffDays === 0) return { key, label: "Today" };
    if (diffDays === 1) return { key, label: "Yesterday" };
    const months = [
      "January", "February", "March", "April", "May", "June",
      "July", "August", "September", "October", "November", "December",
    ];
    if (d.getFullYear() === now.getFullYear()) {
      return { key, label: `${months[d.getMonth()]} ${d.getDate()}` };
    }
    return { key, label: `${months[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}` };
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

    const q = (data.query || "").trim();
    if (matchTotal > 0 || q) {
      resultBadge.hidden = false;
      const word = q ? (matchTotal === 1 ? "hit" : "hits") : (matchTotal === 1 ? "item" : "items");
      resultBadge.textContent = `${matchTotal} ${word}`;
    } else {
      resultBadge.hidden = true;
    }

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
    return `${data.query || ""}::${data.days || ""}::${data.folder || ""}::${data.offset || 0}::${data.limit || currentLimit}::${data.match_total || 0}::${items}`;
  }

  function createCardElement(item, idx, groupedByDay) {
    const card = document.createElement("article");
    card.className = "card";
    card.tabIndex = 0;
    card.setAttribute("role", "listitem");
    card.dataset.index = String(idx);
    card.dataset.id = String(item.id);

    const frame = document.createElement("div");
    frame.className = "thumb-frame";
    const img = document.createElement("img");
    img.loading = "lazy";
    img.alt = item.name;
    img.src = `/api/thumb?id=${item.id}&v=${Math.floor(item.mtime || 0)}`;

    const actions = document.createElement("div");
    actions.className = "card-actions";

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "card-act-btn card-copy-btn";
    copyBtn.textContent = "Copy";
    copyBtn.title = `Copy ${item.name} image`;
    copyBtn.setAttribute("aria-label", `Copy ${item.name} image`);
    copyBtn.addEventListener("click", async (e) => {
      e.stopPropagation();
      copyBtn.disabled = true;
      const res = await postAction(`/api/copy-image?id=${item.id}`);
      copyBtn.disabled = false;
      if (res && res.ok) {
        copyBtn.textContent = "Copied";
        setTimeout(() => {
          copyBtn.textContent = "Copy";
        }, 1200);
      }
    });

    const expandBtn = document.createElement("button");
    expandBtn.type = "button";
    expandBtn.className = "card-act-btn";
    expandBtn.textContent = "Expand";
    expandBtn.title = `Open ${item.name} full screen`;
    expandBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      updateSelection(idx);
      openLightbox(item.id, item);
    });

    actions.append(copyBtn, expandBtn);
    frame.append(img, actions);

    const body = document.createElement("div");
    body.className = "card-body";

    const meta = document.createElement("div");
    meta.className = "card-meta";
    const nameEl = document.createElement("span");
    nameEl.className = "card-name";
    nameEl.textContent = item.name;
    const dateEl = document.createElement("span");
    dateEl.className = "card-date";
    dateEl.textContent = formatCardTime(item.mtime, groupedByDay);
    dateEl.title = formatFullDate(item.mtime);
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

    card.addEventListener("click", (e) => {
      if (e.target && e.target.closest && e.target.closest(".card-actions")) {
        return;
      }
      updateSelection(idx);
      if (window.innerWidth >= DESKTOP_INSPECTOR_MIN_W) {
        openInspector(item.id, item);
      } else {
        openLightbox(item.id, item);
      }
    });
    card.addEventListener("dblclick", (e) => {
      if (e.target && e.target.closest && e.target.closest(".card-actions")) {
        return;
      }
      updateSelection(idx);
      openLightbox(item.id, item);
    });

    return card;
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
    const galleryScroll = document.querySelector(".gallery-scroll");
    const prevScrollTop = preserveView && galleryScroll ? galleryScroll.scrollTop : 0;

    currentResults = data.results || [];
    selectedIndex = -1;
    grid.textContent = "";

    const q = (data.query || "").trim();
    if (currentResults.length === 0) {
      emptyState.hidden = false;
      if (data.total === 0) {
        emptyState.textContent = "No screenshots indexed yet. Click Rescan or run snapfind add-folder <path>.";
      } else if (q) {
        emptyState.textContent = `No matches for "${q}".`;
      } else {
        emptyState.textContent = "No screenshots match these filters.";
      }
      return;
    }

    emptyState.hidden = true;
    const frag = document.createDocumentFragment();

    if (!q) {
      const groups = [];
      let curGroup = null;
      currentResults.forEach((item, idx) => {
        const info = dateGroupInfo(item.mtime);
        if (!curGroup || curGroup.key !== info.key) {
          curGroup = { key: info.key, label: info.label, items: [] };
          groups.push(curGroup);
        }
        curGroup.items.push({ item, idx });
      });

      groups.forEach((grp) => {
        const section = document.createElement("section");
        section.className = "date-group";

        const head = document.createElement("div");
        head.className = "date-group-head";
        const title = document.createElement("h2");
        title.className = "date-group-title";
        title.textContent = grp.label;
        const countEl = document.createElement("span");
        countEl.className = "date-group-count";
        countEl.textContent = `${grp.items.length}`;
        head.append(title, countEl);

        const cardGrid = document.createElement("div");
        cardGrid.className = "card-grid";
        cardGrid.setAttribute("role", "list");
        grp.items.forEach(({ item, idx }) => {
          cardGrid.appendChild(createCardElement(item, idx, true));
        });

        section.append(head, cardGrid);
        frag.appendChild(section);
      });
    } else {
      const section = document.createElement("section");
      section.className = "date-group";
      const head = document.createElement("div");
      head.className = "date-group-head";
      const title = document.createElement("h2");
      title.className = "date-group-title";
      const matchTotal = Number(data.match_total ?? currentResults.length);
      title.textContent = `${matchTotal} ${matchTotal === 1 ? "match" : "matches"} for "${q}"`;
      head.appendChild(title);

      const cardGrid = document.createElement("div");
      cardGrid.className = "card-grid";
      cardGrid.setAttribute("role", "list");
      currentResults.forEach((item, idx) => {
        cardGrid.appendChild(createCardElement(item, idx, false));
      });
      section.append(head, cardGrid);
      frag.appendChild(section);
    }

    grid.appendChild(frag);

    if (prevSelectedId !== null) {
      const newIdx = currentResults.findIndex((r) => r.id === prevSelectedId);
      if (newIdx >= 0) {
        updateSelection(newIdx, false, !preserveView);
      }
    }
    if (preserveView && galleryScroll) {
      galleryScroll.scrollTop = prevScrollTop;
    }

    if (!lightbox.hidden && activeItem) {
      const updated = currentResults.find((r) => r.id === activeItem.id);
      if (updated && updated.mtime !== activeItem.mtime) {
        openLightbox(updated.id, updated);
      } else {
        updateLightboxNavButtons();
      }
    }
    if (!inspector.hidden && inspectedItem) {
      const updatedIns = currentResults.find((r) => r.id === inspectedItem.id);
      if (updatedIns && updatedIns.mtime !== inspectedItem.mtime) {
        openInspector(updatedIns.id, updatedIns);
      }
    }
  }

  async function runSearch(
    query,
    {
      page = currentPage,
      limit = currentLimit,
      days = currentDays,
      folder = currentFolder,
      preserveView = false,
      updateUrl = true,
    } = {}
  ) {
    currentPage = Math.max(1, page);
    currentLimit = ALLOWED_LIMITS.includes(limit) ? limit : DEFAULT_LIMIT;
    currentDays = days;
    currentFolder = folder;
    updateFilterControls();
    if (updateUrl) {
      syncUrl(query, currentPage, currentLimit, currentDays, currentFolder);
    }

    if (searchAbort) {
      searchAbort.abort();
    }
    searchAbort = new AbortController();

    const offset = (currentPage - 1) * currentLimit;
    const params = new URLSearchParams({
      q: query,
      limit: String(currentLimit),
      offset: String(offset),
    });
    if (currentDays) params.set("days", currentDays);
    if (currentFolder) params.set("folder", currentFolder);
    const url = `/api/search?${params.toString()}`;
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
      return runSearch(query, {
        page: clamped,
        limit: currentLimit,
        days: currentDays,
        folder: currentFolder,
        preserveView,
        updateUrl,
      });
    }
    renderGrid(data, { preserveView });
  }

  function applyStatus(st, fromEvent = false) {
    if (!st) return;
    if (st.version) {
      versionBtn.textContent = `v${st.version}`;
    }
    if (Array.isArray(st.folders)) {
      syncFolderOptions(st.folders);
    }
    const revChanged = lastRevision !== null && st.revision !== undefined && st.revision !== lastRevision;
    if (st.revision !== undefined) {
      lastRevision = st.revision;
    }

    if (st.indexing) {
      wasIndexing = true;
      rescanBtn.disabled = true;
      rescanBtn.textContent = "Scanning...";
      const p = st.progress || { done: 0, total: 0 };
      statusCount.textContent = p.total > 0
        ? `Scanning ${p.done}/${p.total}...`
        : "Scanning...";
      statusUpdated.textContent = "";
      statusWatch.hidden = !st.watching;
    } else {
      rescanBtn.disabled = false;
      rescanBtn.textContent = "Rescan";
      const noun = st.total === 1 ? "screenshot" : "screenshots";
      statusCount.textContent = `${st.total} ${noun}`;
      statusUpdated.textContent = `Updated ${formatAgo(st.last_indexed_at)}`;
      statusWatch.hidden = !st.watching;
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

  function setLightboxZoom(zoomed) {
    lbMedia.classList.toggle("is-zoomed", zoomed);
    lbZoom.textContent = zoomed ? "Fit screen" : "Actual size";
  }

  function updateLightboxNavButtons() {
    if (lightbox.hidden || !activeItem) return;
    const idx = currentResults.findIndex((r) => r.id === activeItem.id);
    lbPrev.disabled = idx <= 0;
    lbNext.disabled = idx < 0 || idx >= currentResults.length - 1;
    lbCounter.textContent = idx >= 0 ? `${idx + 1} / ${currentResults.length}` : "";
  }

  function renderEntitiesInto(wrapEl, listEl, entities, errorTarget) {
    listEl.textContent = "";
    if (!Array.isArray(entities) || entities.length === 0) {
      wrapEl.hidden = true;
      return;
    }
    wrapEl.hidden = false;
    entities.forEach((ent) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "entity-chip";
      chip.title = `Copy ${ent.value}`;

      const kindEl = document.createElement("span");
      kindEl.className = "entity-kind";
      kindEl.textContent = KIND_LABELS[ent.kind] || ent.kind;

      const valEl = document.createElement("span");
      valEl.className = "entity-val";
      valEl.textContent = ent.value;

      chip.append(kindEl, valEl);
      chip.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(ent.value);
          valEl.textContent = "Copied";
          setTimeout(() => {
            valEl.textContent = ent.value;
          }, 1200);
        } catch {
          showError(errorTarget, "Clipboard write blocked.");
        }
      });
      listEl.appendChild(chip);
    });
  }

  async function openInspector(id, previewItem = null) {
    showError(insError, "");
    renderEntitiesInto(insEntitiesWrap, insEntities, [], insError);
    const reqItem = previewItem || currentResults.find((r) => r.id === id) || null;
    if (reqItem) {
      inspectedItem = reqItem;
      insImg.src = `/api/image?id=${reqItem.id}&v=${Math.floor(reqItem.mtime || 0)}`;
      insImg.alt = reqItem.name;
      insName.textContent = reqItem.name;
      insDims.textContent = reqItem.width && reqItem.height ? `${reqItem.width}x${reqItem.height}` : "";
      insDate.textContent = formatFullDate(reqItem.mtime);
      insText.textContent = "Loading text...";
      insCopy.textContent = "Copy text";
      insCopyImg.textContent = "Copy image";
      inspector.hidden = false;
      appShell.classList.add("has-inspector");
    }

    let res;
    try {
      res = await fetch(`/api/item?id=${id}`);
    } catch {
      showError(insError, "Failed to load screenshot details.");
      return;
    }
    if (!res.ok) {
      showError(insError, `Failed to load screenshot details (HTTP ${res.status}).`);
      return;
    }
    const item = await res.json();
    if (inspector.hidden || (inspectedItem && inspectedItem.id !== item.id)) return;
    inspectedItem = item;
    if (!reqItem) {
      insImg.src = `/api/image?id=${item.id}&v=${Math.floor(item.mtime || 0)}`;
      insImg.alt = item.name;
      insName.textContent = item.name;
      insDims.textContent = item.width && item.height ? `${item.width}x${item.height}` : "";
      insDate.textContent = formatFullDate(item.mtime);
      insCopy.textContent = "Copy text";
      insCopyImg.textContent = "Copy image";
      inspector.hidden = false;
      appShell.classList.add("has-inspector");
    }

    renderEntitiesInto(insEntitiesWrap, insEntities, item.entities || [], insError);
    const ranges = findRangesInFullText(item.text || "", searchInput.value);
    if (item.text) {
      renderHighlighted(insText, item.text, ranges);
    } else {
      insText.textContent = item.error ? `OCR error: ${item.error}` : "(no text recognized)";
    }
  }

  function closeInspector() {
    inspector.hidden = true;
    appShell.classList.remove("has-inspector");
    insImg.src = "";
    inspectedItem = null;
    renderEntitiesInto(insEntitiesWrap, insEntities, [], insError);
    showError(insError, "");
  }

  async function openLightbox(id, previewItem = null) {
    showError(lbError, "");
    renderEntitiesInto(lbEntitiesWrap, lbEntities, [], lbError);
    setLightboxZoom(false);
    const reqItem = previewItem || currentResults.find((r) => r.id === id) || null;
    if (reqItem) {
      activeItem = reqItem;
      lbImg.src = `/api/image?id=${reqItem.id}&v=${Math.floor(reqItem.mtime || 0)}`;
      lbImg.alt = reqItem.name;
      lbName.textContent = reqItem.name;
      lbDims.textContent = reqItem.width && reqItem.height ? `${reqItem.width}x${reqItem.height}` : "";
      lbDate.textContent = formatFullDate(reqItem.mtime);
      lbText.textContent = "Loading text...";
      lbCopy.textContent = "Copy text";
      lbCopyImg.textContent = "Copy image";
      lightbox.hidden = false;
      updateLightboxNavButtons();
      lightbox.focus({ preventScroll: true });
    }

    let res;
    try {
      res = await fetch(`/api/item?id=${id}`);
    } catch {
      showError(lbError, "Failed to load screenshot details.");
      return;
    }
    if (!res.ok) {
      showError(lbError, `Failed to load screenshot details (HTTP ${res.status}).`);
      return;
    }
    const item = await res.json();
    if (lightbox.hidden || (activeItem && activeItem.id !== item.id)) return;
    activeItem = item;
    if (!reqItem) {
      lbImg.src = `/api/image?id=${item.id}&v=${Math.floor(item.mtime || 0)}`;
      lbImg.alt = item.name;
      lbName.textContent = item.name;
      lbDims.textContent = item.width && item.height ? `${item.width}x${item.height}` : "";
      lbDate.textContent = formatFullDate(item.mtime);
      lbCopy.textContent = "Copy text";
      lbCopyImg.textContent = "Copy image";
      lightbox.hidden = false;
      updateLightboxNavButtons();
      lightbox.focus({ preventScroll: true });
    }

    renderEntitiesInto(lbEntitiesWrap, lbEntities, item.entities || [], lbError);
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
    if (!inspector.hidden) {
      openInspector(target.id, target);
    }
  }

  function closeLightbox() {
    lightbox.hidden = true;
    lbImg.src = "";
    activeItem = null;
    setLightboxZoom(false);
    renderEntitiesInto(lbEntitiesWrap, lbEntities, [], lbError);
    showError(lbError, "");
    if (selectedIndex >= 0) {
      const card = grid.querySelectorAll(".card")[selectedIndex];
      if (card) card.focus();
    }
  }

  function openInfoModal() {
    returnFocusEl = document.activeElement;
    infoModal.hidden = false;
    infoModal.focus({ preventScroll: true });
  }

  function closeInfoModal() {
    infoModal.hidden = true;
    if (returnFocusEl && typeof returnFocusEl.focus === "function") {
      returnFocusEl.focus();
    }
    returnFocusEl = null;
  }

  async function postAction(url, { errorTarget = null } = {}) {
    try {
      const res = await fetch(url, { method: "POST" });
      if (!res.ok) {
        let msg = `Request failed (HTTP ${res.status}).`;
        try {
          const body = await res.json();
          if (body && body.error) msg = `${body.error} (HTTP ${res.status})`;
        } catch {
        }
        if (errorTarget) {
          showError(errorTarget, msg);
        } else {
          showNotice(msg, true);
        }
        return null;
      }
      if (errorTarget) {
        showError(errorTarget, "");
      }
      return await res.json();
    } catch {
      const msg = "Couldn't reach snapfind server.";
      if (errorTarget) {
        showError(errorTarget, msg);
      } else {
        showNotice(msg, true);
      }
      return null;
    }
  }

  function gridColumns() {
    const firstGrid = grid.querySelector(".card-grid");
    if (!firstGrid) return 1;
    const style = window.getComputedStyle(firstGrid);
    const cols = style.gridTemplateColumns.split(" ").filter(Boolean).length;
    return Math.max(1, cols);
  }

  function goToPage(page) {
    const next = Math.max(1, page);
    if (next === currentPage) return;
    runSearch(searchInput.value, { page: next, limit: currentLimit });
    const galleryScroll = document.querySelector(".gallery-scroll");
    if (galleryScroll) galleryScroll.scrollTop = 0;
  }

  searchInput.addEventListener("input", () => {
    clearSearchBtn.hidden = searchInput.value.length === 0;
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      runSearch(searchInput.value, { page: 1, limit: currentLimit });
    }, 150);
  });

  clearSearchBtn.addEventListener("click", () => {
    searchInput.value = "";
    clearSearchBtn.hidden = true;
    runSearch("", { page: 1, limit: currentLimit });
    searchInput.focus();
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

  versionBtn.addEventListener("click", openInfoModal);
  themeBtn.addEventListener("click", () => {
    applyTheme(currentTheme === "light" ? "dark" : "light");
  });
  helpBtn.addEventListener("click", openInfoModal);
  infoClose.addEventListener("click", closeInfoModal);
  infoModal.addEventListener("click", (e) => {
    if (e.target && e.target.dataset && e.target.dataset.infoClose) {
      closeInfoModal();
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
    const galleryScroll = document.querySelector(".gallery-scroll");
    if (galleryScroll) galleryScroll.scrollTop = 0;
  });

  dateFilters.addEventListener("click", (e) => {
    const btn = e.target && e.target.closest ? e.target.closest(".nav-item") : null;
    if (!btn) return;
    const nextDays = btn.dataset.days || "";
    if (nextDays === currentDays) return;
    runSearch(searchInput.value, { page: 1, limit: currentLimit, days: nextDays, folder: currentFolder });
  });

  folderList.addEventListener("click", (e) => {
    const btn = e.target && e.target.closest ? e.target.closest(".nav-item") : null;
    if (!btn) return;
    const nextFolder = btn.dataset.folder || "";
    if (nextFolder === currentFolder) return;
    runSearch(searchInput.value, { page: 1, limit: currentLimit, days: currentDays, folder: nextFolder });
  });

  densityToggle.addEventListener("click", (e) => {
    const btn = e.target && e.target.closest ? e.target.closest(".seg-btn") : null;
    if (!btn || !btn.dataset.density) return;
    applyDensity(btn.dataset.density);
  });

  window.addEventListener("popstate", () => {
    const st = parseUrlState();
    searchInput.value = st.q;
    runSearch(st.q, {
      page: st.page,
      limit: st.limit,
      days: st.days,
      folder: st.folder,
      updateUrl: false,
    });
  });

  insClose.addEventListener("click", closeInspector);
  insExpand.addEventListener("click", () => {
    if (inspectedItem) openLightbox(inspectedItem.id, inspectedItem);
  });
  insPreviewBtn.addEventListener("click", () => {
    if (inspectedItem) openLightbox(inspectedItem.id, inspectedItem);
  });
  insOpen.addEventListener("click", async () => {
    if (!inspectedItem) return;
    await postAction(`/api/open?id=${inspectedItem.id}`, { errorTarget: insError });
  });
  insReveal.addEventListener("click", async () => {
    if (!inspectedItem) return;
    await postAction(`/api/reveal?id=${inspectedItem.id}`, { errorTarget: insError });
  });
  insCopy.addEventListener("click", async () => {
    if (!inspectedItem) return;
    try {
      await navigator.clipboard.writeText(inspectedItem.text || "");
      insCopy.textContent = "Copied";
      setTimeout(() => {
        insCopy.textContent = "Copy text";
      }, 1400);
    } catch {
      insCopy.textContent = "Copy failed";
    }
  });
  insCopyImg.addEventListener("click", async () => {
    if (!inspectedItem) return;
    insCopyImg.disabled = true;
    const res = await postAction(`/api/copy-image?id=${inspectedItem.id}`, { errorTarget: insError });
    insCopyImg.disabled = false;
    if (res && res.ok) {
      insCopyImg.textContent = "Image copied";
      setTimeout(() => {
        insCopyImg.textContent = "Copy image";
      }, 1400);
    }
  });

  lightbox.addEventListener("click", (e) => {
    if (e.target && e.target.dataset && e.target.dataset.close) {
      closeLightbox();
    }
  });
  lbClose.addEventListener("click", closeLightbox);
  lbPrev.addEventListener("click", () => stepLightbox(-1));
  lbNext.addEventListener("click", () => stepLightbox(1));
  lbZoom.addEventListener("click", () => setLightboxZoom(!lbMedia.classList.contains("is-zoomed")));
  lbMedia.addEventListener("click", () => setLightboxZoom(!lbMedia.classList.contains("is-zoomed")));

  lbOpen.addEventListener("click", async () => {
    if (!activeItem) return;
    await postAction(`/api/open?id=${activeItem.id}`, { errorTarget: lbError });
  });

  lbReveal.addEventListener("click", async () => {
    if (!activeItem) return;
    await postAction(`/api/reveal?id=${activeItem.id}`, { errorTarget: lbError });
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

  lbCopyImg.addEventListener("click", async () => {
    if (!activeItem) return;
    lbCopyImg.disabled = true;
    const res = await postAction(`/api/copy-image?id=${activeItem.id}`, { errorTarget: lbError });
    lbCopyImg.disabled = false;
    if (res && res.ok) {
      lbCopyImg.textContent = "Image copied";
      setTimeout(() => {
        lbCopyImg.textContent = "Copy image";
      }, 1400);
    }
  });

  document.addEventListener("keydown", (e) => {
    if (!infoModal.hidden) {
      if (e.key === "Escape") {
        e.preventDefault();
        closeInfoModal();
      }
      return;
    }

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

    if (e.key === "?" && !inSearch && !inSelect) {
      e.preventDefault();
      openInfoModal();
      return;
    }

    if (e.key === "Escape") {
      if (inSearch) {
        if (searchInput.value) {
          searchInput.value = "";
          clearSearchBtn.hidden = true;
          runSearch("", { page: 1, limit: currentLimit });
        } else {
          searchInput.blur();
        }
        return;
      }
      if (!inspector.hidden) {
        e.preventDefault();
        closeInspector();
        return;
      }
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

  applyTheme(loadTheme());
  applyDensity(loadDensity());
  const initial = parseUrlState();
  searchInput.value = initial.q;
  currentPage = initial.page;
  currentLimit = initial.limit;
  currentDays = initial.days;
  currentFolder = initial.folder;
  limitSelect.value = String(initial.limit);
  updateFilterControls();
  updateLiveButton();
  refreshStatus();
  startLiveTransport();
  runSearch(initial.q, {
    page: initial.page,
    limit: initial.limit,
    days: initial.days,
    folder: initial.folder,
    updateUrl: false,
  });
})();
