import { expect, test, type Page } from "@playwright/test";

async function fitsViewport(page: Page) {
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth),
    )
    .toBeLessThanOrEqual(1);
}

test("dashboard, driver directory and browser back", async ({ page }) => {
  await page.goto("/#/overview");
  const calendar = page.getByRole("heading", { name: "Race calendar" });
  await expect(calendar).toBeVisible();
  const nav = page.getByRole("navigation", { name: "Main" });
  await nav.getByRole("link", { name: "Drivers", exact: true }).click();
  await expect(page.locator("main h1")).toHaveText("Drivers");
  await page.goBack();
  await expect(page).toHaveURL(/#\/overview$/);
  await expect(calendar).toBeVisible();
  await nav.getByRole("button", { name: "More" }).click();
  await nav.getByRole("button", { name: "Replay intro" }).click();
  await page.getByRole("button", { name: "Skip intro" }).click();
  await expect(calendar).toBeVisible();
});

test("comparison changes the left driver and keeps the selected season", async ({ page }) => {
  await page.goto("/#/comparison/norris/piastri/2025/all");
  await page.getByRole("button", { name: /Change left driver, Lando Norris/ }).click();
  const picker = page.getByRole("dialog", { name: "Choose driver" });
  await picker.getByRole("searchbox").fill("Hamilton");
  await picker.getByRole("button", { name: /Lewis Hamilton/ }).click();
  await expect(page).toHaveURL(/#\/comparison\/hamilton\/piastri\/2025/);
  await expect(page.getByRole("button", { name: /Change left driver, Lewis Hamilton/ })).toBeVisible();
});

test("results filter updates the classification, URL and history", async ({ page }) => {
  await page.goto("/#/results/2024/1");
  await page.getByLabel("Result season").selectOption("2023");
  await expect(page.getByLabel("Result season")).toHaveValue("2023");
  await page.getByLabel("Choose race result").selectOption("2");
  await expect(page).toHaveURL(/#\/results\/2023\/2$/);
  await expect(page.getByRole("table", { name: /Saudi Arabian Grand Prix classification/ })).toBeVisible();
  await page.goBack();
  await expect(page.getByLabel("Choose race result")).toHaveValue("1");
  await expect(page.locator("main h1")).toHaveText(/Bahrain/);
});

test("analytics switches between drivers and constructors", async ({ page }) => {
  await page.goto("/#/analytics");
  const season = page.getByRole("combobox", { name: "Season", exact: true });
  await season.selectOption("2025");
  await expect(season).toHaveValue("2025");
  const group = page.getByRole("group", { name: "Analytics view" });
  const teams = group.getByRole("button", { name: "Constructors" });
  await teams.click();
  await expect(teams).toHaveAttribute("aria-pressed", "true");
  const table = page.getByRole("region", { name: "Field performance table" });
  await expect(table).toContainText("McLaren");
  await group.getByRole("button", { name: "Drivers" }).click();
  await expect(table).toContainText("Norris");
});

test("unknown routes offer a working way home", async ({ page }) => {
  await page.goto("/#/unknown/%E0%A4%A");
  await expect(page.locator("main h1")).toHaveText("Page not found");
  await page.getByRole("link", { name: "Return home" }).click();
  await expect(page.getByRole("heading", { name: "Race calendar" })).toBeVisible();
});

test("what-if controls stay an explicitly labelled preview", async ({ page }) => {
  await page.goto("/#/what-if");
  await expect(page.locator("main")).toContainText("No prediction is calculated");
  const wet = page.getByRole("button", { name: "Wet" });
  await wet.click();
  await expect(wet).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("main")).toContainText("Forecasts unavailable");
});

test.describe("mobile", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  test("drawer navigation and page widths", async ({ page }) => {
    await page.goto("/#/overview");
    await expect(page.getByRole("heading", { name: "Race calendar" })).toBeVisible();
    await fitsViewport(page);
    for (const [link, heading] of [
      ["Driver comparison", "Head to head"],
      ["Analytics", "Analytics"],
      ["Results", "Grand Prix"],
    ]) {
      await page.getByRole("button", { name: "Menu", exact: true }).click();
      const drawer = page.getByRole("dialog", { name: "Site navigation" });
      await drawer.getByRole("link", { name: link, exact: true }).click();
      await expect(drawer).not.toBeVisible();
      await expect(page.locator("main h1")).toContainText(heading);
      await fitsViewport(page);
    }
  });
});
