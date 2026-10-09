import {
  markdownFragment,
  enhanceMarkdown,
  renderCode,
  sanitize,
  safeSvg,
  loadPdf,
  renderPdfPage,
  escape,
} from "../../src/renderers.js";
const $ = (selector) => document.querySelector(selector);
let csrf = "",
  current = null,
  editor = null,
  dirty = false,
  loadId = 0,
  renderAbort = null,
  draftTimer = null,
  previewTimer = null,
  pdf = null;
let saveBusy = false;
let libraryPage = 1,
  libraryQuery = "",
  jobsTimer = null,
  selectedSource = "",
  folderPath = "";
const editorId = (sessionStorage.docscopeEditor ||= crypto
  .randomUUID()
  .replaceAll("-", ""));
function toast(message) {
  $("#toast").textContent = message;
  $("#toast").hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => ($("#toast").hidden = true), 6000);
}
async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      ...(options.body && !(options.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...(csrf ? { "X-DocScope-CSRF": csrf } : {}),
      ...options.headers,
    },
  });
  if (!response.ok) {
    let body;
    try {
      body = await response.json();
    } catch {}
    const error = new Error(
      body?.message || body?.error || `Request failed (${response.status})`,
    );
    error.code = body?.code;
    error.status = response.status;
    error.details = body?.details;
    throw error;
  }
  return response.status === 204 ? null : response.json();
}
const post = (path, body = {}) =>
  api(path, { method: "POST", body: JSON.stringify(body) });
function notice(message, error = false) {
  const div = document.createElement("div");
  div.className = `notice${error ? " error" : ""}`;
  div.textContent = message;
  $("#document-warnings").append(div);
  return div;
}
async function ask(
  title,
  message,
  { input = "", label = "Name", ok = "Continue" } = {},
) {
  const dialog = $("#message-dialog");
  $("#message-title").textContent = title;
  $("#message-text").textContent = message;
  $("#message-ok").textContent = ok;
  $("#message-extra").replaceChildren();
  let field;
  if (input !== null && input !== "") {
    const l = document.createElement("label");
    l.textContent = label;
    field = document.createElement("input");
    field.value = input;
    field.style.width = "100%";
    l.append(field);
    $("#message-extra").append(l);
  }
  dialog.showModal();
  return new Promise((resolve) =>
    dialog.addEventListener(
      "close",
      () =>
        resolve(
          dialog.returnValue === "ok" ? (field ? field.value : true) : null,
        ),
      { once: true },
    ),
  );
}
async function connect() {
  const params = new URLSearchParams(location.hash.slice(1));
  const token = params.get("connect");
  if (token) {
    history.replaceState(null, "", location.pathname + location.search);
    const session = await post("/api/session", { token });
    csrf = session.csrf_token;
  } else csrf = (await api("/api/session")).csrf_token;
}
let lastPreferences = "";
let preferencesAvailable = true;
async function rememberFolder() {
  if (!preferencesAvailable) return;
  const body = JSON.stringify({
    source_id: selectedSource,
    path: folderPath,
    query: libraryQuery,
    search_mode: $("#search-mode").value,
    sort_by: $("#filter-sort").value,
    format: $("#filter-format").value,
  });
  if (body !== lastPreferences) {
    try {
      await api("/api/v1/preferences/browser", { method: "PUT", body });
      lastPreferences = body;
    } catch (error) {
      if (error.status === 401) throw error;
      // A preference write must never hide files, including during an app update.
      if (error.status === 404) preferencesAvailable = false;
      else
        toast("Files remain available. Folder preferences could not be saved.");
    }
  }
}
async function loadLibrary() {
  const sequence = ++loadLibrary.sequence;
  syncFolderSelection();
  await rememberFolder();
  if (
    selectedSource &&
    (!libraryQuery || $("#search-mode").value === "filename")
  )
    return loadFolder(sequence);
  $("#library-status").textContent = "Loading documents…";
  const filter = $("#filter-format").value;
  let result, items, total;
  const query = new URLSearchParams({
    q: libraryQuery || "*",
    limit: "50",
    offset: String((libraryPage - 1) * 50),
    sort_by: $("#filter-sort").value,
    facets: "false",
  });
  if (filter) query.set("format", filter);
  if (selectedSource) query.set("source_id", selectedSource);
  result = await api(`/api/v1/search?${query}`);
  items = result.results.map((item) => ({ ...item, id: item.document_id }));
  total = result.total;
  if (sequence !== loadLibrary.sequence) return;
  const rows = items.map((item) => {
    const row = document.createElement("tr");
    row.innerHTML = `<td><a class="title-link" href="/documents/${encodeURIComponent(item.id)}">${escape(item.title)}</a>${item.snippet ? `<p class="snippet">${escape(item.snippet.slice(0, 180))}</p>` : ""}</td><td><span class="file-label">${escape(item.format)}</span></td><td>${escape(item.path)}</td><td>${item.modified_at ? escape(new Date(item.modified_at).toLocaleDateString()) : "—"}</td>`;
    row.querySelector("a").onclick = (event) => {
      event.preventDefault();
      navigate(item.id);
    };
    return row;
  });
  $("#document-list").replaceChildren(...rows);
  $("#empty-state").hidden = total > 0;
  $("#library-status").textContent =
    `${total} indexed document${total === 1 ? "" : "s"}${libraryQuery ? " matching your search" : ""}${selectedSource ? " in the selected folder and its subfolders" : ""}`;
  $("#empty-state h2").textContent = libraryQuery
    ? "No indexed matches"
    : "Open your development docs folder";
  $("#empty-state p").textContent = libraryQuery
    ? "Try another search, search filenames, or index the folder to include its latest contents."
    : "Choose a folder to browse and read documents immediately. Index it when you want to search their contents.";
  const nav = $("#pagination");
  nav.replaceChildren();
  if (total > 50) {
    for (const [label, delta, disabled] of [
      ["Previous", -1, libraryPage === 1],
      ["Next", 1, libraryPage * 50 >= total],
    ]) {
      const button = document.createElement("button");
      button.textContent = label;
      button.disabled = disabled;
      button.onclick = () => {
        libraryPage += delta;
        loadLibrary().catch(showError);
      };
      nav.append(button);
    }
  }
  const stats = await api("/api/v1/health/stats").catch(() => null);
  if (stats) {
    $("#stat-total-docs").textContent = stats.documents?.total ?? total;
    $("#stat-categories").textContent = stats.organization?.categories ?? 0;
    $("#stat-tags").textContent = stats.organization?.tags ?? 0;
  } else $("#stat-total-docs").textContent = total;
}
loadLibrary.sequence = 0;
function showError(error) {
  toast(error.message || String(error));
}
async function persistDraft() {
  clearTimeout(draftTimer);
  if (!editor || !dirty) return;
  const content = $("#markdown-editor").value;
  const key = `docscope-draft:${current.document_id}:${editorId}`;
  try {
    localStorage.setItem(
      key,
      JSON.stringify({ content, base_revision: editor.revision }),
    );
  } catch {}
  await api(`/api/v1/documents/${current.document_id}/drafts/${editorId}`, {
    method: "PUT",
    body: JSON.stringify({ content, base_revision: editor.revision }),
  });
  $("#save-state").textContent =
    "Unsaved changes · draft recovered automatically on reopening";
}
async function canLeave() {
  if (saveBusy) {
    toast("The save is still finishing.");
    return false;
  }
  if (!dirty) return true;
  try {
    await persistDraft();
  } catch (error) {
    showError(error);
    return false;
  }
  return Boolean(
    await ask(
      "Keep this draft and leave?",
      "Your original has not been changed. Save first to update the original, or keep this draft for later.",
      { ok: "Keep draft & leave" },
    ),
  );
}
async function navigate(id, replace = false) {
  if (!(await canLeave())) return;
  closeEditor();
  if (id) {
    history[replace ? "replaceState" : "pushState"](
      null,
      "",
      `/documents/${id}`,
    );
    await openDocument(id);
  } else {
    history.pushState(null, "", "/");
    $("#reader").hidden = true;
    $("#library").hidden = false;
    current = null;
    await loadLibrary();
  }
}
async function openDocument(id) {
  const sequence = ++loadId;
  renderAbort?.abort();
  renderAbort = new AbortController();
  $("#library").hidden = true;
  $("#reader").hidden = false;
  $("#document-content").textContent = "Opening document…";
  $("#document-warnings").replaceChildren();
  $("#outline").replaceChildren();
  $("#format-toolbar").replaceChildren();
  $("#format-toolbar").hidden = true;
  try {
    const preview = await api(
      `/api/v1/documents/${encodeURIComponent(id)}/preview`,
    );
    if (sequence !== loadId) return;
    current = preview;
    $("#document-title").textContent = preview.title;
    $("#document-path").textContent = preview.path;
    $("#edit-btn").hidden = !preview.editable;
    document.title = `${preview.title} · DocScope`;
    for (const warning of preview.warnings || []) notice(warning);
    await renderPreview(preview, sequence);
    if (preview.editable) {
      const drafts = await api(`/api/v1/documents/${id}/drafts`);
      if (sequence !== loadId) return;
      if (drafts.items.length) {
        const n = notice("An unsaved Markdown draft is available. ");
        const b = document.createElement("button");
        b.textContent = "Recover draft";
        b.onclick = () =>
          startEditor(
            drafts.items.sort((a, b) =>
              b.updated_at.localeCompare(a.updated_at),
            )[0],
          );
        n.append(b);
      }
    }
  } catch (error) {
    if (sequence !== loadId) return;
    $("#document-content").replaceChildren();
    notice(error.message, true);
  }
}
function outline() {
  const links = [
    ...$("#document-content").querySelectorAll("h1[id],h2[id],h3[id]"),
  ].map((heading) => {
    const a = document.createElement("a");
    a.href = "#" + heading.id;
    a.textContent = heading.textContent;
    a.style.paddingLeft = heading.tagName === "H3" ? "16px" : "4px";
    a.onclick = (e) => {
      e.preventDefault();
      heading.scrollIntoView({ behavior: "smooth", block: "start" });
    };
    return a;
  });
  $("#outline").replaceChildren(...links);
}
function resolve(href) {
  return api(
    `/api/v1/documents/${current.document_id}/resolve?href=${encodeURIComponent(href)}`,
  );
}
async function markdown(content, element = $("#document-content")) {
  const body = document.createElement("div");
  body.className = "markdown-body";
  body.append(markdownFragment(content));
  element.replaceChildren(body);
  outline();
  await enhanceMarkdown(element, resolve, renderAbort?.signal);
}
function button(label, handler) {
  const node = document.createElement("button");
  node.textContent = label;
  node.onclick = () => Promise.resolve(handler()).catch(showError);
  return node;
}
async function renderPreview(preview, sequence) {
  const content = $("#document-content");
  const toolbar = $("#format-toolbar");
  content.className = "prose";
  if (preview.renderer === "markdown") await markdown(preview.content);
  else if (["text", "code", "structured"].includes(preview.renderer)) {
    let text = preview.content;
    if (preview.path.endsWith(".json"))
      try {
        text = JSON.stringify(JSON.parse(text), null, 2);
      } catch {
        notice("Invalid JSON; the original text is shown.");
      }
    renderCode(content, text, preview.path);
  } else if (preview.renderer === "html") {
    const fragment = sanitize(preview.content);
    const div = document.createElement("div");
    div.append(fragment);
    const iframe = document.createElement("iframe");
    iframe.className = "html-preview";
    iframe.title = preview.title;
    iframe.setAttribute("sandbox", "");
    iframe.srcdoc =
      `<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:"><style>body{font:17px/1.7 system-ui;margin:30px;color:#17212b}table{border-collapse:collapse}td,th{padding:10px;border:1px solid #ddd}pre{white-space:pre-wrap}img{max-width:100%}</style>` +
      div.innerHTML;
    content.replaceChildren(iframe);
    notice("Scripts and network resources are disabled in this HTML preview.");
  } else if (preview.renderer === "notebook") {
    const notebook = JSON.parse(preview.content);
    content.replaceChildren();
    for (const cell of notebook.cells || []) {
      const part = document.createElement("section");
      part.className = "notebook-cell";
      const source = Array.isArray(cell.source)
        ? cell.source.join("")
        : cell.source || "";
      if (cell.cell_type === "markdown") {
        part.replaceChildren(markdownFragment(source));
      } else {
        const label = document.createElement("p");
        label.className = "notebook-label";
        label.textContent = `Code cell · ${cell.execution_count ?? "not executed"}`;
        part.append(label);
        const code = document.createElement("div");
        renderCode(code, source, "cell.py");
        part.append(code);
        for (const output of cell.outputs || []) {
          const text = output.text || output.data?.["text/plain"];
          if (text) {
            const pre = document.createElement("pre");
            pre.textContent = Array.isArray(text) ? text.join("") : text;
            part.append(pre);
          }
          const png = output.data?.["image/png"];
          if (png && png.length < 10000000) {
            const img = document.createElement("img");
            img.alt = "Saved notebook output";
            img.src =
              "data:image/png;base64," +
              (Array.isArray(png) ? png.join("") : png);
            part.append(img);
          }
        }
      }
      content.append(part);
    }
    await enhanceMarkdown(content, resolve, renderAbort.signal);
    notice("Saved notebook content only. Code is never executed.");
  } else if (["table", "spreadsheet"].includes(preview.renderer))
    renderGrid(preview);
  else if (preview.renderer === "image") await renderImage(preview);
  else if (["pdf", "office"].includes(preview.renderer)) {
    toolbar.hidden = false;
    content.textContent =
      preview.renderer === "office"
        ? "Preparing a readable Office preview…"
        : "Loading PDF…";
    const url =
      preview.renderer === "pdf"
        ? `/api/v1/documents/${preview.document_id}/original?revision=${preview.source_revision}`
        : `/api/v1/documents/${preview.document_id}/rendition?revision=${preview.source_revision}`;
    try {
      const response = await fetch(url, { method: "HEAD" });
      if (!response.ok && response.status !== 405) {
        const error = await response.json();
        throw new Error(error.message || "Preview unavailable");
      }
    } catch (error) {
      content.textContent = error.message;
      return;
    }
    if (pdf) await pdf.loadingTask.destroy();
    pdf = await loadPdf(url);
    if (sequence !== loadId) {
      await pdf.loadingTask.destroy();
      pdf = null;
      return;
    }
    let number = 1,
      scale = 1.25;
    const page = document.createElement("input");
    page.type = "number";
    page.min = "1";
    page.max = String(pdf.numPages);
    page.value = "1";
    page.setAttribute("aria-label", "Page number");
    const total = document.createElement("span");
    total.textContent = `of ${pdf.numPages}`;
    let painting = Promise.resolve();
    const paint = () => {
      number = Math.min(pdf.numPages, Math.max(1, number));
      page.value = number;
      painting = painting
        .catch(() => {})
        .then(() => renderPdfPage(pdf, number, scale, content));
      return painting;
    };
    page.onchange = () => {
      number = Number(page.value);
      paint().catch(showError);
    };
    toolbar.replaceChildren(
      button("Previous page", () => {
        number--;
        return paint();
      }),
      page,
      total,
      button("Next page", () => {
        number++;
        return paint();
      }),
      button("Zoom −", () => {
        scale = Math.max(0.4, scale - 0.2);
        return paint();
      }),
      button("Zoom +", () => {
        scale = Math.min(3, scale + 0.2);
        return paint();
      }),
    );
    await paint();
  }
}
function renderGrid(preview) {
  const toolbar = $("#format-toolbar");
  toolbar.hidden = false;
  toolbar.replaceChildren();
  let sheet = preview.sheet || 0;
  const reload = async (offset = 0) => {
    const result = await api(
      `/api/v1/documents/${current.document_id}/preview?revision=${current.source_revision}&sheet=${sheet}&offset=${offset}`,
    );
    renderGrid(result);
  };
  if (preview.sheets) {
    const select = document.createElement("select");
    select.setAttribute("aria-label", "Worksheet");
    preview.sheets.forEach((name, index) => {
      const option = document.createElement("option");
      option.value = index;
      option.textContent = name;
      option.selected = index === sheet;
      select.append(option);
    });
    select.onchange = () => {
      sheet = Number(select.value);
      reload().catch(showError);
    };
    toolbar.append(select);
  }
  const total = preview.total_rows ?? preview.total ?? 0;
  const start = preview.offset || 0;
  const info = document.createElement("span");
  info.textContent = `Rows ${total ? start + 1 : 0}–${Math.min(start + preview.rows.length, total)} of ${total}`;
  const previous = button("Previous rows", () =>
    reload(Math.max(0, start - 200)),
  );
  previous.disabled = start === 0;
  const next = button("Next rows", () => reload(start + 200));
  next.disabled = start + 200 >= total;
  toolbar.append(previous, info, next);
  if (preview.renderer === "spreadsheet")
    toolbar.append(
      button("Page layout & charts", async () =>
        renderPreview({ ...current, renderer: "office" }, loadId),
      ),
    );
  const table = document.createElement("table");
  table.className = "sheet-grid";
  const body = document.createElement("tbody");
  preview.rows.forEach((row, index) => {
    const tr = document.createElement("tr");
    const th = document.createElement("th");
    th.className = "row-number";
    th.textContent = start + index + 1;
    tr.append(th);
    row.forEach((value, column) => {
      const absoluteRow = start + index + 1;
      const merge = preview.merges?.find(
        ([c1, r1, c2, r2]) =>
          column + 1 >= c1 &&
          column + 1 <= c2 &&
          absoluteRow >= r1 &&
          absoluteRow <= r2,
      );
      if (
        merge &&
        (column + 1 !== merge[0] ||
          absoluteRow !== Math.max(start + 1, merge[1]))
      )
        return;
      const td = document.createElement("td");
      if (merge) {
        td.colSpan = merge[2] - merge[0] + 1;
        td.rowSpan =
          Math.min(start + preview.rows.length, merge[3]) -
          Math.max(start + 1, merge[1]) +
          1;
      }
      if (typeof value === "object" && value !== null) {
        td.textContent = value.value ?? "";
        if (value.number_format)
          td.title =
            "Stored value: " +
            (value.stored_value ?? value.value) +
            " · Format: " +
            value.number_format;
        if (value.formula) {
          const formula = document.createElement("span");
          formula.className = "formula";
          formula.textContent =
            value.formula + (value.missing_result ? " · no saved result" : "");
          td.append(formula);
        }
      } else td.textContent = value ?? "";
      tr.append(td);
    });
    body.append(tr);
  });
  table.append(body);
  $("#document-content").replaceChildren(table);
}
async function renderImage(preview) {
  const toolbar = $("#format-toolbar");
  toolbar.hidden = false;
  const stage = document.createElement("div");
  stage.className = "image-stage";
  $("#document-content").replaceChildren(stage);
  let page = 0,
    rotation = 0,
    scale = 1;
  const paint = async () => {
    stage.replaceChildren();
    const img = document.createElement("img");
    img.alt = preview.title;
    img.src = `/api/v1/documents/${preview.document_id}/image?page=${page}&revision=${preview.source_revision}`;
    img.style.transform = `rotate(${rotation}deg) scale(${scale})`;
    img.onerror = () => notice("This image could not be decoded.", true);
    stage.append(img);
  };
  toolbar.replaceChildren(
    button("Fit", () => {
      scale = 1;
      return paint();
    }),
    button("Zoom −", () => {
      scale = Math.max(0.2, scale - 0.25);
      return paint();
    }),
    button("Zoom +", () => {
      scale = Math.min(5, scale + 0.25);
      return paint();
    }),
    button("Rotate view", () => {
      rotation = (rotation + 90) % 360;
      return paint();
    }),
  );
  if ((preview.page_count || 1) > 1 && /\.tiff?$/i.test(preview.path)) {
    const select = document.createElement("select");
    select.setAttribute("aria-label", "Image page");
    for (let i = 0; i < preview.page_count; i++) {
      const option = document.createElement("option");
      option.value = i;
      option.textContent = `Page ${i + 1}`;
      select.append(option);
    }
    select.onchange = () => {
      page = Number(select.value);
      paint().catch(showError);
    };
    toolbar.append(select);
  }
  await paint();
}
async function startEditor(recovered = null) {
  if (editor) return;
  const source = await api(`/api/v1/documents/${current.document_id}/source`);
  editor = source;
  editor.recovered = recovered;
  let draft = recovered;
  if (!draft) {
    try {
      const local = JSON.parse(
        localStorage.getItem(
          `docscope-draft:${current.document_id}:${editorId}`,
        ),
      );
      if (
        local &&
        (await ask(
          "Recover your draft?",
          "An unsaved local draft is available.",
          { ok: "Recover" },
        ))
      )
        draft = local;
    } catch {}
  }
  $("#markdown-editor").value = draft ? draft.content : source.content;
  editor.revision = draft ? draft.base_revision : source.revision;
  dirty = Boolean(draft);
  $("#edit-toolbar").hidden = false;
  $("#editor-pane").hidden = false;
  $("#edit-btn").hidden = true;
  $("#reader-workspace").classList.add("editing");
  $("#save-state").textContent = dirty
    ? "Recovered draft · not saved"
    : "No unsaved changes";
  $("#save-btn").disabled = !source.editable;
  if (draft && draft.base_revision !== source.revision)
    notice(
      "The original changed since this draft was created. Save As preserves both versions; saving the original will require resolving the conflict.",
      true,
    );
  $("#markdown-editor").focus();
  await markdown($("#markdown-editor").value);
}
function closeEditor() {
  clearTimeout(draftTimer);
  clearTimeout(previewTimer);
  editor = null;
  dirty = false;
  $("#editor-pane").hidden = true;
  $("#edit-toolbar").hidden = true;
  $("#reader-workspace").classList.remove("editing");
  $("#edit-btn").hidden = !current?.editable;
}
async function save() {
  if (!editor || saveBusy) return;
  saveBusy = true;
  const content = $("#markdown-editor").value;
  $("#save-btn").disabled = true;
  $("#save-state").textContent = "Saving…";
  try {
    const result = await api(
      `/api/v1/documents/${current.document_id}/source`,
      {
        method: "PUT",
        headers: { "If-Match": `"${editor.revision}"` },
        body: JSON.stringify({ content, editor_id: editorId }),
      },
    );
    editor.revision = result.revision;
    current.source_revision = result.revision;
    dirty = $("#markdown-editor").value !== content;
    if (!dirty)
      localStorage.removeItem(
        `docscope-draft:${current.document_id}:${editorId}`,
      );
    $("#save-state").textContent =
      result.index_state === "ready"
        ? "Saved to original"
        : "Saved to original · search update pending";
    toast("Markdown saved.");
    if (editor.recovered && editor.recovered.editor_id !== editorId) {
      await api(
        `/api/v1/documents/${current.document_id}/drafts/${editor.recovered.editor_id}`,
        {
          method: "DELETE",
          headers: { "X-Draft-Updated": editor.recovered.updated_at },
        },
      ).catch(() => {});
      editor.recovered = null;
    }
    if (dirty) await persistDraft();
  } catch (error) {
    $("#save-state").textContent = "Not saved · draft retained";
    if (error.status === 409) {
      const n = notice(
        "The original changed outside this editor. Your draft has been kept. Save As creates a separate copy, or reload the original before merging your changes.",
        true,
      );
      n.append(
        button("Save As…", saveAs),
        button("View current original", async () => {
          await persistDraft();
          closeEditor();
          await openDocument(current.document_id);
        }),
      );
    } else notice(error.message, true);
  } finally {
    saveBusy = false;
    $("#save-btn").disabled = false;
  }
}
async function saveAs() {
  const sources = (await api("/api/v1/sources")).items;
  if (!sources.length) {
    toast("Add a destination folder in Sources & settings first.");
    return;
  }
  const source =
    sources.find(
      (s) =>
        current.path.startsWith(s.path + "/") ||
        current.path.startsWith(s.path + "\\"),
    ) || sources[0];
  const name = await ask(
    "Save a Markdown copy",
    `The copy will be saved in ${source.path}. Existing files are never overwritten.`,
    {
      input:
        current.path
          .split(/[\\/]/)
          .at(-1)
          .replace(/\.[^.]+$/, "") + "-copy.md",
      label: "Filename",
      ok: "Save copy",
    },
  );
  if (!name) return;
  const result = await post(
    `/api/v1/documents/${current.document_id}/save-as`,
    {
      source_id: source.id,
      name,
      content: $("#markdown-editor").value,
      editor_id: editorId,
    },
  );
  toast(`Saved ${name}`);
  dirty = false;
  closeEditor();
  await navigate(result.document_id);
}
async function loadSources() {
  const sources = (await api("/api/v1/sources")).items;
  syncSourceChoices(sources);
  $("#source-list").replaceChildren(
    ...sources.map((source) => {
      const div = document.createElement("div");
      div.className = "source-item";
      const title = document.createElement("strong");
      title.textContent = source.name;
      const path = document.createElement("p");
      path.textContent = source.path;
      const actions = document.createElement("div");
      actions.className = "actions";
      actions.append(
        button("Browse files", async () => {
          selectedSource = source.id;
          folderPath = "";
          syncSourceChoices(sources);
          $("#settings-dialog").close();
          await navigate(null);
        }),
        button("Scan folder", async () => {
          await post("/api/v1/scans", { source_id: source.id });
          $("#settings-status").textContent =
            "Scan started. Progress is shown in your library.";
          await pollJobs();
        }),
        button(source.watch ? "Stop watching" : "Watch changes", async () => {
          await api(`/api/v1/sources/${source.id}`, {
            method: "PATCH",
            body: JSON.stringify({ watch: !source.watch }),
          });
          await loadSources();
        }),
        button("Remove", async () => {
          if (
            await ask(
              "Remove this source?",
              `Original files in ${source.path} will remain on disk.`,
              { ok: "Remove source" },
            )
          ) {
            await api(`/api/v1/sources/${source.id}`, { method: "DELETE" });
            await loadSources();
          }
        }),
      );
      div.append(title, path, actions);
      return div;
    }),
  );
}
async function pollJobs() {
  try {
    const jobs = (await api("/api/v1/jobs")).items.sort((a, b) =>
      b.created_at.localeCompare(a.created_at),
    );
    const latest = jobs
      .filter((job) => !selectedSource || job.source_id === selectedSource)
      .slice(0, 3);
    $("#stat-scanned").textContent = jobs.reduce(
      (sum, job) => sum + job.processed,
      0,
    );
    $("#jobs").replaceChildren(
      ...latest.map((job) => {
        const div = document.createElement("div");
        div.className = "job";
        const label = document.createElement("div");
        label.className = "job-text";
        label.textContent = `Scan ${job.state.replaceAll("_", " ")} · ${job.indexed} indexed · ${job.failed} failed · ${job.skipped} skipped${job.state === "processing" ? " · " + (job.current_file || "") : ""}`;
        div.append(label);
        if (["queued", "processing"].includes(job.state)) {
          div.append(
            button("Cancel", () => post(`/api/v1/jobs/${job.id}/cancel`)),
          );
        }
        if (job.errors?.length) {
          div.append(
            button("Details", () =>
              ask(
                "Files needing attention",
                job.errors
                  .slice(0, 20)
                  .map((e) => `${e.path}: ${e.message}`)
                  .join("\n"),
                { ok: "Close" },
              ),
            ),
          );
        }
        if (
          [
            "failed",
            "interrupted",
            "cancelled",
            "completed_with_errors",
          ].includes(job.state)
        ) {
          div.append(
            button("Retry", () =>
              post("/api/v1/scans", { source_id: job.source_id }),
            ),
          );
        }
        return div;
      }),
    );
    const active = jobs.some((j) => ["queued", "processing"].includes(j.state));
    if (pollJobs.wasActive && !active) await loadLibrary();
    pollJobs.wasActive = active;
  } catch (error) {
    if (error.status !== 401) showError(error);
  }
}
$("#home").onclick = $("#back-library").onclick = (event) => {
  event.preventDefault();
  navigate(null).catch(showError);
};
$("#search-form").onsubmit = (event) => {
  event.preventDefault();
  libraryQuery = $("#search-input").value.trim();
  libraryPage = 1;
  loadLibrary().catch(showError);
};
$("#filter-format").onchange = $("#filter-sort").onchange = () => {
  libraryPage = 1;
  loadLibrary().catch(showError);
};
$("#settings-btn").onclick = () => {
  loadSources().catch(showError);
  $("#settings-dialog").showModal();
};
$("#add-source").onclick = $("#settings-add-folder").onclick = () => {
  $("#settings-dialog").close();
  $("#folder-status").textContent = "";
  $("#folder-dialog").showModal();
};
$("#source-form").onsubmit = async (event) => {
  event.preventDefault();
  try {
    const selection = await post("/api/v1/source-selections", {
      path: $("#source-path").value,
    });
    const added = await post("/api/v1/sources", {
      selection_id: selection.selection_id,
    });
    selectedSource = added.id;
    folderPath = "";
    libraryQuery = "";
    libraryPage = 1;
    $("#search-input").value = "";
    $("#filter-format").value = "";
    $("#source-path").value = "";
    $("#folder-status").textContent =
      "Folder added. Browse files immediately, or choose Index folder for full content search.";
    await loadSources();
    $("#folder-dialog").close();
    await navigate(null);
  } catch (error) {
    $("#folder-status").textContent = error.message;
  }
};
$("#browse-folder").onclick = async () => {
  try {
    const selection = await post("/api/v1/source-picker");
    if (selection.path) $("#source-path").value = selection.path;
  } catch (error) {
    $("#folder-status").textContent = error.message;
  }
};
$("#import-btn").onclick = () => $("#import-files").click();
$("#import-files").onchange = async () => {
  for (const file of $("#import-files").files) {
    const form = new FormData();
    form.append("file", file);
    try {
      await api("/api/v1/documents/upload", { method: "POST", body: form });
      toast(`Imported ${file.name}`);
    } catch (error) {
      toast(`${file.name}: ${error.message}`);
    }
  }
  $("#import-files").value = "";
  await loadLibrary();
};
$("#edit-btn").onclick = () => startEditor().catch(showError);
$("#save-btn").onclick = () => save().catch(showError);
$("#save-as-btn").onclick = () => saveAs().catch(showError);
$("#cancel-edit").onclick = async () => {
  if (await canLeave()) {
    closeEditor();
    await openDocument(current.document_id);
  }
};
$("#markdown-editor").oninput = () => {
  dirty = true;
  $("#save-state").textContent = "Unsaved changes";
  clearTimeout(draftTimer);
  clearTimeout(previewTimer);
  try {
    localStorage.setItem(
      `docscope-draft:${current.document_id}:${editorId}`,
      JSON.stringify({
        content: $("#markdown-editor").value,
        base_revision: editor.revision,
      }),
    );
  } catch {}
  draftTimer = setTimeout(() => persistDraft().catch(showError), 500);
  previewTimer = setTimeout(
    () => markdown($("#markdown-editor").value).catch(showError),
    300,
  );
};
$("#markdown-editor").onkeydown = (event) => {
  if (event.key === "Tab") {
    event.preventDefault();
    const el = event.target;
    el.setRangeText("    ", el.selectionStart, el.selectionEnd, "end");
    el.dispatchEvent(new Event("input"));
  }
};
$("#refresh-document").onclick = async () => {
  if (await canLeave()) {
    closeEditor();
    await openDocument(current.document_id);
  }
};
$("#download-btn").onclick = () => {
  location.href = `/api/v1/documents/${current.document_id}/original?download=true`;
};
$("#document-content").onclick = async (event) => {
  const link = event.target.closest("a");
  if (!link) return;
  const href = link.getAttribute("href");
  if (!href) return;
  event.preventDefault();
  if (href.startsWith("#")) {
    const target = document.getElementById(decodeURIComponent(href.slice(1)));
    target?.scrollIntoView({ behavior: "smooth" });
    return;
  }
  if (/^https?:/i.test(href)) {
    window.open(href, "_blank", "noopener,noreferrer");
    return;
  }
  if (/^[a-z][a-z\d+.-]*:/i.test(href)) {
    toast("This link type cannot be opened.");
    return;
  }
  try {
    const result = await resolve(href);
    if (result.kind === "document") {
      await navigate(result.document_id);
      if (result.fragment)
        document.getElementById(result.fragment)?.scrollIntoView();
    }
  } catch (error) {
    showError(error);
  }
};
$("#reader-settings").onclick = () => $("#reading-dialog").showModal();
$("#theme-toggle").onclick = () => {
  document.documentElement.classList.toggle("dark");
  localStorage.docscopeTheme = document.documentElement.classList.contains(
    "dark",
  )
    ? "dark"
    : "light";
};
for (const id of ["text-size", "line-width", "wrap-code"])
  $("#" + id).oninput = () => {
    document.documentElement.style.setProperty(
      "--reader-size",
      $("#text-size").value + "px",
    );
    document.documentElement.style.setProperty(
      "--reader-width",
      $("#line-width").value,
    );
    document.body.classList.toggle("wrap-code", $("#wrap-code").checked);
    localStorage.docscopeReading = JSON.stringify({
      size: $("#text-size").value,
      width: $("#line-width").value,
      wrap: $("#wrap-code").checked,
    });
  };
$("#backup-btn").onclick = async () => {
  try {
    const result = await post("/api/v1/backups");
    $("#settings-status").textContent = `Backup created: ${result.path}`;
  } catch (error) {
    $("#settings-status").textContent = error.message;
  }
};
$("#diagnostics-btn").onclick = () => {
  location.href = "/api/v1/diagnostics";
};
$("#quit-btn").onclick = async () => {
  if (
    (await canLeave()) &&
    (await ask(
      "Quit DocScope?",
      "Background scans will stop. Saved files and drafts are retained.",
      { ok: "Quit" },
    ))
  ) {
    await post("/api/v1/quit");
    document.body.textContent = "DocScope has stopped. You can close this tab.";
  }
};
window.addEventListener("beforeunload", (event) => {
  if (dirty) {
    event.preventDefault();
    event.returnValue = "";
  }
});
window.addEventListener("popstate", async () => {
  if (dirty) {
    history.pushState(null, "", `/documents/${current.document_id}`);
    toast("Save or close your Markdown draft before leaving.");
    return;
  }
  const id = location.pathname.match(/^\/documents\/([^/]+)/)?.[1];
  if (id) await openDocument(id);
  else {
    $("#reader").hidden = true;
    $("#library").hidden = false;
    await loadLibrary();
  }
});
document.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key === "s" && editor) {
    event.preventDefault();
    save().catch(showError);
  }
});
(async () => {
  try {
    document.documentElement.classList.toggle(
      "dark",
      localStorage.docscopeTheme === "dark",
    );
    const reading = JSON.parse(localStorage.docscopeReading || "null");
    if (reading) {
      $("#text-size").value = reading.size;
      $("#line-width").value = reading.width;
      $("#wrap-code").checked = reading.wrap;
      $("#text-size").dispatchEvent(new Event("input"));
    }
    await connect();
    const sources = (await api("/api/v1/sources")).items;
    const prefs = await api("/api/v1/preferences/browser").catch((error) => {
      if (error.status === 401) throw error;
      if (error.status === 404) preferencesAvailable = false;
      return null;
    });
    selectedSource =
      prefs &&
      (!prefs.source_id || sources.some((s) => s.id === prefs.source_id))
        ? prefs.source_id
        : sources[0]?.id || "";
    if (prefs && selectedSource === prefs.source_id) {
      folderPath = prefs.path;
      libraryQuery = prefs.query;
      $("#search-input").value = libraryQuery;
      $("#search-mode").value = prefs.search_mode;
      $("#filter-sort").value = prefs.sort_by;
      $("#filter-format").value = prefs.format;
    }
    syncSourceChoices(sources);
    await loadLibrary();
    await pollJobs();
    jobsTimer = setInterval(pollJobs, 2000);
    const id = location.pathname.match(/^\/documents\/([^/]+)/)?.[1];
    if (id) await openDocument(id);
  } catch (error) {
    $("#library-status").textContent =
      error.status === 401
        ? "Launch DocScope on this machine to connect your browser."
        : error.message;
  }
})();

function syncSourceChoices(sources) {
  const select = $("#folder-source");
  select.replaceChildren(new Option("All indexed documents", ""));
  for (const source of sources)
    select.append(new Option(source.name + " — " + source.path, source.id));
  syncFolderSelection();
  $("#index-folder").hidden = !selectedSource;
  $("#search-mode").disabled = !selectedSource;
}
function syncFolderSelection() {
  const select = $("#folder-source");
  select
    .querySelectorAll("option[data-subfolder]")
    .forEach((option) => option.remove());
  if (selectedSource && folderPath) {
    // Give the current subfolder its own value. Selecting its root must be a
    // real selection change in native browser menus, not reselecting one value.
    const root = [...select.options].find(
      (option) => option.value === selectedSource,
    );
    const value = `${selectedSource}?path=${encodeURIComponent(folderPath)}`;
    const currentFolder = new Option(
      `${root?.textContent || "Folder"} / ${folderPath}`,
      value,
    );
    currentFolder.dataset.subfolder = "true";
    select.append(currentFolder);
    select.value = value;
  } else select.value = selectedSource;
}
async function loadFolder(sequence) {
  $("#library-status").textContent = "Reading folder…";
  const q = $("#search-mode").value === "filename" ? libraryQuery : "";
  const params = new URLSearchParams({
    path: folderPath,
    q,
    sort_by: $("#filter-sort").value,
    format: $("#filter-format").value,
    offset: String((libraryPage - 1) * 200),
  });
  const result = await api(
    `/api/v1/sources/${selectedSource}/entries?${params}`,
  );
  if (sequence !== loadLibrary.sequence) return;
  const breadcrumbs = $("#folder-breadcrumbs");
  breadcrumbs.replaceChildren();
  breadcrumbs.append(
    button("Folder root", () => {
      folderPath = "";
      libraryPage = 1;
      return loadLibrary();
    }),
  );
  const parts = folderPath.split("/").filter(Boolean);
  parts.forEach((name, index) =>
    breadcrumbs.append(
      button(name, () => {
        folderPath = parts.slice(0, index + 1).join("/");
        libraryPage = 1;
        return loadLibrary();
      }),
    ),
  );
  const rows = result.items.map((item) => {
    const row = document.createElement("tr");
    const title = document.createElement("td");
    const open = document.createElement("button");
    open.className = "entry-link";
    open.textContent = (item.directory ? "▸ " : "") + item.name;
    open.onclick = async () => {
      try {
        if (item.directory) {
          folderPath = item.path;
          libraryPage = 1;
          libraryQuery = "";
          $("#search-input").value = "";
          await loadLibrary();
        } else {
          const result = await post(`/api/v1/sources/${selectedSource}/open`, {
            path: item.path,
          });
          await navigate(result.document_id);
        }
      } catch (error) {
        const proceed = await ask(
          "Preview unavailable",
          error.message + " You can download the unchanged original.",
          { ok: "Download original" },
        );
        if (proceed)
          location.href = `/api/v1/sources/${selectedSource}/download?path=${encodeURIComponent(item.path)}`;
      }
    };
    title.append(open);
    row.append(title);
    for (const text of [
      item.directory ? "Folder" : item.format,
      item.path,
      new Date(item.modified_at * 1000).toLocaleDateString(),
    ]) {
      const td = document.createElement("td");
      td.textContent = text;
      row.append(td);
    }
    return row;
  });
  $("#document-list").replaceChildren(...rows);
  $("#empty-state").hidden = result.total > 0;
  $("#library-status").textContent =
    `${result.total} item${result.total === 1 ? "" : "s"} in ${q ? "filename search (including subfolders)" : "this folder"} · Folders first`;
  $("#empty-state h2").textContent = q
    ? "No matching filenames"
    : "No matching files in this folder";
  $("#empty-state p").textContent =
    "Try a different search or format filter, or open another folder.";
  const nav = $("#pagination");
  nav.replaceChildren();
  if (result.total > 200) {
    for (const [label, delta, disabled] of [
      ["Previous", -1, libraryPage === 1],
      ["Next", 1, libraryPage * 200 >= result.total],
    ]) {
      const b = button(label, () => {
        libraryPage += delta;
        return loadLibrary();
      });
      b.disabled = disabled;
      nav.append(b);
    }
  }
}
$("#folder-source").onchange = () => {
  const [source, path = ""] = $("#folder-source").value.split("?path=");
  selectedSource = source;
  folderPath = decodeURIComponent(path);
  libraryQuery = "";
  $("#search-input").value = "";
  libraryPage = 1;
  $("#index-folder").hidden = !selectedSource;
  $("#search-mode").disabled = !selectedSource;
  $("#folder-breadcrumbs").replaceChildren();
  loadLibrary().catch(showError);
};
$("#refresh-folder").onclick = () => loadLibrary().catch(showError);
$("#index-folder").onclick = () =>
  post("/api/v1/scans", { source_id: selectedSource })
    .then(() => {
      toast("Indexing folder contents for search…");
      return pollJobs();
    })
    .catch(showError);
$("#search-mode").onchange = () => {
  libraryPage = 1;
  loadLibrary().catch(showError);
};

$("#discard-edit").onclick = async () => {
  if (!editor || saveBusy) return;
  if (
    !(await ask(
      "Discard this draft?",
      "The original file will stay unchanged. This discards the unsaved draft in this editor.",
      { ok: "Discard draft" },
    ))
  )
    return;
  await api(`/api/v1/documents/${current.document_id}/drafts/${editorId}`, {
    method: "DELETE",
  });
  if (editor.recovered?.editor_id && editor.recovered.editor_id !== editorId)
    await api(
      `/api/v1/documents/${current.document_id}/drafts/${editor.recovered.editor_id}`,
      {
        method: "DELETE",
        headers: { "X-Draft-Updated": editor.recovered.updated_at },
      },
    ).catch(() => {});
  localStorage.removeItem(`docscope-draft:${current.document_id}:${editorId}`);
  dirty = false;
  closeEditor();
  await openDocument(current.document_id);
};
