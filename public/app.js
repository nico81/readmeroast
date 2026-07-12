// README Roast frontend. Uses a RELATIVE api path so it works both standalone
// (uvicorn -> /api/rewrite) and behind nginx (domain root -> /api/rewrite).

const form = document.getElementById("roast-form");
const urlInput = document.getElementById("url");
const submitBtn = document.getElementById("submit");
const statusEl = document.getElementById("status");
const resultEl = document.getElementById("result");
const repoNameEl = document.getElementById("repo-name");
const roastedEl = document.getElementById("roasted");
const originalEl = document.getElementById("original");
const copyBtn = document.getElementById("copy");
const toggleOriginalBtn = document.getElementById("toggle-original");
const meannessInput = document.getElementById("meanness");
const lengthInput = document.getElementById("length");
const meannessVal = document.getElementById("meanness-val");
const lengthVal = document.getElementById("length-val");

// Slider position (1-3) -> API value + display label.
const MEANNESS = { 1: ["low", "mild"], 2: ["medium", "medium"], 3: ["high", "savage"] };
const LENGTH = { 1: ["short", "short"], 2: ["medium", "medium"], 3: ["long", "long"] };

// Raw markdown of the current roast, kept so "copy" yields markdown, not the
// rendered text.
let currentRoastMarkdown = "";

/* ---------- tiny markdown renderer (vanilla, escaped for safety) ---------- */

function escapeHtml(s) {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function safeUrl(url) {
  const u = url.trim();
  if (/^(https?:\/\/|\/|#|mailto:)/i.test(u)) return u;
  if (/^[\w./-]+$/.test(u)) return u; // relative-ish
  return "#";
}

function inline(text) {
  text = text.replace(/`([^`]+)`/g, (_, c) => "<code>" + c + "</code>");
  text = text.replace(
    /!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;[^&]*&quot;)?\)/g,
    (_, alt, url) => '<img alt="' + alt + '" src="' + safeUrl(url) + '" loading="lazy">'
  );
  text = text.replace(
    /\[([^\]]+)\]\(([^)\s]+)(?:\s+&quot;[^&]*&quot;)?\)/g,
    (_, label, url) =>
      '<a href="' + safeUrl(url) + '" target="_blank" rel="noopener noreferrer">' + label + "</a>"
  );
  text = text.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  text = text.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
  return text;
}

const FENCE_RE = /^@@FENCE(\d+)@@$/;

function renderMarkdown(src) {
  src = src.replace(/\r\n?/g, "\n");

  const fences = [];
  src = src.replace(/```[^\n]*\n([\s\S]*?)```/g, (_, body) => {
    fences.push('<pre class="code"><code>' + escapeHtml(body.replace(/\n$/, "")) + "</code></pre>");
    return "@@FENCE" + (fences.length - 1) + "@@";
  });

  const lines = src.split("\n");
  const out = [];
  let i = 0;

  const isBlockStart = (t) =>
    t === "" ||
    FENCE_RE.test(t) ||
    /^(#{1,6})\s+/.test(t) ||
    /^>\s?/.test(t) ||
    /^[-*+]\s+/.test(t) ||
    /^\d+[.)]\s+/.test(t);

  while (i < lines.length) {
    const trimmed = lines[i].trim();

    const fence = trimmed.match(FENCE_RE);
    if (fence) { out.push(fences[+fence[1]]); i++; continue; }
    if (trimmed === "") { i++; continue; }

    const h = trimmed.match(/^(#{1,6})\s+(.*)$/);
    if (h) {
      const level = h[1].length;
      out.push("<h" + level + ">" + inline(escapeHtml(h[2])) + "</h" + level + ">");
      i++; continue;
    }

    if (/^([-*_])\1{2,}$/.test(trimmed.replace(/\s+/g, ""))) { out.push("<hr>"); i++; continue; }

    if (/^>\s?/.test(trimmed)) {
      const buf = [];
      while (i < lines.length && /^>\s?/.test(lines[i].trim())) { buf.push(lines[i].trim().replace(/^>\s?/, "")); i++; }
      out.push("<blockquote>" + inline(escapeHtml(buf.join(" "))) + "</blockquote>");
      continue;
    }

    if (/^[-*+]\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^[-*+]\s+/.test(lines[i].trim())) { items.push(inline(escapeHtml(lines[i].trim().replace(/^[-*+]\s+/, "")))); i++; }
      out.push("<ul>" + items.map((t) => "<li>" + t + "</li>").join("") + "</ul>");
      continue;
    }

    if (/^\d+[.)]\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^\d+[.)]\s+/.test(lines[i].trim())) { items.push(inline(escapeHtml(lines[i].trim().replace(/^\d+[.)]\s+/, "")))); i++; }
      out.push("<ol>" + items.map((t) => "<li>" + t + "</li>").join("") + "</ol>");
      continue;
    }

    const buf = [];
    while (i < lines.length) {
      const t = lines[i].trim();
      if (isBlockStart(t)) break;
      buf.push(t); i++;
    }
    if (buf.length) out.push("<p>" + inline(escapeHtml(buf.join(" "))) + "</p>");
  }

  return out.join("\n");
}

/* ---------------------------------- ui ---------------------------------- */

function syncSliderLabels() {
  meannessVal.textContent = MEANNESS[meannessInput.value][1];
  lengthVal.textContent = LENGTH[lengthInput.value][1];
}
meannessInput.addEventListener("input", syncSliderLabels);
lengthInput.addEventListener("input", syncSliderLabels);
syncSliderLabels();

// ---- theme toggle (default dark; set pre-paint by the inline head script) ----
const themeToggle = document.getElementById("theme-toggle");
function currentTheme() {
  return document.documentElement.dataset.theme === "light" ? "light" : "dark";
}
function syncThemeLabel() {
  // label shows the theme you'd switch TO
  themeToggle.textContent = currentTheme() === "dark" ? "light" : "dark";
}
themeToggle.addEventListener("click", () => {
  const next = currentTheme() === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem("theme", next); } catch (e) {}
  syncThemeLabel();
});
syncThemeLabel();

function setStatus(message, kind = "") {
  // kind: "" | "loading" | "error"
  statusEl.classList.remove("error", "loading");
  if (!message) {
    statusEl.hidden = true;
    statusEl.textContent = "";
    return;
  }
  statusEl.hidden = false;
  statusEl.textContent = message;
  if (kind) statusEl.classList.add(kind);
}

function resetOriginal() {
  originalEl.hidden = true;
  toggleOriginalBtn.setAttribute("aria-pressed", "false");
  toggleOriginalBtn.textContent = "see the boring original";
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const url = urlInput.value.trim();
  if (!url) {
    setStatus("paste an actual repo url first.", "error");
    return;
  }

  submitBtn.disabled = true;
  resultEl.hidden = true;
  resetOriginal();
  setStatus("ugh fine, reading the readme and bugging the model", "loading");

  try {
    const res = await fetch("api/rewrite", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url,
        meanness: MEANNESS[meannessInput.value][0],
        length: LENGTH[lengthInput.value][0],
      }),
    });

    const data = await res.json().catch(() => ({}));

    if (!res.ok) {
      // Backend sends {error: "..."}; FastAPI validation sends {detail: ...}.
      let msg = data.error || "something broke. not sure what, honestly.";
      if (data.detail && !data.error) msg = "paste an actual repo url first.";
      setStatus(msg, "error");
      return;
    }

    setStatus("");
    repoNameEl.textContent = data.repo || "";
    currentRoastMarkdown = data.roasted || "";
    roastedEl.innerHTML = renderMarkdown(currentRoastMarkdown);
    originalEl.textContent = data.original || "";
    resultEl.hidden = false;
  } catch (err) {
    setStatus("couldn't reach the server. is it even up?", "error");
  } finally {
    submitBtn.disabled = false;
  }
});

toggleOriginalBtn.addEventListener("click", () => {
  const showing = originalEl.hidden === false;
  if (showing) {
    resetOriginal();
  } else {
    originalEl.hidden = false;
    toggleOriginalBtn.setAttribute("aria-pressed", "true");
    toggleOriginalBtn.textContent = "hide the boring original";
  }
});

copyBtn.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(currentRoastMarkdown);
    copyBtn.textContent = "copied!";
  } catch {
    copyBtn.textContent = "copy failed";
  }
  setTimeout(() => (copyBtn.textContent = "copy"), 1500);
});
