const ENABLE_BULK_REPLACE = false;

function createImageToolState() {
  return {
    active: false,
    sourceUrl: null,
    sourceImage: null,
    sourceName: "",
    naturalWidth: 0,
    naturalHeight: 0,
    aspectRatio: 1,
    rect: null,
    rotationDeg: 0,
    interaction: null,
    resizeCorner: null,
    pointerId: null,
    drawAnchor: null,
    dragStartPoint: null,
    startRect: null,
  };
}

function createWhiteoutToolState() {
  return {
    active: false,
    interaction: null,
    pointerId: null,
    drawAnchor: null,
    rect: null,
  };
}

const state = {
  sessionId: null,
  filename: null,
  lastSuggestedRename: "",
  renameSaveTimer: null,
  renameSaveRequest: null,
  pageCount: 0,
  pages: [],
  previewStamp: Date.now(),
  editor: {
    open: false,
    pageIndex: null,
    revision: 0,
    chars: [],
    pageWidth: 1,
    pageHeight: 1,
    warnings: [],
    supportedFallbackFonts: [],
    selecting: false,
    startIndex: null,
    endIndex: null,
    charElements: [],
    boundary: {
      resizing: false,
      resizeCorner: null,
      activeInput: null,
      rect: null,
    },
    imageTool: createImageToolState(),
    whiteoutTool: createWhiteoutToolState(),
  },
};

const els = {
  uploadInput: document.getElementById("uploadInput"),
  uploadBtn: document.getElementById("uploadBtn"),
  renameInput: document.getElementById("renameInput"),
  docInfo: document.getElementById("docInfo"),
  status: document.getElementById("status"),
  bulkReplacePanel: document.getElementById("bulkReplacePanel"),
  findText: document.getElementById("findText"),
  replaceText: document.getElementById("replaceText"),
  caseSensitive: document.getElementById("caseSensitive"),
  replaceBtn: document.getElementById("replaceBtn"),
  pages: document.getElementById("pages"),
  applyOrganizeBtn: document.getElementById("applyOrganizeBtn"),
  appendInput: document.getElementById("appendInput"),
  appendBtn: document.getElementById("appendBtn"),
  downloadBtn: document.getElementById("downloadBtn"),
  editorModal: document.getElementById("editorModal"),
  editorTitle: document.getElementById("editorTitle"),
  editorSubtitle: document.getElementById("editorSubtitle"),
  editorWarnings: document.getElementById("editorWarnings"),
  editorSelectionInfo: document.getElementById("editorSelectionInfo"),
  editorCanvas: document.getElementById("editorCanvas"),
  editorImage: document.getElementById("editorImage"),
  editorOverlay: document.getElementById("editorOverlay"),
  editorBoundaryBox: document.getElementById("editorBoundaryBox"),
  editorBoundaryHandleNw: document.getElementById("editorBoundaryHandleNw"),
  editorBoundaryHandleNe: document.getElementById("editorBoundaryHandleNe"),
  editorBoundaryHandleSw: document.getElementById("editorBoundaryHandleSw"),
  editorBoundaryHandleSe: document.getElementById("editorBoundaryHandleSe"),
  editorImageGhost: document.getElementById("editorImageGhost"),
  editorImageBox: document.getElementById("editorImageBox"),
  editorImageHandleNw: document.getElementById("editorImageHandleNw"),
  editorImageHandleNe: document.getElementById("editorImageHandleNe"),
  editorImageHandleSw: document.getElementById("editorImageHandleSw"),
  editorImageHandleSe: document.getElementById("editorImageHandleSe"),
  editorWhiteoutBox: document.getElementById("editorWhiteoutBox"),
  editorText: document.getElementById("editorText"),
  editorReplaceBtn: document.getElementById("editorReplaceBtn"),
  editorDeleteBtn: document.getElementById("editorDeleteBtn"),
  editorWhiteoutBtn: document.getElementById("editorWhiteoutBtn"),
  editorUndoBtn: document.getElementById("editorUndoBtn"),
  editorRedoBtn: document.getElementById("editorRedoBtn"),
  editorSaveBtn: document.getElementById("editorSaveBtn"),
  editorCancelBtn: document.getElementById("editorCancelBtn"),
  editorCancelTopBtn: document.getElementById("editorCancelTopBtn"),
  styleEnable: document.getElementById("styleEnable"),
  styleFontName: document.getElementById("styleFontName"),
  styleFontNameOptions: document.getElementById("styleFontNameOptions"),
  styleFontSize: document.getElementById("styleFontSize"),
  styleColorEnable: document.getElementById("styleColorEnable"),
  styleColor: document.getElementById("styleColor"),
  fitMode: document.getElementById("fitMode"),
  fitMinLineHeight: document.getElementById("fitMinLineHeight"),
  fitLineHeightStep: document.getElementById("fitLineHeightStep"),
  boundaryClearBtn: document.getElementById("boundaryClearBtn"),
  boundaryInfo: document.getElementById("boundaryInfo"),
  insertImageBtn: document.getElementById("insertImageBtn"),
  insertImageInput: document.getElementById("insertImageInput"),
  imageToolInfo: document.getElementById("imageToolInfo"),
  imageRotateRange: document.getElementById("imageRotateRange"),
  imageRotateNumber: document.getElementById("imageRotateNumber"),
  imagePreserveWidgets: document.getElementById("imagePreserveWidgets"),
  imagePlaceBtn: document.getElementById("imagePlaceBtn"),
  imageCancelBtn: document.getElementById("imageCancelBtn"),
};

function ensureBoundaryElement(id, corner = null) {
  let node = document.getElementById(id);
  if (node || !els.editorCanvas) {
    return node;
  }
  node = document.createElement("div");
  node.id = id;
  if (corner) {
    node.className = "editor-boundary-handle hidden";
    node.dataset.corner = corner;
  } else {
    node.className = "editor-boundary-box hidden";
  }
  els.editorCanvas.appendChild(node);
  return node;
}

function ensureBoundaryUi() {
  els.editorBoundaryBox = ensureBoundaryElement("editorBoundaryBox");
  els.editorBoundaryHandleNw = ensureBoundaryElement("editorBoundaryHandleNw", "nw");
  els.editorBoundaryHandleNe = ensureBoundaryElement("editorBoundaryHandleNe", "ne");
  els.editorBoundaryHandleSw = ensureBoundaryElement("editorBoundaryHandleSw", "sw");
  els.editorBoundaryHandleSe = ensureBoundaryElement("editorBoundaryHandleSe", "se");
}

ensureBoundaryUi();

function ensureImageToolElement(id, corner = null) {
  let node = document.getElementById(id);
  if (node || !els.editorCanvas) {
    return node;
  }
  node = document.createElement("div");
  node.id = id;
  if (corner) {
    node.className = "editor-image-handle hidden";
    node.dataset.corner = corner;
  } else if (id === "editorImageGhost") {
    node.className = "editor-image-ghost hidden";
  } else {
    node.className = "editor-image-box hidden";
  }
  els.editorCanvas.appendChild(node);
  return node;
}

function ensureImageToolUi() {
  els.editorImageGhost = ensureImageToolElement("editorImageGhost");
  els.editorImageBox = ensureImageToolElement("editorImageBox");
  els.editorImageHandleNw = ensureImageToolElement("editorImageHandleNw", "nw");
  els.editorImageHandleNe = ensureImageToolElement("editorImageHandleNe", "ne");
  els.editorImageHandleSw = ensureImageToolElement("editorImageHandleSw", "sw");
  els.editorImageHandleSe = ensureImageToolElement("editorImageHandleSe", "se");
}

ensureImageToolUi();

function ensureWhiteoutToolUi() {
  if (els.editorWhiteoutBox || !els.editorCanvas) {
    return;
  }
  const node = document.createElement("div");
  node.id = "editorWhiteoutBox";
  node.className = "editor-whiteout-box hidden";
  els.editorCanvas.appendChild(node);
  els.editorWhiteoutBox = node;
}

ensureWhiteoutToolUi();

function setStatus(message, isError = false) {
  els.status.textContent = message;
  els.status.className = `status ${isError ? "error" : "ok"}`;
}

async function parseResponse(response) {
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(body.detail || "Request failed.");
  }
  return body;
}

function ensureSession() {
  if (!state.sessionId) {
    throw new Error("Upload a PDF first.");
  }
}

function ensureEditorOpen() {
  if (!state.editor.open || state.editor.pageIndex == null) {
    throw new Error("Open a page editor first.");
  }
}

function setMainControlsDisabled(disabled) {
  els.uploadInput.disabled = disabled;
  els.uploadBtn.disabled = disabled;
  els.renameInput.disabled = disabled;
  els.appendInput.disabled = disabled;
  els.appendBtn.disabled = disabled;
  els.applyOrganizeBtn.disabled = disabled;
  els.downloadBtn.disabled = disabled;
  if (ENABLE_BULK_REPLACE) {
    els.findText.disabled = disabled;
    els.replaceText.disabled = disabled;
    els.caseSensitive.disabled = disabled;
    els.replaceBtn.disabled = disabled;
  }
}

function hideBulkReplaceForMvp() {
  if (!ENABLE_BULK_REPLACE) {
    els.bulkReplacePanel.classList.add("hidden");
  }
}

function renderDocInfo() {
  if (!state.filename || !state.pageCount) {
    els.docInfo.textContent = "No file uploaded.";
    return;
  }
  els.docInfo.textContent = `${state.filename} | ${state.pageCount} pages`;
}

function hydrateSession(data) {
  state.sessionId = data.session_id;
  state.filename = data.filename;
  state.lastSuggestedRename = data.filename;
  state.pageCount = data.page_count;
  state.pages = Array.from({ length: state.pageCount }).map((_, i) => ({
    index: i,
    removed: false,
  }));
  state.previewStamp = Date.now();
  if (els.renameInput) {
    els.renameInput.value = data.filename;
  }
  renderDocInfo();
  renderPageList();
}

function normalizePdfFilename(name) {
  const trimmed = String(name || "").trim();
  if (!trimmed) {
    return "";
  }
  return trimmed.toLowerCase().endsWith(".pdf") ? trimmed : `${trimmed}.pdf`;
}

function syncRenameSuggestion(fileName) {
  if (!els.renameInput) {
    return;
  }
  const suggestion = normalizePdfFilename(fileName);
  const currentValue = els.renameInput.value.trim();
  if (!currentValue || currentValue === state.lastSuggestedRename) {
    els.renameInput.value = suggestion;
  }
  state.lastSuggestedRename = suggestion;
}

async function persistRename(name) {
  ensureSession();
  const normalizedName = normalizePdfFilename(name);
  if (!normalizedName || normalizedName === state.filename) {
    return state.filename;
  }
  const response = await fetch(`/api/session/${state.sessionId}/rename`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filename: normalizedName }),
  });
  const data = await parseResponse(response);
  state.filename = data.filename;
  state.lastSuggestedRename = data.filename;
  if (els.renameInput) {
    els.renameInput.value = data.filename;
  }
  renderDocInfo();
  return data.filename;
}

function clearRenameSaveTimer() {
  if (state.renameSaveTimer) {
    window.clearTimeout(state.renameSaveTimer);
    state.renameSaveTimer = null;
  }
}

function scheduleRenameSave() {
  clearRenameSaveTimer();
  if (!state.sessionId) {
    return;
  }
  const desiredName = normalizePdfFilename(els.renameInput?.value);
  if (!desiredName || desiredName === state.filename) {
    return;
  }
  state.renameSaveTimer = window.setTimeout(() => {
    state.renameSaveTimer = null;
    state.renameSaveRequest = persistRename(els.renameInput?.value).catch((error) => {
      setStatus(error.message, true);
      return state.filename;
    });
  }, 350);
}

async function flushRenameSave() {
  clearRenameSaveTimer();
  if (!state.sessionId) {
    return;
  }
  const desiredName = normalizePdfFilename(els.renameInput?.value);
  if (desiredName && desiredName !== state.filename) {
    state.renameSaveRequest = persistRename(desiredName);
  }
  if (state.renameSaveRequest) {
    try {
      await state.renameSaveRequest;
      setStatus(`Renamed PDF to ${state.filename}.`);
    } finally {
      state.renameSaveRequest = null;
    }
  } else if (els.renameInput && !els.renameInput.value.trim() && state.filename) {
    els.renameInput.value = state.filename;
  }
}

function renderPageList() {
  els.pages.innerHTML = "";
  if (!state.pages.length) {
    els.pages.textContent = "No pages found.";
    return;
  }

  for (let i = 0; i < state.pages.length; i += 1) {
    const page = state.pages[i];
    const row = document.createElement("article");
    row.className = `page-card ${page.removed ? "removed" : ""}`;

    const preview = document.createElement("img");
    preview.className = "page-preview";
    preview.alt = `Page ${i + 1}`;
    preview.loading = "lazy";
    preview.src = `/api/session/${state.sessionId}/preview/${page.index}?t=${state.previewStamp}`;
    row.appendChild(preview);

    const label = document.createElement("div");
    label.innerHTML = `<strong>Current position ${i + 1}</strong><br/>Original page ${
      page.index + 1
    }`;
    row.appendChild(label);

    const controls = document.createElement("div");
    controls.className = "page-actions";

    const up = document.createElement("button");
    up.type = "button";
    up.textContent = "Up";
    up.disabled = i === 0 || state.editor.open;
    up.addEventListener("click", () => movePage(i, i - 1));
    controls.appendChild(up);

    const down = document.createElement("button");
    down.type = "button";
    down.textContent = "Down";
    down.disabled = i === state.pages.length - 1 || state.editor.open;
    down.addEventListener("click", () => movePage(i, i + 1));
    controls.appendChild(down);

    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = page.removed ? "Undo Remove" : "Remove";
    remove.disabled = state.editor.open;
    remove.addEventListener("click", () => {
      page.removed = !page.removed;
      renderPageList();
    });
    controls.appendChild(remove);

    const edit = document.createElement("button");
    edit.type = "button";
    edit.className = "secondary";
    edit.textContent = "Edit Page";
    edit.disabled = state.editor.open || page.removed;
    edit.addEventListener("click", () => openEditorForPage(page.index));
    controls.appendChild(edit);

    row.appendChild(controls);
    els.pages.appendChild(row);
  }
}

function movePage(from, to) {
  const [item] = state.pages.splice(from, 1);
  state.pages.splice(to, 0, item);
  renderPageList();
}

function openModal() {
  state.editor.open = true;
  els.editorModal.classList.add("open");
  els.editorModal.setAttribute("aria-hidden", "false");
  setMainControlsDisabled(true);
  renderPageList();
}

function closeModal() {
  state.editor.open = false;
  state.editor.pageIndex = null;
  state.editor.revision = 0;
  state.editor.chars = [];
  state.editor.charElements = [];
  state.editor.startIndex = null;
  state.editor.endIndex = null;
  state.editor.selecting = false;
  state.editor.boundary = {
    resizing: false,
    resizeCorner: null,
    activeInput: null,
    rect: null,
  };
  releaseImageToolState();
  state.editor.imageTool = createImageToolState();
  state.editor.whiteoutTool = createWhiteoutToolState();
  state.editor.warnings = [];
  els.editorOverlay.innerHTML = "";
  els.editorBoundaryBox.classList.add("hidden");
  els.editorBoundaryBox.removeAttribute("style");
  els.editorBoundaryHandleNw.classList.add("hidden");
  els.editorBoundaryHandleNe.classList.add("hidden");
  els.editorBoundaryHandleSw.classList.add("hidden");
  els.editorBoundaryHandleSe.classList.add("hidden");
  els.editorBoundaryHandleNw.removeAttribute("style");
  els.editorBoundaryHandleNe.removeAttribute("style");
  els.editorBoundaryHandleSw.removeAttribute("style");
  els.editorBoundaryHandleSe.removeAttribute("style");
  els.editorImageGhost.classList.add("hidden");
  els.editorImageGhost.removeAttribute("style");
  els.editorImageGhost.style.backgroundImage = "";
  els.editorImageBox.classList.add("hidden");
  els.editorImageBox.removeAttribute("style");
  els.editorImageHandleNw.classList.add("hidden");
  els.editorImageHandleNe.classList.add("hidden");
  els.editorImageHandleSw.classList.add("hidden");
  els.editorImageHandleSe.classList.add("hidden");
  els.editorImageHandleNw.removeAttribute("style");
  els.editorImageHandleNe.removeAttribute("style");
  els.editorImageHandleSw.removeAttribute("style");
  els.editorImageHandleSe.removeAttribute("style");
  els.editorWhiteoutBox.classList.add("hidden");
  els.editorWhiteoutBox.removeAttribute("style");
  els.insertImageInput.value = "";
  els.imageRotateRange.value = "0";
  els.imageRotateRange.disabled = true;
  els.imageRotateNumber.value = "0";
  els.imageRotateNumber.disabled = true;
  els.imagePlaceBtn.disabled = true;
  els.imageCancelBtn.disabled = true;
  els.imageToolInfo.textContent = "Select an image, then drag on the page to draw a placement box.";
  els.editorImage.removeAttribute("src");
  els.editorText.value = "";
  els.editorSelectionInfo.textContent = "No text selected.";
  els.editorWarnings.textContent = "";
  els.editorWarnings.classList.add("hidden");
  if (els.boundaryInfo) {
    els.boundaryInfo.textContent = "No boundary drawn.";
  }
  els.editorModal.classList.remove("open");
  els.editorModal.setAttribute("aria-hidden", "true");
  setMainControlsDisabled(false);
  renderPageList();
}

function hexToRgb01(hex) {
  const clean = hex.replace("#", "");
  const value = clean.length === 3
    ? clean
        .split("")
        .map((c) => c + c)
        .join("")
    : clean;
  const num = Number.parseInt(value, 16);
  if (!Number.isFinite(num)) {
    return [0, 0, 0];
  }
  const r = (num >> 16) & 255;
  const g = (num >> 8) & 255;
  const b = num & 255;
  return [r / 255, g / 255, b / 255];
}

function selectedRange() {
  const { startIndex, endIndex } = state.editor;
  if (startIndex == null || endIndex == null) {
    return null;
  }
  return {
    start: Math.min(startIndex, endIndex),
    end: Math.max(startIndex, endIndex),
  };
}

function isImageToolActive() {
  return Boolean(state.editor.imageTool?.active && state.editor.imageTool?.sourceImage);
}

function isWhiteoutToolActive() {
  return Boolean(state.editor.whiteoutTool?.active);
}

function clearSelection() {
  state.editor.startIndex = null;
  state.editor.endIndex = null;
  for (const el of state.editor.charElements) {
    el.classList.remove("selected");
  }
  state.editor.boundary.rect = null;
  state.editor.boundary.resizing = false;
  state.editor.boundary.resizeCorner = null;
  state.editor.boundary.activeInput = null;
  els.editorSelectionInfo.textContent = "No text selected.";
  els.editorText.value = "";
  renderBoundaryBox();
}

function boundaryRectFromRange(range) {
  if (!range) {
    return null;
  }
  const selected = state.editor.chars.slice(range.start, range.end + 1);
  if (!selected.length) {
    return null;
  }
  return normalizeBoundaryRect({
    x0: Math.min(...selected.map((char) => char.bbox[0])) - 0.5,
    y0: Math.min(...selected.map((char) => char.bbox[1])) - 0.5,
    x1: Math.max(...selected.map((char) => char.bbox[2])) + 0.5,
    y1: Math.max(...selected.map((char) => char.bbox[3])) + 0.5,
  });
}

function syncBoundaryToSelection(range) {
  const rect = boundaryRectFromRange(range);
  state.editor.boundary.rect = rect;
  state.editor.boundary.resizing = false;
  state.editor.boundary.resizeCorner = null;
  state.editor.boundary.activeInput = null;
  renderBoundaryBox();
}

function renderSelection() {
  const range = selectedRange();
  if (!range) {
    clearSelection();
    return;
  }
  const text = state.editor.chars
    .slice(range.start, range.end + 1)
    .map((c) => c.text)
    .join("");

  for (const charEl of state.editor.charElements) {
    charEl.classList.remove("selected");
  }
  els.editorSelectionInfo.textContent = `Selected ${range.end - range.start + 1} characters.`;
  els.editorText.value = text;
  syncBoundaryToSelection(range);
}

function beginSelection(index) {
  if (isImageToolActive() || isWhiteoutToolActive()) {
    return;
  }
  state.editor.selecting = true;
  state.editor.startIndex = index;
  state.editor.endIndex = index;
  renderSelection();
}

function updateSelection(index) {
  if (isImageToolActive() || isWhiteoutToolActive()) {
    return;
  }
  if (!state.editor.selecting) {
    return;
  }
  state.editor.endIndex = index;
  renderSelection();
}

function endSelection() {
  state.editor.selecting = false;
}

function renderWarnings(warnings) {
  if (!warnings?.length) {
    els.editorWarnings.classList.add("hidden");
    els.editorWarnings.textContent = "";
    return;
  }
  els.editorWarnings.classList.remove("hidden");
  els.editorWarnings.textContent = warnings.join("\n");
}

function normalizeBoundaryRect(rect) {
  if (!rect) {
    return null;
  }
  const x0 = Math.min(rect.x0, rect.x1);
  const y0 = Math.min(rect.y0, rect.y1);
  const x1 = Math.max(rect.x0, rect.x1);
  const y1 = Math.max(rect.y0, rect.y1);
  return { x0, y0, x1, y1 };
}

function boundaryHandles() {
  return [
    els.editorBoundaryHandleNw,
    els.editorBoundaryHandleNe,
    els.editorBoundaryHandleSw,
    els.editorBoundaryHandleSe,
  ].filter(Boolean);
}

function updateBoundaryInfo() {
  if (!els.boundaryInfo) {
    return;
  }
  const rect = state.editor.boundary.rect;
  if (!rect) {
    els.boundaryInfo.textContent = "No boundary drawn.";
    return;
  }
  const width = Math.max(rect.x1 - rect.x0, 0);
  const height = Math.max(rect.y1 - rect.y0, 0);
  els.boundaryInfo.textContent = `Boundary: x=${rect.x0.toFixed(1)}, y=${rect.y0.toFixed(1)}, w=${width.toFixed(1)}, h=${height.toFixed(1)} pt`;
}

function renderBoundaryBox() {
  const rect = state.editor.boundary.rect;
  if (!rect) {
    els.editorBoundaryBox.classList.add("hidden");
    els.editorBoundaryBox.removeAttribute("style");
    for (const handle of boundaryHandles()) {
      handle.classList.add("hidden");
      handle.removeAttribute("style");
    }
    updateBoundaryInfo();
    return;
  }
  const pageWidth = state.editor.pageWidth || 1;
  const pageHeight = state.editor.pageHeight || 1;
  const toPctX = (x) => `${(x / pageWidth) * 100}%`;
  const toPctY = (y) => `${(y / pageHeight) * 100}%`;
  els.editorBoundaryBox.classList.remove("hidden");
  els.editorBoundaryBox.style.left = toPctX(rect.x0);
  els.editorBoundaryBox.style.top = toPctY(rect.y0);
  els.editorBoundaryBox.style.width = `${Math.max(((rect.x1 - rect.x0) / pageWidth) * 100, 0.08)}%`;
  els.editorBoundaryBox.style.height = `${Math.max(((rect.y1 - rect.y0) / pageHeight) * 100, 0.08)}%`;
  const corners = {
    nw: { x: rect.x0, y: rect.y0 },
    ne: { x: rect.x1, y: rect.y0 },
    sw: { x: rect.x0, y: rect.y1 },
    se: { x: rect.x1, y: rect.y1 },
  };
  for (const handle of boundaryHandles()) {
    const corner = handle.dataset.corner;
    const point = corners[corner];
    handle.classList.remove("hidden");
    handle.style.left = toPctX(point.x);
    handle.style.top = toPctY(point.y);
  }
  updateBoundaryInfo();
}

function eventClientPoint(event) {
  if (event?.touches?.length) {
    return {
      x: event.touches[0].clientX,
      y: event.touches[0].clientY,
    };
  }
  if (event?.changedTouches?.length) {
    return {
      x: event.changedTouches[0].clientX,
      y: event.changedTouches[0].clientY,
    };
  }
  if (typeof event?.clientX === "number" && typeof event?.clientY === "number") {
    return { x: event.clientX, y: event.clientY };
  }
  return null;
}

function overlayPointToPage(event) {
  const client = eventClientPoint(event);
  if (!client) {
    return null;
  }
  const bounds = els.editorOverlay.getBoundingClientRect();
  if (bounds.width <= 0 || bounds.height <= 0) {
    return null;
  }
  const ratioX = Math.min(Math.max((client.x - bounds.left) / bounds.width, 0), 1);
  const ratioY = Math.min(Math.max((client.y - bounds.top) / bounds.height, 0), 1);
  return {
    x: ratioX * (state.editor.pageWidth || 1),
    y: ratioY * (state.editor.pageHeight || 1),
  };
}

function clamp(value, min, max) {
  return Math.min(Math.max(value, min), max);
}

function applyBoundaryResizePoint(point) {
  const rect = state.editor.boundary.rect;
  const corner = state.editor.boundary.resizeCorner;
  if (!rect || !corner) {
    return;
  }
  const pageWidth = state.editor.pageWidth || 1;
  const pageHeight = state.editor.pageHeight || 1;
  const minSize = 1.0;
  let { x0, y0, x1, y1 } = rect;
  if (corner === "nw") {
    x0 = clamp(Math.min(point.x, x1 - minSize), 0, x1 - minSize);
    y0 = clamp(Math.min(point.y, y1 - minSize), 0, y1 - minSize);
  } else if (corner === "ne") {
    x1 = clamp(Math.max(point.x, x0 + minSize), x0 + minSize, pageWidth);
    y0 = clamp(Math.min(point.y, y1 - minSize), 0, y1 - minSize);
  } else if (corner === "sw") {
    x0 = clamp(Math.min(point.x, x1 - minSize), 0, x1 - minSize);
    y1 = clamp(Math.max(point.y, y0 + minSize), y0 + minSize, pageHeight);
  } else if (corner === "se") {
    x1 = clamp(Math.max(point.x, x0 + minSize), x0 + minSize, pageWidth);
    y1 = clamp(Math.max(point.y, y0 + minSize), y0 + minSize, pageHeight);
  }
  state.editor.boundary.rect = normalizeBoundaryRect({ x0, y0, x1, y1 });
}

function startBoundaryResize(event, source, corner) {
  if (isImageToolActive() || isWhiteoutToolActive()) {
    return;
  }
  const rect = state.editor.boundary.rect;
  if (!rect) {
    return;
  }
  if (source === "mouse" && event.button !== 0) {
    return;
  }
  if (state.editor.boundary.activeInput && state.editor.boundary.activeInput !== source) {
    return;
  }
  event.preventDefault();
  event.stopPropagation();
  state.editor.boundary.resizing = true;
  state.editor.boundary.resizeCorner = corner;
  state.editor.boundary.activeInput = source;
}

function moveBoundaryResize(event, source) {
  if (!state.editor.boundary.resizing) {
    return;
  }
  if (state.editor.boundary.activeInput && state.editor.boundary.activeInput !== source) {
    return;
  }
  const point = overlayPointToPage(event);
  if (!point) {
    return;
  }
  event.preventDefault();
  applyBoundaryResizePoint(point);
  renderBoundaryBox();
}

function endBoundaryResize(event, source) {
  if (!state.editor.boundary.resizing) {
    if (state.editor.boundary.activeInput === source) {
      state.editor.boundary.activeInput = null;
    }
    return;
  }
  if (state.editor.boundary.activeInput && state.editor.boundary.activeInput !== source) {
    return;
  }
  event?.preventDefault?.();
  state.editor.boundary.resizing = false;
  state.editor.boundary.resizeCorner = null;
  state.editor.boundary.activeInput = null;
  renderBoundaryBox();
}

function imageHandles() {
  return [
    els.editorImageHandleNw,
    els.editorImageHandleNe,
    els.editorImageHandleSw,
    els.editorImageHandleSe,
  ].filter(Boolean);
}

function releaseImageToolState() {
  const tool = state.editor.imageTool;
  if (!tool) {
    return;
  }
  if (tool.sourceUrl) {
    URL.revokeObjectURL(tool.sourceUrl);
  }
}

function resetImageTool(keepSource = false) {
  const previous = state.editor.imageTool;
  const next = createImageToolState();
  if (
    keepSource
    && previous?.sourceUrl
    && previous?.sourceImage
    && previous?.naturalWidth > 0
    && previous?.naturalHeight > 0
  ) {
    next.active = true;
    next.sourceUrl = previous.sourceUrl;
    next.sourceImage = previous.sourceImage;
    next.sourceName = previous.sourceName;
    next.naturalWidth = previous.naturalWidth;
    next.naturalHeight = previous.naturalHeight;
    next.aspectRatio = previous.aspectRatio;
    next.rotationDeg = previous.rotationDeg;
  } else {
    releaseImageToolState();
  }
  state.editor.imageTool = next;
  syncImageRotationInputs();
  renderImageTool();
}

function resetWhiteoutTool() {
  state.editor.whiteoutTool = createWhiteoutToolState();
  renderWhiteoutTool();
}

function activateWhiteoutTool() {
  resetImageTool(false);
  clearSelection();
  state.editor.whiteoutTool = {
    ...createWhiteoutToolState(),
    active: true,
  };
  renderWhiteoutTool();
}

function syncImageRotationInputs() {
  const tool = state.editor.imageTool;
  const enabled = Boolean(tool.active && tool.sourceImage);
  els.imageRotateRange.disabled = !enabled;
  els.imageRotateNumber.disabled = !enabled;
  els.imageRotateRange.value = String(Math.round(tool.rotationDeg || 0));
  els.imageRotateNumber.value = String(Math.round(tool.rotationDeg || 0));
}

function updateImageToolInfo() {
  const tool = state.editor.imageTool;
  if (!tool.active || !tool.sourceImage) {
    els.imageToolInfo.textContent = "Select an image, then drag on the page to draw a placement box.";
    return;
  }
  const rect = tool.rect;
  if (!rect) {
    els.imageToolInfo.textContent = `${tool.sourceName || "Image"} loaded. Drag on the page to draw placement.`;
    return;
  }
  const width = Math.max(rect.x1 - rect.x0, 0);
  const height = Math.max(rect.y1 - rect.y0, 0);
  els.imageToolInfo.textContent = `Image box: ${width.toFixed(1)} x ${height.toFixed(1)} pt • rotate ${Math.round(tool.rotationDeg)} deg`;
}

function computeRotationScale(width, height, rotationDeg) {
  const radians = (rotationDeg * Math.PI) / 180;
  const cos = Math.abs(Math.cos(radians));
  const sin = Math.abs(Math.sin(radians));
  const rotatedWidth = (width * cos) + (height * sin);
  const rotatedHeight = (width * sin) + (height * cos);
  if (rotatedWidth <= 0 || rotatedHeight <= 0) {
    return 1;
  }
  return Math.min(width / rotatedWidth, height / rotatedHeight, 1);
}

function drawTransformedImageToCanvas(ctx, image, width, height, rotationDeg) {
  const scale = computeRotationScale(width, height, rotationDeg);
  ctx.clearRect(0, 0, width, height);
  ctx.save();
  ctx.translate(width / 2, height / 2);
  ctx.rotate((rotationDeg * Math.PI) / 180);
  ctx.scale(scale, scale);
  ctx.drawImage(image, -width / 2, -height / 2, width, height);
  ctx.restore();
}

function renderImageTool() {
  const tool = state.editor.imageTool;
  const hasSource = Boolean(tool.active && tool.sourceImage && tool.sourceUrl);
  const rect = tool.rect;
  const canPlace = hasSource && rect && (rect.x1 - rect.x0) >= 4 && (rect.y1 - rect.y0) >= 4;
  els.imagePlaceBtn.disabled = !canPlace;
  els.imageCancelBtn.disabled = !hasSource;
  syncImageRotationInputs();
  updateImageToolInfo();

  if (!hasSource || !rect) {
    els.editorImageGhost.classList.add("hidden");
    els.editorImageGhost.removeAttribute("style");
    els.editorImageGhost.style.backgroundImage = "";
    els.editorImageBox.classList.add("hidden");
    els.editorImageBox.removeAttribute("style");
    for (const handle of imageHandles()) {
      handle.classList.add("hidden");
      handle.removeAttribute("style");
    }
    return;
  }

  const pageWidth = state.editor.pageWidth || 1;
  const pageHeight = state.editor.pageHeight || 1;
  const widthPt = Math.max(rect.x1 - rect.x0, 0);
  const heightPt = Math.max(rect.y1 - rect.y0, 0);
  const toPctX = (x) => `${(x / pageWidth) * 100}%`;
  const toPctY = (y) => `${(y / pageHeight) * 100}%`;

  els.editorImageGhost.classList.remove("hidden");
  els.editorImageGhost.style.left = toPctX(rect.x0);
  els.editorImageGhost.style.top = toPctY(rect.y0);
  els.editorImageGhost.style.width = `${Math.max((widthPt / pageWidth) * 100, 0.08)}%`;
  els.editorImageGhost.style.height = `${Math.max((heightPt / pageHeight) * 100, 0.08)}%`;
  els.editorImageGhost.style.backgroundImage = `url("${tool.sourceUrl}")`;
  const previewScale = computeRotationScale(widthPt, heightPt, tool.rotationDeg || 0);
  els.editorImageGhost.style.transform = `rotate(${tool.rotationDeg || 0}deg) scale(${previewScale})`;

  els.editorImageBox.classList.remove("hidden");
  els.editorImageBox.style.left = toPctX(rect.x0);
  els.editorImageBox.style.top = toPctY(rect.y0);
  els.editorImageBox.style.width = `${Math.max((widthPt / pageWidth) * 100, 0.08)}%`;
  els.editorImageBox.style.height = `${Math.max((heightPt / pageHeight) * 100, 0.08)}%`;

  const corners = {
    nw: { x: rect.x0, y: rect.y0 },
    ne: { x: rect.x1, y: rect.y0 },
    sw: { x: rect.x0, y: rect.y1 },
    se: { x: rect.x1, y: rect.y1 },
  };
  for (const handle of imageHandles()) {
    const point = corners[handle.dataset.corner];
    handle.classList.remove("hidden");
    handle.style.left = toPctX(point.x);
    handle.style.top = toPctY(point.y);
  }
}

function renderWhiteoutTool() {
  const tool = state.editor.whiteoutTool;
  const rect = tool?.rect;
  if (!tool?.active || !rect) {
    els.editorWhiteoutBox.classList.add("hidden");
    els.editorWhiteoutBox.removeAttribute("style");
    if (els.editorWhiteoutBtn) {
      els.editorWhiteoutBtn.disabled = !state.editor.open;
      els.editorWhiteoutBtn.classList.toggle("active", Boolean(tool?.active));
    }
    return;
  }

  const pageWidth = state.editor.pageWidth || 1;
  const pageHeight = state.editor.pageHeight || 1;
  els.editorWhiteoutBox.classList.remove("hidden");
  els.editorWhiteoutBox.style.left = `${(rect.x0 / pageWidth) * 100}%`;
  els.editorWhiteoutBox.style.top = `${(rect.y0 / pageHeight) * 100}%`;
  els.editorWhiteoutBox.style.width = `${Math.max(((rect.x1 - rect.x0) / pageWidth) * 100, 0.08)}%`;
  els.editorWhiteoutBox.style.height = `${Math.max(((rect.y1 - rect.y0) / pageHeight) * 100, 0.08)}%`;
  if (els.editorWhiteoutBtn) {
    els.editorWhiteoutBtn.disabled = false;
    els.editorWhiteoutBtn.classList.add("active");
  }
}

function aspectRectFromAnchor(anchor, point, aspectRatio) {
  const pageWidth = state.editor.pageWidth || 1;
  const pageHeight = state.editor.pageHeight || 1;
  const ratio = Number.isFinite(aspectRatio) && aspectRatio > 0 ? aspectRatio : 1;

  const dx = point.x - anchor.x;
  const dy = point.y - anchor.y;
  const directionX = dx >= 0 ? 1 : -1;
  const directionY = dy >= 0 ? 1 : -1;
  const absDx = Math.abs(dx);
  const absDy = Math.abs(dy);

  let width = absDx;
  let height = absDy;
  if (width <= 0 && height <= 0) {
    return normalizeBoundaryRect({
      x0: anchor.x,
      y0: anchor.y,
      x1: anchor.x,
      y1: anchor.y,
    });
  }
  if (height <= 0) {
    height = width / ratio;
  } else if (width <= 0) {
    width = height * ratio;
  } else if ((width / height) > ratio) {
    height = width / ratio;
  } else {
    width = height * ratio;
  }

  const maxWidth = directionX > 0 ? (pageWidth - anchor.x) : anchor.x;
  const maxHeight = directionY > 0 ? (pageHeight - anchor.y) : anchor.y;
  let fitScale = 1;
  if (width > maxWidth && width > 0) {
    fitScale = Math.min(fitScale, maxWidth / width);
  }
  if (height > maxHeight && height > 0) {
    fitScale = Math.min(fitScale, maxHeight / height);
  }
  width *= fitScale;
  height *= fitScale;

  const x1 = anchor.x + (directionX * width);
  const y1 = anchor.y + (directionY * height);
  return normalizeBoundaryRect({ x0: anchor.x, y0: anchor.y, x1, y1 });
}

function moveRectWithinPage(rect, deltaX, deltaY) {
  const pageWidth = state.editor.pageWidth || 1;
  const pageHeight = state.editor.pageHeight || 1;
  const minDeltaX = -rect.x0;
  const maxDeltaX = pageWidth - rect.x1;
  const minDeltaY = -rect.y0;
  const maxDeltaY = pageHeight - rect.y1;
  const safeDeltaX = clamp(deltaX, minDeltaX, maxDeltaX);
  const safeDeltaY = clamp(deltaY, minDeltaY, maxDeltaY);
  return {
    x0: rect.x0 + safeDeltaX,
    y0: rect.y0 + safeDeltaY,
    x1: rect.x1 + safeDeltaX,
    y1: rect.y1 + safeDeltaY,
  };
}

function setImageRotationDeg(rawValue) {
  const parsed = Number.parseFloat(rawValue);
  const value = Number.isFinite(parsed) ? clamp(parsed, -180, 180) : 0;
  state.editor.imageTool.rotationDeg = value;
  syncImageRotationInputs();
  renderImageTool();
}

function startImageDraw(event) {
  const tool = state.editor.imageTool;
  if (!isImageToolActive() || state.editor.boundary.resizing) {
    return;
  }
  if (event.button !== 0) {
    return;
  }
  const point = overlayPointToPage(event);
  if (!point) {
    return;
  }
  event.preventDefault();
  tool.interaction = "draw";
  tool.pointerId = event.pointerId ?? null;
  tool.drawAnchor = point;
  tool.dragStartPoint = point;
  tool.startRect = null;
  tool.resizeCorner = null;
  tool.rect = normalizeBoundaryRect({ x0: point.x, y0: point.y, x1: point.x, y1: point.y });
  renderImageTool();
}

function startWhiteoutDraw(event) {
  const tool = state.editor.whiteoutTool;
  if (!tool?.active || state.editor.boundary.resizing || isImageToolActive()) {
    return;
  }
  if (event.button !== 0) {
    return;
  }
  const point = overlayPointToPage(event);
  if (!point) {
    return;
  }
  event.preventDefault();
  tool.interaction = "draw";
  tool.pointerId = event.pointerId ?? null;
  tool.drawAnchor = point;
  tool.rect = normalizeBoundaryRect({ x0: point.x, y0: point.y, x1: point.x, y1: point.y });
  renderWhiteoutTool();
}

function startImageMove(event) {
  const tool = state.editor.imageTool;
  if (!isImageToolActive() || !tool.rect || state.editor.boundary.resizing) {
    return;
  }
  if (event.button !== 0) {
    return;
  }
  const point = overlayPointToPage(event);
  if (!point) {
    return;
  }
  event.preventDefault();
  event.stopPropagation();
  tool.interaction = "move";
  tool.pointerId = event.pointerId ?? null;
  tool.dragStartPoint = point;
  tool.startRect = { ...tool.rect };
  tool.drawAnchor = null;
  tool.resizeCorner = null;
}

function oppositeCornerPoint(rect, corner) {
  if (corner === "nw") {
    return { x: rect.x1, y: rect.y1 };
  }
  if (corner === "ne") {
    return { x: rect.x0, y: rect.y1 };
  }
  if (corner === "sw") {
    return { x: rect.x1, y: rect.y0 };
  }
  return { x: rect.x0, y: rect.y0 };
}

function startImageResize(event, corner) {
  const tool = state.editor.imageTool;
  if (!isImageToolActive() || !tool.rect || state.editor.boundary.resizing) {
    return;
  }
  if (event.button !== 0) {
    return;
  }
  const point = overlayPointToPage(event);
  if (!point) {
    return;
  }
  event.preventDefault();
  event.stopPropagation();
  tool.interaction = "resize";
  tool.pointerId = event.pointerId ?? null;
  tool.dragStartPoint = point;
  tool.startRect = { ...tool.rect };
  tool.resizeCorner = corner;
  tool.drawAnchor = oppositeCornerPoint(tool.rect, corner);
}

function moveImageInteraction(event) {
  const tool = state.editor.imageTool;
  if (!tool.interaction || !isImageToolActive() || state.editor.boundary.resizing) {
    return;
  }
  if (tool.pointerId != null && event.pointerId != null && event.pointerId !== tool.pointerId) {
    return;
  }
  const point = overlayPointToPage(event);
  if (!point) {
    return;
  }
  event.preventDefault();

  if (tool.interaction === "draw" || tool.interaction === "resize") {
    if (!tool.drawAnchor) {
      return;
    }
    tool.rect = aspectRectFromAnchor(tool.drawAnchor, point, tool.aspectRatio || 1);
  } else if (tool.interaction === "move") {
    if (!tool.startRect || !tool.dragStartPoint) {
      return;
    }
    const deltaX = point.x - tool.dragStartPoint.x;
    const deltaY = point.y - tool.dragStartPoint.y;
    tool.rect = moveRectWithinPage(tool.startRect, deltaX, deltaY);
  }
  renderImageTool();
}

function moveWhiteoutInteraction(event) {
  const tool = state.editor.whiteoutTool;
  if (!tool?.active || tool.interaction !== "draw" || !tool.drawAnchor) {
    return;
  }
  if (tool.pointerId != null && event.pointerId != null && event.pointerId !== tool.pointerId) {
    return;
  }
  const point = overlayPointToPage(event);
  if (!point) {
    return;
  }
  event.preventDefault();
  tool.rect = normalizeBoundaryRect({
    x0: tool.drawAnchor.x,
    y0: tool.drawAnchor.y,
    x1: point.x,
    y1: point.y,
  });
  renderWhiteoutTool();
}

async function endWhiteoutInteraction(event) {
  const tool = state.editor.whiteoutTool;
  if (!tool?.active || tool.interaction !== "draw") {
    return;
  }
  if (tool.pointerId != null && event?.pointerId != null && event.pointerId !== tool.pointerId) {
    return;
  }
  event?.preventDefault?.();
  const rect = tool.rect;
  tool.interaction = null;
  tool.pointerId = null;
  tool.drawAnchor = null;
  renderWhiteoutTool();

  if (!rect || (rect.x1 - rect.x0) < 1 || (rect.y1 - rect.y0) < 1) {
    resetWhiteoutTool();
    setStatus("Whiteout canceled: draw a larger box.", true);
    return;
  }

  try {
    await whiteoutEditorRect(rect);
  } catch (error) {
    const message = error?.message || "Failed to whiteout selection.";
    resetWhiteoutTool();
    setStatus(message, true);
    renderWarnings([message]);
  }
}

function endImageInteraction(event) {
  const tool = state.editor.imageTool;
  if (!tool.interaction) {
    return;
  }
  if (tool.pointerId != null && event?.pointerId != null && event.pointerId !== tool.pointerId) {
    return;
  }
  event?.preventDefault?.();
  tool.interaction = null;
  tool.pointerId = null;
  tool.resizeCorner = null;
  tool.drawAnchor = null;
  tool.dragStartPoint = null;
  tool.startRect = null;
  const rect = tool.rect;
  if (rect && ((rect.x1 - rect.x0) < 0.5 || (rect.y1 - rect.y0) < 0.5)) {
    tool.rect = null;
  }
  renderImageTool();
}

async function loadImageForTool(file) {
  if (!file) {
    throw new Error("Choose an image file first.");
  }
  if (file.type && !file.type.startsWith("image/")) {
    throw new Error("Only image files are supported.");
  }

  const url = URL.createObjectURL(file);
  try {
    const image = await new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => reject(new Error("Failed to load image preview."));
      img.src = url;
    });
    if (!image.naturalWidth || !image.naturalHeight) {
      throw new Error("Image has invalid dimensions.");
    }
    releaseImageToolState();
    state.editor.imageTool = {
      ...createImageToolState(),
      active: true,
      sourceUrl: url,
      sourceImage: image,
      sourceName: file.name,
      naturalWidth: image.naturalWidth,
      naturalHeight: image.naturalHeight,
      aspectRatio: image.naturalWidth / image.naturalHeight,
    };
    syncImageRotationInputs();
    renderImageTool();
  } catch (error) {
    URL.revokeObjectURL(url);
    throw error;
  }
}

function buildPlacementExportSize(rect) {
  const widthPt = Math.max(rect.x1 - rect.x0, 0);
  const heightPt = Math.max(rect.y1 - rect.y0, 0);
  return {
    widthPx: Math.round(clamp(widthPt * 3, 64, 4096)),
    heightPx: Math.round(clamp(heightPt * 3, 64, 4096)),
  };
}

async function buildPlacementImageBlob() {
  const tool = state.editor.imageTool;
  if (!tool.rect || !tool.sourceImage) {
    throw new Error("Draw an image placement box first.");
  }
  const { widthPx, heightPx } = buildPlacementExportSize(tool.rect);
  const canvas = document.createElement("canvas");
  canvas.width = widthPx;
  canvas.height = heightPx;
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    throw new Error("Failed to render image placement.");
  }
  drawTransformedImageToCanvas(ctx, tool.sourceImage, widthPx, heightPx, tool.rotationDeg || 0);
  const blob = await new Promise((resolve) => {
    canvas.toBlob(resolve, "image/png");
  });
  if (!blob) {
    throw new Error("Failed to encode transformed image.");
  }
  return blob;
}

async function placeImageOnPage() {
  ensureEditorOpen();
  const tool = state.editor.imageTool;
  const rect = tool.rect;
  if (!rect || !tool.sourceImage) {
    throw new Error("Draw an image placement box first.");
  }
  if ((rect.x1 - rect.x0) < 4 || (rect.y1 - rect.y0) < 4) {
    throw new Error("Image placement rectangle is too small.");
  }

  const imageBlob = await buildPlacementImageBlob();
  const payload = new FormData();
  payload.append("revision", String(state.editor.revision));
  payload.append("x0", String(rect.x0));
  payload.append("y0", String(rect.y0));
  payload.append("x1", String(rect.x1));
  payload.append("y1", String(rect.y1));
  payload.append("preserve_widgets", els.imagePreserveWidgets?.checked ? "1" : "0");
  payload.append("image_file", imageBlob, "placed-image.png");

  const response = await fetch(
    `/api/session/${state.sessionId}/page/${state.editor.pageIndex}/editor/insert-image`,
    {
      method: "POST",
      body: payload,
    },
  );
  const model = await parseResponse(response);
  const keepSource = Boolean(tool.sourceImage);
  renderEditorModel(model);
  resetImageTool(keepSource);
  setStatus("Image placed.");
}

function renderEditorOverlay() {
  els.editorOverlay.innerHTML = "";
  state.editor.charElements = [];

  if (!state.editor.chars.length) {
    clearSelection();
    renderImageTool();
    return;
  }

  const pageWidth = state.editor.pageWidth || 1;
  const pageHeight = state.editor.pageHeight || 1;
  const fragment = document.createDocumentFragment();

  for (let idx = 0; idx < state.editor.chars.length; idx += 1) {
    const char = state.editor.chars[idx];
    const [x0, y0, x1, y1] = char.bbox;
    const widthPct = Math.max(((x1 - x0) / pageWidth) * 100, 0.12);
    const heightPct = Math.max(((y1 - y0) / pageHeight) * 100, 0.22);

    const el = document.createElement("span");
    el.className = "editor-char";
    el.style.left = `${(x0 / pageWidth) * 100}%`;
    el.style.top = `${(y0 / pageHeight) * 100}%`;
    el.style.width = `${widthPct}%`;
    el.style.height = `${heightPct}%`;
    el.title = char.text === " " ? "[space]" : char.text;
    el.dataset.index = String(idx);

    el.addEventListener("pointerdown", (event) => {
      if (state.editor.boundary.resizing || isImageToolActive() || isWhiteoutToolActive()) {
        return;
      }
      if (event.button !== 0) {
        return;
      }
      event.preventDefault();
      beginSelection(idx);
    });
    el.addEventListener("pointerenter", () => {
      if (isImageToolActive() || isWhiteoutToolActive()) {
        return;
      }
      updateSelection(idx);
    });

    state.editor.charElements.push(el);
    fragment.appendChild(el);
  }

  els.editorOverlay.appendChild(fragment);
  renderBoundaryBox();
  renderImageTool();
  renderWhiteoutTool();
}

function renderEditorModel(model) {
  state.editor.pageIndex = model.page_index;
  state.editor.revision = model.revision;
  state.editor.chars = model.chars || [];
  state.editor.pageWidth = model.page_width || 1;
  state.editor.pageHeight = model.page_height || 1;
  state.editor.warnings = model.warnings || [];
  state.editor.supportedFallbackFonts = model.supported_fallback_fonts || [];

  if (els.styleFontNameOptions) {
    els.styleFontNameOptions.innerHTML = "";
    const fragment = document.createDocumentFragment();
    for (const fontName of state.editor.supportedFallbackFonts) {
      const option = document.createElement("option");
      option.value = fontName;
      fragment.appendChild(option);
    }
    els.styleFontNameOptions.appendChild(fragment);
  }

  els.editorTitle.textContent = `Page ${model.page_index + 1} Editor`;
  els.editorSubtitle.textContent = `Revision ${model.revision} • ${model.chars.length} characters`;
  els.editorImage.src = `${model.preview_url}&t=${Date.now()}`;
  renderWarnings(model.warnings);
  clearSelection();
  renderEditorOverlay();
  renderBoundaryBox();
  renderImageTool();
  renderWhiteoutTool();
}

async function uploadPdf() {
  const file = els.uploadInput.files?.[0];
  if (!file) {
    throw new Error("Pick a PDF first.");
  }
  const desiredName = normalizePdfFilename(els.renameInput?.value) || file.name;
  const response = await fetch("/api/upload", {
    method: "POST",
    headers: {
      "Content-Type": "application/pdf",
      "X-Filename": desiredName,
    },
    body: file,
  });
  const data = await parseResponse(response);
  hydrateSession(data);
  setStatus(`Uploaded ${data.filename} (${data.page_count} pages).`);
}

async function refreshSessionInfo() {
  ensureSession();
  const response = await fetch(`/api/session/${state.sessionId}`);
  const data = await parseResponse(response);
  hydrateSession(data);
}

async function openEditorForPage(pageIndex) {
  try {
    ensureSession();
    if (state.editor.open) {
      throw new Error("Finish the open page editor before opening another page.");
    }
    const response = await fetch(
      `/api/session/${state.sessionId}/page/${pageIndex}/editor/start`,
      { method: "POST" },
    );
    const model = await parseResponse(response);
    openModal();
    renderEditorModel(model);
    setStatus(`Opened editor for page ${pageIndex + 1}.`);
  } catch (error) {
    setStatus(error.message, true);
  }
}

function buildStyleOverride() {
  if (!els.styleEnable.checked) {
    return null;
  }
  const style = {};
  const fontName = els.styleFontName.value.trim();
  if (fontName) {
    style.font_name = fontName;
  }
  const fontSize = Number.parseFloat(els.styleFontSize.value);
  if (Number.isFinite(fontSize) && fontSize > 0) {
    style.font_size = fontSize;
  }
  if (els.styleColorEnable.checked) {
    style.color_rgb = hexToRgb01(els.styleColor.value);
  }
  return Object.keys(style).length ? style : null;
}

function buildFitOptions() {
  const mode = els.fitMode.value;
  if (mode !== "spacing_then_font") {
    return null;
  }

  const minLineHeight = Number.parseFloat(els.fitMinLineHeight.value);
  const lineHeightStep = Number.parseFloat(els.fitLineHeightStep.value);
  const fit = { mode };
  if (Number.isFinite(minLineHeight) && minLineHeight >= 0.5 && minLineHeight <= 1) {
    fit.min_line_height = minLineHeight;
  }
  if (Number.isFinite(lineHeightStep) && lineHeightStep > 0 && lineHeightStep <= 0.5) {
    fit.line_height_step = lineHeightStep;
  }
  return fit;
}

function buildBoundaryBox() {
  const rect = state.editor.boundary.rect;
  if (!rect) {
    return null;
  }
  return {
    x0: rect.x0,
    y0: rect.y0,
    x1: rect.x1,
    y1: rect.y1,
  };
}

async function applySelectionEdit(replacementText) {
  ensureEditorOpen();
  const range = selectedRange();
  if (!range) {
    throw new Error("Select text on the page first.");
  }

  const startChar = state.editor.chars[range.start];
  const endChar = state.editor.chars[range.end];
  const payload = {
    revision: state.editor.revision,
    start_char_id: startChar.char_id,
    end_char_id: endChar.char_id,
    replacement_text: replacementText,
  };
  const styleOverride = buildStyleOverride();
  if (styleOverride) {
    payload.style_override = styleOverride;
  }
  const fitOptions = buildFitOptions();
  if (fitOptions) {
    payload.fit_options = fitOptions;
  }
  const boundaryBox = buildBoundaryBox();
  if (boundaryBox) {
    payload.boundary_box = boundaryBox;
  }

  const response = await fetch(
    `/api/session/${state.sessionId}/page/${state.editor.pageIndex}/editor/apply`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  const model = await parseResponse(response);
  renderEditorModel(model);
  setStatus("Selection updated.");
}

async function whiteoutEditorRect(rect) {
  ensureEditorOpen();
  const payload = {
    revision: state.editor.revision,
    x0: rect.x0,
    y0: rect.y0,
    x1: rect.x1,
    y1: rect.y1,
  };
  const response = await fetch(
    `/api/session/${state.sessionId}/page/${state.editor.pageIndex}/editor/whiteout`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  const model = await parseResponse(response);
  resetWhiteoutTool();
  renderEditorModel(model);
  setStatus("Whiteout applied.");
}

async function undoEditor() {
  ensureEditorOpen();
  const response = await fetch(
    `/api/session/${state.sessionId}/page/${state.editor.pageIndex}/editor/undo`,
    {
      method: "POST",
    },
  );
  const model = await parseResponse(response);
  renderEditorModel(model);
  setStatus("Undo applied.");
}

async function redoEditor() {
  ensureEditorOpen();
  const response = await fetch(
    `/api/session/${state.sessionId}/page/${state.editor.pageIndex}/editor/redo`,
    {
      method: "POST",
    },
  );
  const model = await parseResponse(response);
  renderEditorModel(model);
  setStatus("Redo applied.");
}

async function saveEditorPage() {
  ensureEditorOpen();
  const response = await fetch(
    `/api/session/${state.sessionId}/page/${state.editor.pageIndex}/editor/save`,
    {
      method: "POST",
    },
  );
  const session = await parseResponse(response);
  closeModal();
  hydrateSession(session);
  setStatus(`Saved edits to page ${state.editor.pageIndex + 1}.`);
}

async function cancelEditor() {
  ensureEditorOpen();
  await parseResponse(
    await fetch(`/api/session/${state.sessionId}/page/${state.editor.pageIndex}/editor/cancel`, {
      method: "POST",
    }),
  );
  closeModal();
  setStatus("Canceled page editor changes.");
}

async function applyPageOrganization() {
  ensureSession();
  if (state.editor.open) {
    throw new Error("Close the page editor before organizing pages.");
  }
  const order = state.pages.filter((p) => !p.removed).map((p) => p.index);
  if (!order.length) {
    throw new Error("At least one page must remain.");
  }
  const response = await fetch(`/api/session/${state.sessionId}/organize`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ order }),
  });
  const data = await parseResponse(response);
  hydrateSession(data);
  setStatus(`Page organization applied. Total pages: ${data.page_count}.`);
}

async function appendPdf() {
  ensureSession();
  if (state.editor.open) {
    throw new Error("Close the page editor before appending pages.");
  }
  const addFile = els.appendInput.files?.[0];
  if (!addFile) {
    throw new Error("Pick a second PDF to append.");
  }

  const uploadResponse = await fetch("/api/upload", {
    method: "POST",
    headers: {
      "Content-Type": "application/pdf",
      "X-Filename": addFile.name,
    },
    body: addFile,
  });
  const source = await parseResponse(uploadResponse);

  const appendResponse = await fetch(`/api/session/${state.sessionId}/append`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source_session_id: source.session_id }),
  });
  const data = await parseResponse(appendResponse);
  hydrateSession(data);
  setStatus(`Appended ${source.page_count} pages from ${source.filename}.`);
}

async function downloadPdf() {
  ensureSession();
  if (state.editor.open) {
    throw new Error("Close the page editor before downloading.");
  }
  await flushRenameSave();
  window.location.href = `/api/session/${state.sessionId}/download`;
}

async function applyBulkReplace() {
  ensureSession();
  const findText = els.findText.value.trim();
  if (!findText) {
    throw new Error("Enter the text to find.");
  }
  const response = await fetch(`/api/session/${state.sessionId}/replace-text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      find_text: findText,
      replace_text: els.replaceText.value,
      case_sensitive: els.caseSensitive.checked,
    }),
  });
  const data = await parseResponse(response);
  setStatus(`Text replace complete. Replacements: ${data.replacements}.`);
  await refreshSessionInfo();
}

els.uploadInput.addEventListener("change", () => {
  const file = els.uploadInput.files?.[0];
  if (!file) {
    return;
  }
  syncRenameSuggestion(file.name);
});

els.renameInput.addEventListener("input", () => {
  if (!state.sessionId) {
    return;
  }
  scheduleRenameSave();
});

els.renameInput.addEventListener("blur", async () => {
  try {
    await flushRenameSave();
  } catch (error) {
    setStatus(error.message, true);
  }
});

els.uploadBtn.addEventListener("click", async () => {
  try {
    await uploadPdf();
  } catch (error) {
    setStatus(error.message, true);
  }
});

els.applyOrganizeBtn.addEventListener("click", async () => {
  try {
    await applyPageOrganization();
  } catch (error) {
    setStatus(error.message, true);
  }
});

els.appendBtn.addEventListener("click", async () => {
  try {
    await appendPdf();
  } catch (error) {
    setStatus(error.message, true);
  }
});

els.downloadBtn.addEventListener("click", async () => {
  try {
    await downloadPdf();
  } catch (error) {
    setStatus(error.message, true);
  }
});

els.editorReplaceBtn.addEventListener("click", async () => {
  try {
    await applySelectionEdit(els.editorText.value);
  } catch (error) {
    const message = error?.message || "Failed to replace selection.";
    renderWarnings([message]);
    setStatus(message, true);
  }
});

els.editorDeleteBtn.addEventListener("click", async () => {
  try {
    await applySelectionEdit("");
  } catch (error) {
    const message = error?.message || "Failed to delete selection.";
    renderWarnings([message]);
    setStatus(message, true);
  }
});

els.editorWhiteoutBtn.addEventListener("click", () => {
  if (!state.editor.open) {
    return;
  }
  activateWhiteoutTool();
  setStatus("Whiteout tool active. Draw a box on the page.");
});

els.editorUndoBtn.addEventListener("click", async () => {
  try {
    await undoEditor();
  } catch (error) {
    setStatus(error.message, true);
  }
});

els.editorRedoBtn.addEventListener("click", async () => {
  try {
    await redoEditor();
  } catch (error) {
    setStatus(error.message, true);
  }
});

els.editorSaveBtn.addEventListener("click", async () => {
  try {
    await saveEditorPage();
  } catch (error) {
    setStatus(error.message, true);
  }
});

els.editorCancelBtn.addEventListener("click", async () => {
  try {
    await cancelEditor();
  } catch (error) {
    setStatus(error.message, true);
  }
});

els.editorCancelTopBtn.addEventListener("click", async () => {
  try {
    await cancelEditor();
  } catch (error) {
    setStatus(error.message, true);
  }
});

if (els.boundaryClearBtn) {
  els.boundaryClearBtn.addEventListener("click", () => {
    state.editor.boundary.rect = null;
    state.editor.boundary.resizing = false;
    state.editor.boundary.resizeCorner = null;
    state.editor.boundary.activeInput = null;
    renderBoundaryBox();
  });
}

els.insertImageBtn.addEventListener("click", () => {
  if (!state.editor.open) {
    return;
  }
  els.insertImageInput.click();
});

els.insertImageInput.addEventListener("change", async () => {
  try {
    const file = els.insertImageInput.files?.[0];
    if (!file) {
      return;
    }
    await loadImageForTool(file);
    els.insertImageInput.value = "";
    setStatus(`Loaded image: ${file.name}`);
  } catch (error) {
    els.insertImageInput.value = "";
    setStatus(error.message, true);
  }
});

els.imageRotateRange.addEventListener("input", (event) => {
  setImageRotationDeg(event.target.value);
});

els.imageRotateNumber.addEventListener("input", (event) => {
  setImageRotationDeg(event.target.value);
});

els.imagePlaceBtn.addEventListener("click", async () => {
  try {
    await placeImageOnPage();
  } catch (error) {
    const message = error?.message || "Failed to place image.";
    setStatus(message, true);
    renderWarnings([message]);
  }
});

els.imageCancelBtn.addEventListener("click", () => {
  resetImageTool(false);
  setStatus("Image tool canceled.");
});

els.editorOverlay.addEventListener("pointerdown", (event) => {
  if (isWhiteoutToolActive()) {
    startWhiteoutDraw(event);
    return;
  }
  if (!isImageToolActive()) {
    return;
  }
  startImageDraw(event);
});

els.editorImageBox.addEventListener("pointerdown", (event) => {
  startImageMove(event);
});

for (const handle of imageHandles()) {
  const corner = handle.dataset.corner;
  handle.addEventListener("pointerdown", (event) => startImageResize(event, corner));
}

const boundaryCornerHandles = [
  els.editorBoundaryHandleNw,
  els.editorBoundaryHandleNe,
  els.editorBoundaryHandleSw,
  els.editorBoundaryHandleSe,
];

for (const handle of boundaryCornerHandles) {
  if (!handle) {
    continue;
  }
  const corner = handle.dataset.corner;
  handle.addEventListener("pointerdown", (event) => startBoundaryResize(event, "pointer", corner));
  handle.addEventListener("mousedown", (event) => startBoundaryResize(event, "mouse", corner));
  handle.addEventListener("touchstart", (event) => startBoundaryResize(event, "touch", corner), {
    passive: false,
  });
}

window.addEventListener("pointermove", (event) => {
  moveBoundaryResize(event, "pointer");
  moveImageInteraction(event);
  moveWhiteoutInteraction(event);
});
window.addEventListener("pointerup", async (event) => {
  endBoundaryResize(event, "pointer");
  endImageInteraction(event);
  await endWhiteoutInteraction(event);
  endSelection();
});

window.addEventListener("mousemove", (event) => moveBoundaryResize(event, "mouse"));
window.addEventListener("mouseup", (event) => endBoundaryResize(event, "mouse"));

window.addEventListener("touchmove", (event) => moveBoundaryResize(event, "touch"), { passive: false });
window.addEventListener("touchend", (event) => endBoundaryResize(event, "touch"), { passive: false });

window.addEventListener("keydown", async (event) => {
  if (event.key === "Escape" && state.editor.open) {
    if (isImageToolActive()) {
      resetImageTool(false);
      setStatus("Image tool canceled.");
      return;
    }
    if (isWhiteoutToolActive()) {
      resetWhiteoutTool();
      setStatus("Whiteout tool canceled.");
      return;
    }
    try {
      await cancelEditor();
    } catch (error) {
      setStatus(error.message, true);
    }
  }
});

if (ENABLE_BULK_REPLACE) {
  els.replaceBtn.addEventListener("click", async () => {
    try {
      await applyBulkReplace();
    } catch (error) {
      setStatus(error.message, true);
    }
  });
}

hideBulkReplaceForMvp();
