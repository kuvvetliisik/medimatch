const API = "/api/v1";

const $ = (selector) => document.querySelector(selector);
const escapeHtml = (value = "") => String(value)
  .replaceAll("&", "&amp;")
  .replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;")
  .replaceAll('"', "&quot;")
  .replaceAll("'", "&#039;");

const pillIcon = `
  <svg viewBox="0 0 24 24" aria-hidden="true">
    <path d="M8.2 5.1 18.9 15.8a4.5 4.5 0 0 1-6.4 6.4L1.8 11.5a4.5 4.5 0 0 1 6.4-6.4Zm-2 10.4 6.3-6.3"/>
  </svg>`;

function drugCard(drug) {
  const ingredients = drug.active_ingredients?.length ? drug.active_ingredients.join(", ") : "Etkin madde belirtilmemiş";
  const tags = [
    ...(drug.atc_codes || []).map((code) => `ATC ${code}`),
    drug.strength,
    drug.dosage_form,
    drug.manufacturer,
  ].filter(Boolean).slice(0, 4);

  return `
    <article class="drug-card">
      <div class="drug-icon">${pillIcon}</div>
      <div class="drug-main">
        <h3>${escapeHtml(drug.name)}</h3>
        <p><strong>Etkin madde:</strong> ${escapeHtml(ingredients)}</p>
        <div class="drug-tags">${tags.map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join("")}</div>
      </div>
      <button class="equivalent-button" type="button" data-drug-id="${escapeHtml(drug.drug_id)}" data-drug-name="${escapeHtml(drug.name)}">Muadilleri gör</button>
    </article>`;
}

async function fetchJson(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail || `İstek başarısız (${response.status})`);
  }
  return response.json();
}

async function checkHealth() {
  const chip = $("#system-status");
  try {
    const health = await fetchJson("/health");
    chip.className = `status-chip ${health.status === "ok" ? "online" : "offline"}`;
    chip.querySelector("span").textContent = health.status === "ok" ? "Tüm sistemler çalışıyor" : "Sistem kısmen erişilebilir";
  } catch {
    chip.className = "status-chip offline";
    chip.querySelector("span").textContent = "Sistem erişilemiyor";
  }
}

async function searchDrugs(event) {
  event?.preventDefault();
  const list = $("#drug-list");
  const error = $("#search-error");
  error.hidden = true;
  list.innerHTML = '<div class="skeleton"></div><div class="skeleton"></div>';

  const params = new URLSearchParams();
  const q = $("#search-query").value.trim();
  const atc = $("#atc-code").value.trim();
  const ingredient = $("#active-ingredient").value.trim();
  if (q) params.set("q", q);
  if (atc) params.set("atc_code", atc);
  if (ingredient) params.set("active_ingredient", ingredient);
  params.set("size", "50");

  try {
    const result = await fetchJson(`${API}/drugs/search?${params}`);
    $("#result-count").textContent = `${result.total} ilaç bulundu`;
    list.innerHTML = result.items.length
      ? result.items.map(drugCard).join("")
      : '<div class="empty-state"><strong>Sonuç bulunamadı.</strong><br />Arama kelimesini veya filtreleri değiştirmeyi deneyin.</div>';
  } catch (err) {
    $("#result-count").textContent = "Sonuç alınamadı";
    list.innerHTML = "";
    error.textContent = err.message;
    error.hidden = false;
  }
}

async function showEquivalents(button) {
  const dialog = $("#equivalent-dialog");
  const list = $("#equivalent-list");
  $("#dialog-title").textContent = `${button.dataset.drugName} için muadiller`;
  list.innerHTML = '<div class="skeleton"></div>';
  dialog.showModal();
  try {
    const items = await fetchJson(`${API}/drugs/${encodeURIComponent(button.dataset.drugId)}/equivalents`);
    list.innerHTML = items.length ? items.map((item) => `
      <article class="equivalent-item">
        <span class="match-score">${item.match_score} puan</span>
        <h3>${escapeHtml(item.name)}</h3>
        <p>${escapeHtml(item.active_ingredients.join(", "))}</p>
        <div class="drug-tags">${item.match_reasons.map((reason) => `<span class="tag">${escapeHtml(reason)}</span>`).join("")}</div>
      </article>`).join("") : '<div class="empty-state">Bu ilaç için muadil eşleşmesi bulunamadı.</div>';
  } catch (err) {
    list.innerHTML = `<div class="notice error-notice">${escapeHtml(err.message)}</div>`;
  }
}

async function checkInteraction(event) {
  event.preventDefault();
  const resultBox = $("#interaction-result");
  const drugA = $("#drug-a").value.trim();
  const drugB = $("#drug-b").value.trim();
  resultBox.className = "interaction-result";
  resultBox.innerHTML = "Kontrol ediliyor…";
  resultBox.hidden = false;
  try {
    const params = new URLSearchParams({ drug_a: drugA, drug_b: drugB });
    const interactions = await fetchJson(`${API}/interactions?${params}`);
    if (!interactions.length) {
      resultBox.classList.add("safe");
      resultBox.innerHTML = `<h3>✓ Kayıtlı etkileşim bulunamadı</h3><p>${escapeHtml(drugA)} ve ${escapeHtml(drugB)} için veritabanında bir etkileşim kaydı yok.</p>`;
      return;
    }
    resultBox.classList.add("warning");
    resultBox.innerHTML = `<h3>⚠ ${interactions.length} etkileşim bulundu</h3>${interactions.map((item) => `
      <p><strong>${escapeHtml(item.interaction_type)}</strong>${item.severity ? ` · ${escapeHtml(item.severity)}` : ""}<br />${escapeHtml(item.description || "Açıklama bulunmuyor.")}</p>`).join("")}`;
  } catch (err) {
    resultBox.classList.add("warning");
    resultBox.textContent = err.message;
  }
}

$("#search-form").addEventListener("submit", searchDrugs);
$("#interaction-form").addEventListener("submit", checkInteraction);
$("#drug-list").addEventListener("click", (event) => {
  const button = event.target.closest(".equivalent-button");
  if (button) showEquivalents(button);
});
$("#dialog-close").addEventListener("click", () => $("#equivalent-dialog").close());
$("#equivalent-dialog").addEventListener("click", (event) => {
  if (event.target === $("#equivalent-dialog")) $("#equivalent-dialog").close();
});

checkHealth();
searchDrugs();

