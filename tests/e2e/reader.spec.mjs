import { test, expect } from "@playwright/test";
import { readFile, writeFile } from "node:fs/promises";
const manifest = async () =>
  JSON.parse(await readFile(".build/e2e/session.json", "utf8"));
test.beforeEach(async ({ page, request }) => {
  const m = await manifest();
  const res = await request.post("/api/local-launch", {
    headers: { Authorization: "Bearer " + m.token, "X-DocScope-CSRF": m.csrf },
  });
  const token = (await res.json()).bootstrap;
  await request.put("/api/v1/preferences/browser", {
    headers: { Authorization: "Bearer " + m.token, "X-DocScope-CSRF": m.csrf },
    data: {
      source_id: m.source.id,
      path: "",
      query: "",
      search_mode: "content",
      sort_by: "-modified_at",
      format: "",
    },
  });
  await page.goto("/#connect=" + token);
  await expect(page.locator("#library-status")).not.toHaveText(
    "Loading documents…",
  );
});
async function selectFolder(page) {
  const m = await manifest();
  await page.locator("#folder-source").selectOption(m.source.id);
  await expect(
    page.getByRole("button", { name: "Guide.md", exact: true }),
  ).toBeVisible();
}
async function open(page, name) {
  await selectFolder(page);
  await page.getByRole("button", { name, exact: true }).click();
  await expect(page.locator("#reader")).toBeVisible();
}
test("browse without scanning, follow subfolders, and search names", async ({
  page,
}) => {
  await selectFolder(page);
  await page.getByRole("button", { name: "▸ Nested", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Next.md", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Next.md", exact: true }).click();
  await expect(page.locator("#document-content h1")).toHaveText("Next chapter");
  await page.getByRole("button", { name: "← Library" }).click();
  await page.getByRole("button", { name: "Folder root" }).click();
  await page.locator("#search-mode").selectOption("filename");
  await page.locator("#search-input").fill("Next");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Next.md", exact: true }),
  ).toBeVisible();
});
test("Markdown layout, tables, diagrams, math, and local images render offline", async ({
  page,
}) => {
  const external = [];
  page.on("request", (r) => {
    if (
      /^https?:/.test(r.url()) &&
      !r.url().startsWith("http://127.0.0.1:8776")
    )
      external.push(r.url());
  });
  await open(page, "Guide.md");
  await expect(page.locator(".diagram svg")).toBeVisible();
  await expect(page.locator(".diagram")).toContainText("Folder");
  await expect(page.locator(".katex")).toBeVisible();
  await expect(
    page.locator("input.task-list-item-checkbox").first(),
  ).toBeChecked();
  await expect(page.locator("#document-content table tbody tr")).toHaveCount(3);
  await expect(page.locator('img[alt="Local example"]')).toBeVisible();
  expect(
    await page
      .locator('img[alt="Local example"]')
      .evaluate((i) => i.complete && i.naturalWidth > 0),
  ).toBe(true);
  expect(external).toEqual([]);
  await page.screenshot({
    path: ".build/e2e/markdown-reader.png",
    fullPage: true,
  });
  await page.getByRole("link", { name: "next chapter", exact: true }).click();
  await expect(page.locator("#document-content h1")).toHaveText("Next chapter");
});
test("Markdown edit saves real bytes and detects an external conflict", async ({
  page,
}) => {
  const m = await manifest();
  await open(page, "Guide.md");
  await page
    .getByRole("button", { name: "Edit Markdown", exact: true })
    .click();
  const editor = page.getByRole("textbox", {
    name: "Markdown source",
    exact: true,
  });
  const original = await editor.inputValue();
  await editor.fill(original + "\nBrowser round trip token.\n");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.locator("#save-state")).toHaveText("Saved to original");
  expect(await readFile(m.folder + "/Guide.md", "utf8")).toContain(
    "Browser round trip token.",
  );
  await editor.fill("# My unsaved draft");
  await writeFile(m.folder + "/Guide.md", original + "\nExternal revision.\n");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.locator("#save-state")).toHaveText(
    "Not saved · draft retained",
  );
  expect(await readFile(m.folder + "/Guide.md", "utf8")).toContain(
    "External revision.",
  );
  await expect(editor).toHaveValue("# My unsaved draft");
  await page.screenshot({
    path: ".build/e2e/markdown-conflict.png",
    fullPage: true,
  });
});
test("untrusted Markdown cannot execute or request an external image", async ({
  page,
}) => {
  const external = [];
  page.on("request", (r) => {
    if (r.url().includes("evil.invalid")) external.push(r.url());
  });
  await open(page, "Unsafe.md");
  await expect(page.locator("#document-content h1")).toHaveText("Untrusted");
  expect(await page.evaluate(() => window.pwned || false)).toBe(false);
  expect(external).toEqual([]);
  expect(await page.locator("#document-content [onerror]").count()).toBe(0);
});
test("folder content search includes nested documents", async ({ page }) => {
  await selectFolder(page);
  await page.getByRole("button", { name: "Index folder for search" }).click();
  await expect(page.locator("#jobs")).toContainText("Scan completed", {
    timeout: 60000,
  });
  await page.locator("#search-input").fill("orbitals");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(
    page.getByRole("link", { name: "Next chapter", exact: true }),
  ).toBeVisible();
});
test("images, CSV, code, notebooks, and spreadsheets are readable", async ({
  page,
}) => {
  for (const [name, selector, text] of [
    ["Code.py", "pre", "readable code"],
    ["Data.json", "pre", "Readable data"],
    ["Table.csv", "table", "A comma, here"],
    ["Notebook.ipynb", "h1", "Notebook title"],
    ["Workbook.xlsx", "table", "$1,234.50"],
  ]) {
    await open(page, name);
    await expect(
      page.locator("#document-content " + selector).first(),
    ).toContainText(text);
    await page.getByRole("button", { name: "← Library" }).click();
  }
  await open(page, "Pages.tiff");
  await expect(
    page.getByRole("combobox", { name: "Image page" }),
  ).toBeVisible();
  await page.getByRole("combobox", { name: "Image page" }).selectOption("1");
  await expect(page.locator(".image-stage img")).toBeVisible();
});
test("PDF pages render in the local reader", async ({ page }) => {
  await open(page, "Blank.pdf");
  await expect(page.locator(".pdf-page canvas")).toBeVisible();
  await page.screenshot({ path: ".build/e2e/pdf-reader.png" });
});
test("narrow layout and dark theme remain usable", async ({ page }) => {
  await page.setViewportSize({ width: 600, height: 900 });
  await open(page, "Guide.md");
  await page.getByRole("button", { name: "Theme", exact: true }).click();
  await expect(page.locator("html")).toHaveClass("dark");
  await expect(page.locator(".diagram svg")).toBeVisible();
  const contrast = await page.locator(".hljs-subst").evaluate((token) => {
    const luminance = (rgb) => {
      const values = rgb
        .match(/[\d.]+/g)
        .slice(0, 3)
        .map(Number)
        .map((v) => {
          v /= 255;
          return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
        });
      return 0.2126 * values[0] + 0.7152 * values[1] + 0.0722 * values[2];
    };
    const foreground = luminance(getComputedStyle(token).color);
    const background = luminance(
      getComputedStyle(token.closest("pre")).backgroundColor,
    );
    return (
      (Math.max(foreground, background) + 0.05) /
      (Math.min(foreground, background) + 0.05)
    );
  });
  expect(contrast).toBeGreaterThanOrEqual(4.5);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: ".build/e2e/markdown-narrow-dark.png",
    fullPage: true,
  });
});
test("Office documents, slides, and spreadsheet page layouts use local PDF renditions", async ({
  page,
}) => {
  for (const name of ["Document.docx", "Slides.pptx", "Workbook.xlsx"]) {
    await open(page, name);
    if (name.endsWith(".xlsx"))
      await page.getByRole("button", { name: "Page layout & charts" }).click();
    await expect(page.locator(".pdf-page canvas")).toBeVisible({
      timeout: 60000,
    });
    await expect(page.locator(".textLayer")).toContainText(
      name === "Document.docx"
        ? "Office document"
        : name === "Slides.pptx"
          ? "Readable slides"
          : "Item",
    );
    await page.screenshot({
      path: ".build/e2e/office-" + name + ".png",
      fullPage: true,
    });
    await page.getByRole("button", { name: "← Library" }).click();
  }
});

test("sort development docs, filter Markdown, and resume the same folder", async ({
  page,
}) => {
  await selectFolder(page);
  await page.locator("#filter-format").selectOption("markdown");
  await page.locator("#filter-sort").selectOption("-filename");
  await expect(page.locator("#document-list .entry-link")).toHaveText([
    "▸ Nested",
    "Unsafe.md",
    "Guide.md",
  ]);
  await page.getByRole("button", { name: "▸ Nested", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Next.md", exact: true }),
  ).toBeVisible();
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Next.md", exact: true }),
  ).toBeVisible();
  await expect(page.locator("#filter-format")).toHaveValue("markdown");
  await expect(page.locator("#filter-sort")).toHaveValue("-filename");
  await page.getByRole("button", { name: "Next.md", exact: true }).click();
  await expect(page.locator("#document-content h1")).toHaveText("Next chapter");
  await page.getByRole("button", { name: "← Library" }).click();
  await expect(
    page.getByRole("button", { name: "Next.md", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Folder root", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Guide.md", exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: ".build/e2e/development-docs-folder.png",
    fullPage: true,
  });
});

test("Folder menu returns from a subfolder to its root before indexing", async ({
  page,
}) => {
  await selectFolder(page);
  const m = await manifest();
  await page.getByRole("button", { name: "▸ Nested", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Next.md", exact: true }),
  ).toBeVisible();
  // Native selects do not fire change when the selected value stays the same.
  await expect(page.locator("#folder-source")).toHaveValue(
    m.source.id + "?path=Nested",
  );
  await page.locator("#folder-source").selectOption(m.source.id);
  await expect(
    page.getByRole("button", { name: "Guide.md", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "▸ Nested", exact: true }),
  ).toBeVisible();
  await expect(page.locator("#folder-breadcrumbs")).not.toContainText("Nested");
});

test("missing preference API cannot hide the folder list during an update", async ({
  page,
}) => {
  await page.route("**/api/v1/preferences/browser", (route) =>
    route.fulfill({
      status: 404,
      contentType: "application/json",
      body: '{"error":"Not Found"}',
    }),
  );
  await page.reload();
  await selectFolder(page);
  const m = await manifest();
  await page.getByRole("button", { name: "▸ Nested", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Next.md", exact: true }),
  ).toBeVisible();
  await page.locator("#folder-source").selectOption(m.source.id);
  await expect(
    page.getByRole("button", { name: "Guide.md", exact: true }),
  ).toBeVisible();
});

for (const missingPreferences of [false, true]) {
  test(`adding a folder immediately lists it without scanning (legacy preferences: ${missingPreferences})`, async ({
    page,
    request,
  }) => {
    const m = await manifest();
    if (missingPreferences)
      await page.route("**/api/v1/preferences/browser", (route) =>
        route.fulfill({
          status: 404,
          contentType: "application/json",
          body: '{"error":"Not Found"}',
        }),
      );
    await page.locator("#filter-format").selectOption("image");
    await page.locator("#add-source").click();
    await page.locator("#source-path").fill(m.incoming);
    await page.getByRole("button", { name: "Add folder", exact: true }).click();
    await expect(page.locator("#folder-dialog")).not.toBeVisible();
    await expect(
      page.getByRole("button", { name: "Implementation plan.md", exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "▸ Designs", exact: true }),
    ).toBeVisible();
    await expect(page.locator("#filter-format")).toHaveValue("");
    const id = await page.locator("#folder-source").inputValue();
    const response = await request.get("/api/v1/jobs", {
      headers: { Authorization: "Bearer " + m.token },
    });
    expect(
      (await response.json()).items.filter((job) => job.source_id === id),
    ).toEqual([]);
  });
}
