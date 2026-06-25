const SOURCE_LABELS = {
  migogaalborg: "MigogAalborg",
  musikkenshus: "Musikkens Hus",
  huset: "Huset",
  skraaen: "Skråen",
  ticketmaster: "Ticketmaster",
  instagram: "Instagram",
  website: "Butik",
  community: "Lokal tip",
  mock: "Eksempel",
};

const CATEGORY_LABELS = {
  all: "Alle",
  music: "Musik",
  sport: "Sport",
  comedy: "Comedy",
  culture: "Kultur",
  food: "Mad & drikke",
  family: "Familie",
  creative: "Kreativt",
  other: "Andet",
};

const state = {
  city: "Aalborg",
  category: "all",
  view: "today",
  allEvents: [],
  categories: [],
};

const els = {
  city: document.getElementById("city"),
  dateLabel: document.getElementById("date-label"),
  categoryFilters: document.getElementById("category-filters"),
  todaySection: document.getElementById("today-section"),
  upcomingSection: document.getElementById("upcoming-section"),
  todayFeatured: document.getElementById("today-featured"),
  todayList: document.getElementById("today-list"),
  upcomingList: document.getElementById("upcoming-list"),
  todayCount: document.getElementById("today-count"),
  upcomingCount: document.getElementById("upcoming-count"),
  emptyState: document.getElementById("empty-state"),
  loading: document.getElementById("loading"),
  clearFilters: document.getElementById("clear-filters"),
  viewButtons: document.querySelectorAll(".view-btn"),
};

function formatDateLabel(date) {
  return date.toLocaleDateString("da-DK", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
}

function formatTime(isoString) {
  return new Date(isoString).toLocaleTimeString("da-DK", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatDay(isoString) {
  return new Date(isoString).toLocaleDateString("da-DK", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

function isToday(isoString) {
  const d = new Date(isoString);
  const now = new Date();
  return (
    d.getFullYear() === now.getFullYear() &&
    d.getMonth() === now.getMonth() &&
    d.getDate() === now.getDate()
  );
}

function filterByCategory(events) {
  if (state.category === "all") return events;
  return events.filter((e) => e.category === state.category);
}

function renderEventCard(event, { featured = false } = {}) {
  const tag = CATEGORY_LABELS[event.category] || event.category;
  const sourceLabel = SOURCE_LABELS[event.source] || event.source;
  const timeLabel = isToday(event.start)
    ? formatTime(event.start)
    : `${formatDay(event.start)} · ${formatTime(event.start)}`;

  const card = document.createElement("a");
  card.className = `event-card${featured ? " featured" : ""}`;
  card.href = event.url || "#";
  if (!event.url) {
    card.removeAttribute("href");
    card.style.cursor = "default";
  } else {
    card.target = "_blank";
    card.rel = "noopener noreferrer";
  }

  card.innerHTML = `
    <div class="event-card-top">
      <div>
        <h3>${escapeHtml(event.title)}</h3>
        <div class="meta">
          <span><strong>${escapeHtml(timeLabel)}</strong></span>
          <span>${escapeHtml(event.venue)}</span>
        </div>
      </div>
      <span class="category-tag">${escapeHtml(tag)}</span>
    </div>
    <p class="source-tag">Kilde: ${escapeHtml(sourceLabel)}</p>
    ${event.description ? `<p class="description">${escapeHtml(event.description)}</p>` : ""}
    ${event.price ? `<p class="price">${escapeHtml(event.price)}</p>` : ""}
  `;

  return card;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function renderFilters() {
  els.categoryFilters.innerHTML = "";

  const categories = [{ id: "all", label: "Alle" }, ...state.categories];

  categories.forEach((cat) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `filter-chip${state.category === cat.id ? " active" : ""}`;
    btn.textContent = cat.label;
    btn.dataset.category = cat.id;
    btn.addEventListener("click", () => {
      state.category = cat.id;
      renderFilters();
      renderEvents();
    });
    els.categoryFilters.appendChild(btn);
  });
}

function renderEvents() {
  const filtered = filterByCategory(state.allEvents);
  const todayEvents = filtered.filter((e) => isToday(e.start));
  const upcomingEvents = filtered.filter((e) => !isToday(e.start));

  els.todayCount.textContent = String(todayEvents.length);
  els.upcomingCount.textContent = String(upcomingEvents.length);

  els.todayFeatured.innerHTML = "";
  els.todayList.innerHTML = "";
  els.upcomingList.innerHTML = "";

  const featuredToday = todayEvents.filter((e) => e.featured);
  const regularToday = todayEvents.filter((e) => !e.featured);

  featuredToday.forEach((event) => {
    els.todayFeatured.appendChild(renderEventCard(event, { featured: true }));
  });

  regularToday.forEach((event) => {
    els.todayList.appendChild(renderEventCard(event));
  });

  upcomingEvents.forEach((event) => {
    els.upcomingList.appendChild(renderEventCard(event));
  });

  const activeList =
    state.view === "today" ? todayEvents : [...todayEvents, ...upcomingEvents];
  const showEmpty = activeList.length === 0;

  els.emptyState.classList.toggle("hidden", !showEmpty);
  els.todaySection.classList.toggle("hidden", state.view !== "today" || showEmpty);
  els.upcomingSection.classList.toggle(
    "hidden",
    state.view !== "upcoming" || showEmpty
  );
}

async function loadCategories() {
  const res = await fetch("/api/categories");
  const data = await res.json();
  state.categories = data.categories;
  renderFilters();
}

async function loadEvents() {
  els.loading.classList.remove("hidden");
  els.emptyState.classList.add("hidden");

  try {
    const params = new URLSearchParams({ city: state.city });
    const res = await fetch(`/api/events?${params}`);
    if (!res.ok) throw new Error("Kunne ikke hente events");

    const data = await res.json();
    state.allEvents = data.events;
    renderEvents();
  } catch (error) {
    els.emptyState.classList.remove("hidden");
    els.emptyState.querySelector("p").textContent =
      "Noget gik galt. Tjek at serveren kører.";
  } finally {
    els.loading.classList.add("hidden");
  }
}

els.city.addEventListener("change", () => {
  state.city = els.city.value;
  loadEvents();
});

els.viewButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    state.view = btn.dataset.view;
    els.viewButtons.forEach((b) => b.classList.toggle("active", b === btn));
    renderEvents();
  });
});

els.clearFilters.addEventListener("click", () => {
  state.category = "all";
  renderFilters();
  renderEvents();
});

els.dateLabel.textContent = formatDateLabel(new Date());

loadCategories().then(loadEvents);
