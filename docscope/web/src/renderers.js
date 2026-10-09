import MarkdownIt from "markdown-it";
import anchor from "markdown-it-anchor";
import footnote from "markdown-it-footnote";
import taskLists from "markdown-it-task-lists";
import DOMPurify from "dompurify";
import hljs from "highlight.js";
import katex from "katex";
import mermaid from "mermaid";
import * as pdfjs from "pdfjs-dist";
import "katex/dist/katex.min.css";
import "pdfjs-dist/web/pdf_viewer.css";
import "highlight.js/styles/github.css";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-500.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/jetbrains-mono/latin-400.css";

pdfjs.GlobalWorkerOptions.workerSrc = "/static/vendor/pdf.worker.min.mjs";
mermaid.initialize({
  startOnLoad: false,
  securityLevel: "strict",
  theme: "default",
  maxTextSize: 100000,
  htmlLabels: false,
  suppressErrorRendering: true,
  flowchart: { htmlLabels: false },
});
export const escape = (text) =>
  String(text ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
export function sanitize(html) {
  const fragment = DOMPurify.sanitize(html, {
    RETURN_DOM_FRAGMENT: true,
    ADD_ATTR: ["data-resource", "data-math", "data-display"],
    FORBID_TAGS: ["style", "iframe", "object", "embed", "form", "button"],
    FORBID_ATTR: ["style", "srcset"],
  });
  for (const image of fragment.querySelectorAll("img")) {
    const src = image.getAttribute("src") || "";
    image.removeAttribute("src");
    image.dataset.resource = src;
    image.loading = "lazy";
  }
  for (const input of fragment.querySelectorAll("input")) {
    if (input.type === "checkbox") input.disabled = true;
    else input.remove();
  }
  for (const a of fragment.querySelectorAll("a")) {
    a.rel = "noopener noreferrer";
    a.removeAttribute("target");
  }
  return fragment;
}
const md = new MarkdownIt({
  html: true,
  linkify: true,
  typographer: false,
  highlight: (code, lang) =>
    lang && hljs.getLanguage(lang)
      ? hljs.highlight(code, { language: lang, ignoreIllegals: true }).value
      : escape(code),
})
  .use(anchor, { permalink: false })
  .use(footnote)
  .use(taskLists, { enabled: false, label: false });
// Math expressions remain inert: KaTeX cannot fetch resources or create trusted HTML.
md.inline.ruler.before("escape", "math_inline", (state, silent) => {
  const start = state.pos;
  if (state.src[start] !== "$" || state.src[start + 1] === "$") return false;
  const end = state.src.indexOf("$", start + 1);
  if (end < 0 || state.src.slice(start + 1, end).includes("\n")) return false;
  if (!silent) {
    const token = state.push("math_inline", "math", 0);
    token.content = state.src.slice(start + 1, end);
  }
  state.pos = end + 1;
  return true;
});
md.renderer.rules.math_inline = (tokens, index) =>
  `<span data-math="${escape(tokens[index].content)}"></span>`;
const fence = md.renderer.rules.fence;
md.renderer.rules.fence = (tokens, index, options, env, self) => {
  const token = tokens[index];
  if (token.info.trim() === "mermaid")
    return `<pre class="diagram-source" data-diagram="true">${escape(token.content)}</pre>`;
  if (["math", "katex"].includes(token.info.trim()))
    return `<span data-math="${escape(token.content)}" data-display="true"></span>`;
  return fence(tokens, index, options, env, self);
};
export function markdownFragment(text) {
  let front = "";
  const match = text.match(/^---\r?\n([\s\S]*?)\r?\n(?:---|\.\.\.)\r?\n/);
  if (match) {
    front = `<details class="frontmatter"><summary>Document metadata</summary><pre>${escape(match[1])}</pre></details>`;
    text = text.slice(match[0].length);
  }
  // Display math on its own lines uses the same bounded KaTeX path as fenced math.
  text = text.replace(
    /^\$\$\s*\n([\s\S]*?)\n\$\$\s*$/gm,
    (_, math) => "```math\n" + math + "\n```",
  );
  const fragment = sanitize(front + md.render(text));
  for (const item of fragment.querySelectorAll("[data-math]")) {
    katex.render(item.dataset.math, item, {
      displayMode: item.dataset.display === "true",
      trust: false,
      throwOnError: false,
      maxExpand: 1000,
      maxSize: 20,
    });
  }
  return fragment;
}
export async function enhanceMarkdown(element, resolve, signal) {
  for (const image of element.querySelectorAll("img[data-resource]")) {
    const href = image.dataset.resource;
    if (/^(?:[a-z][a-z\d+.-]*:|\/\/)/i.test(href)) {
      image.alt = `${image.alt || "Image"} (external image blocked)`;
      continue;
    }
    try {
      const item = await resolve(href);
      if (signal?.aborted) return;
      if (item.kind === "image") image.src = item.url;
    } catch {
      image.alt = `${image.alt || href} (image unavailable)`;
    }
  }
  for (const pre of element.querySelectorAll("[data-diagram]")) {
    if (signal?.aborted) return;
    try {
      const { svg } = await mermaid.render(
        `diagram${crypto.randomUUID().replaceAll("-", "")}`,
        pre.textContent,
      );
      if (signal?.aborted) return;
      const container = document.createElement("div");
      container.className = "diagram";
      container.innerHTML = DOMPurify.sanitize(svg, {
        USE_PROFILES: { svg: true, svgFilters: true },
      });
      pre.replaceWith(container);
    } catch {
      pre.insertAdjacentText(
        "beforebegin",
        "Diagram could not be rendered. Source is shown below.",
      );
    }
  }
}
export function renderCode(element, content, name = "") {
  const extension = name.split(".").at(-1);
  const language =
    {
      mdx: "markdown",
      py: "python",
      yml: "yaml",
      js: "javascript",
      ts: "typescript",
      sh: "bash",
    }[extension] || extension;
  const pre = document.createElement("pre");
  const code = document.createElement("code");
  if (hljs.getLanguage(language))
    code.innerHTML = hljs.highlight(content, {
      language,
      ignoreIllegals: true,
    }).value;
  else code.textContent = content;
  pre.append(code);
  element.replaceChildren(pre);
}
export function safeSvg(text) {
  const wrapper = document.createElement("div");
  wrapper.innerHTML = DOMPurify.sanitize(text, {
    USE_PROFILES: { svg: true, svgFilters: true },
    FORBID_TAGS: ["style", "foreignObject", "image", "use", "a"],
    FORBID_ATTR: ["style", "href", "xlink:href"],
  });
  for (const item of wrapper.querySelectorAll("*"))
    for (const attr of [...item.attributes])
      if (/url\s*\(/i.test(attr.value) && !/^url\(#[\w-]+\)$/.test(attr.value))
        item.removeAttribute(attr.name);
  return wrapper;
}
export async function loadPdf(url) {
  return pdfjs.getDocument({
    url,
    cMapUrl: "/static/vendor/cmaps/",
    cMapPacked: true,
    standardFontDataUrl: "/static/vendor/standard_fonts/",
    wasmUrl: "/static/vendor/wasm/",
    isEvalSupported: false,
    enableXfa: false,
    disableAutoFetch: true,
  }).promise;
}
export async function renderPdfPage(pdf, number, scale, element) {
  const page = await pdf.getPage(number);
  const viewport = page.getViewport({ scale });
  const wrapper = document.createElement("div");
  wrapper.className = "pdf-page";
  wrapper.style.width = `${viewport.width}px`;
  wrapper.style.height = `${viewport.height}px`;
  wrapper.style.setProperty("--scale-factor", scale);
  wrapper.style.setProperty("--total-scale-factor", scale);
  const canvas = document.createElement("canvas");
  const ratio = Math.min(devicePixelRatio || 1, 2);
  canvas.width = Math.floor(viewport.width * ratio);
  canvas.height = Math.floor(viewport.height * ratio);
  canvas.style.width = `${viewport.width}px`;
  canvas.style.height = `${viewport.height}px`;
  wrapper.append(canvas);
  element.replaceChildren(wrapper);
  await page.render({
    canvasContext: canvas.getContext("2d"),
    viewport,
    transform: ratio === 1 ? null : [ratio, 0, 0, ratio, 0, 0],
  }).promise;
  const layer = document.createElement("div");
  layer.className = "textLayer";
  wrapper.append(layer);
  await new pdfjs.TextLayer({
    textContentSource: await page.getTextContent(),
    container: layer,
    viewport,
  }).render();
  return page;
}
