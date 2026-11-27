(() => {
  const searchInput = document.getElementById("search-input");
  const statusLine = document.getElementById("status-line");
  const rescanBtn = document.getElementById("rescan-btn");
  const grid = document.getElementById("grid");
  const emptyState = document.getElementById("empty-state");

  const lightbox = document.getElementById("lightbox");
  const lbImg = document.getElementById("lb-img");
  const lbName = document.getElementById("lb-name");
  const lbMeta = document.getElementById("lb-meta");
  const lbText = document.getElementById("lb-text");
  const lbClose = document.getElementById("lb-close");
  const lbOpen = document.getElementById("lb-open");
  const lbReveal = document.getElementById("lb-reveal");
  const lbCopy = document.getElementById("lb-copy");

  let currentResults = [];
  let selectedIndex = -1;
  let activeItem = null;
  let debounceTimer = null;
  let pollTimer = null;
  let wasIndexing = false;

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

  function updateSelection(newIndex, focusCard = false) {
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
    } else {
      card.scrollIntoView({ block: "nearest" });
    }
  }

  function renderGrid(data) {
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

      const frame = document.createElement("div");
      frame.className = "thumb-frame";
      const img = document.createElement("img");
      img.loading = "lazy";
      img.alt = item.name;
      img.src = `/api/thumb?id=${item.id}`;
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
        openLightbox(item.id);
      });
      frag.appendChild(card);
    });
    grid.appendChild(frag);
  }

  async function runSearch(query) {
    const url = `/api/search?q=${encodeURIComponent(query)}&limit=80`;
    const res = await fetch(url);
    if (!res.ok) return;
    const data = await res.json();
    renderGrid(data);
  }

  async function refreshStatus() {
    const res = await fetch("/api/status");
    if (!res.ok) return;
    const st = await res.json();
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
      schedulePoll(900);
    } else {
      rescanBtn.disabled = false;
      rescanBtn.textContent = "Rescan";
      const noun = st.total === 1 ? "screenshot" : "screenshots";
      statusLine.textContent = `${st.total} ${noun} indexed · updated ${formatAgo(st.last_indexed_at)}`;
      if (wasIndexing) {
        wasIndexing = false;
        runSearch(searchInput.value);
      }
      schedulePoll(10000);
    }
  }

  function schedulePoll(ms) {
    clearTimeout(pollTimer);
    pollTimer = setTimeout(refreshStatus, ms);
  }

  async function openLightbox(id, previewItem = null) {
    const reqItem = previewItem || currentResults.find((r) => r.id === id) || null;
    if (reqItem) {
      activeItem = reqItem;
      lbImg.src = `/api/image?id=${reqItem.id}`;
      lbImg.alt = reqItem.name;
      lbName.textContent = reqItem.name;
      const dims = reqItem.width && reqItem.height ? `${reqItem.width}x${reqItem.height} · ` : "";
      lbMeta.textContent = `${dims}${formatDate(reqItem.mtime)}`;
      lbText.textContent = "Loading text...";
      lbCopy.textContent = "Copy text";
      lightbox.hidden = false;
      lightbox.focus({ preventScroll: true });
    }

    const res = await fetch(`/api/item?id=${id}`);
    if (!res.ok) return;
    const item = await res.json();
    if (lightbox.hidden || (activeItem && activeItem.id !== item.id)) return;
    activeItem = item;
    if (!reqItem) {
      lbImg.src = `/api/image?id=${item.id}`;
      lbImg.alt = item.name;
      lbName.textContent = item.name;
      const dims = item.width && item.height ? `${item.width}x${item.height} · ` : "";
      lbMeta.textContent = `${dims}${formatDate(item.mtime)}`;
      lbCopy.textContent = "Copy text";
      lightbox.hidden = false;
      lightbox.focus({ preventScroll: true });
    }

    const ranges = findRangesInFullText(item.text || "", searchInput.value);
    if (item.text) {
      renderHighlighted(lbText, item.text, ranges);
    } else {
      lbText.textContent = item.error ? `OCR error: ${item.error}` : "(no text recognized)";
    }
  }

  function closeLightbox() {
    lightbox.hidden = true;
    lbImg.src = "";
    activeItem = null;
    if (selectedIndex >= 0) {
      const card = grid.querySelectorAll(".card")[selectedIndex];
      if (card) card.focus();
    }
  }

  function gridColumns() {
    const style = window.getComputedStyle(grid);
    const cols = style.gridTemplateColumns.split(" ").filter(Boolean).length;
    return Math.max(1, cols);
  }

  searchInput.addEventListener("input", () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      runSearch(searchInput.value);
    }, 150);
  });

  rescanBtn.addEventListener("click", async () => {
    await fetch("/api/reindex", { method: "POST" });
    refreshStatus();
  });

  lightbox.addEventListener("click", (e) => {
    if (e.target && e.target.dataset && e.target.dataset.close) {
      closeLightbox();
    }
  });
  lbClose.addEventListener("click", closeLightbox);

  lbOpen.addEventListener("click", async () => {
    if (!activeItem) return;
    await fetch(`/api/open?id=${activeItem.id}`, { method: "POST" });
  });

  lbReveal.addEventListener("click", async () => {
    if (!activeItem) return;
    await fetch(`/api/reveal?id=${activeItem.id}`, { method: "POST" });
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
      }
      return;
    }

    const active = document.activeElement;
    const inSearch = active === searchInput;

    if (e.key === "/" && !inSearch) {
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
        runSearch("");
      } else {
        searchInput.blur();
      }
      return;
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
    } else if (e.key === "Enter" && !inSearch) {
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

  refreshStatus();
  runSearch("");
})();
