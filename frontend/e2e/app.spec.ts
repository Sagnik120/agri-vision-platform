import { expect, type Page, test } from "@playwright/test";
import path from "node:path";

const LEAF = path.join(__dirname, "fixtures", "tomato_leaf.jpg");

/** No element may push the page sideways (the old login bug). */
async function expectNoHorizontalOverflow(page: Page) {
  const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(over).toBeLessThanOrEqual(1);
}

async function demoFarmer(page: Page, name = "Ramesh Kumar") {
  await page.goto("/login");
  await page.getByRole("button", { name: new RegExp(name) }).click();
  await page.waitForURL("**/dashboard");
}

/** Headless Chrome has no speech: stub recognition with a script of phrases, and make TTS fail fast. */
async function fakeSpeech(page: Page, phrases: string[]) {
  await page.addInitScript((said: string[]) => {
    const queue = [...said];
    class FakeRec {
      lang = "en-IN"; interimResults = true; maxAlternatives = 1; continuous = false;
      onresult: ((e: unknown) => void) | null = null; onerror: ((e: unknown) => void) | null = null; onend: (() => void) | null = null;
      start() {
        const text = queue.shift();
        (window as unknown as { __heard: string[] }).__heard.push(text || "<silence>");
        setTimeout(() => {
          if (text) this.onresult?.({ results: [Object.assign([{ transcript: text }], { isFinal: true })] });
          else this.onerror?.({ error: "no-speech" });
          this.onend?.();
        }, 150);
      }
      abort() { this.onend?.(); }
    }
    (window as unknown as { __heard: string[] }).__heard = [];
    const w = window as unknown as { webkitSpeechRecognition: unknown; SpeechRecognition: unknown };
    w.webkitSpeechRecognition = FakeRec;
    w.SpeechRecognition = FakeRec;
  }, phrases);
  await page.route("**/voice/tts**", (r) => r.fulfill({ status: 503, body: "off" }));
}

test.describe("public site", () => {
  test("landing page is structured and interactive", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("farm advisor");
    for (const id of ["features", "saathi", "evidence", "how"]) await expect(page.locator(`#${id}`)).toBeVisible();
    // Season tour: picking a stage swaps the preview.
    await page.getByRole("tab", { name: /Sell/ }).click();
    await expect(page.getByText(/in hand/).first()).toBeVisible();
    await page.getByRole("tab", { name: /Schemes/ }).click();
    await expect(page.getByText("PM-KISAN").first()).toBeVisible();
    await expect(page.locator("footer")).toContainText("©");
    await expectNoHorizontalOverflow(page);
  });

  test("legal pages render", async ({ page }) => {
    for (const p of ["/about", "/privacy", "/terms"]) {
      await page.goto(p);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    }
  });

  test("login: normal form first, the right demo account per tab, nothing overflows", async ({ page }) => {
    await page.goto("/login");
    const phone = page.getByPlaceholder(/98765/);
    const demo = page.getByRole("region", { name: "Demo accounts" });
    await expect(phone).toBeVisible();
    await expect(demo).toContainText("Ramesh Kumar");
    await expect(demo).not.toContainText("Admin portal");
    // The form comes before the demo box.
    const formY = (await phone.boundingBox())!.y;
    const demoY = (await demo.boundingBox())!.y;
    expect(demoY).toBeGreaterThan(formY);
    // Demo box fits inside the form column.
    const box = (await demo.boundingBox())!;
    const col = (await phone.boundingBox())!;
    expect(box.x + box.width).toBeLessThanOrEqual(col.x + col.width + 40);
    await expectNoHorizontalOverflow(page);

    await page.getByRole("radio", { name: /Admin/ }).click();
    const adminDemo = page.getByRole("region", { name: "Demo accounts" });
    await expect(adminDemo).toContainText("Admin portal");
    await expect(adminDemo).not.toContainText("Ramesh");
  });
});

test.describe("farmer app", () => {
  test("dashboard suggests things before the farmer asks", async ({ page }) => {
    await demoFarmer(page);
    await expect(page.getByText("Ask anything about your farm")).toBeVisible();
    await expect(page.getByText("This week in your fields")).toBeVisible();
    await expect(page.getByText("Prices for your crops")).toBeVisible();
    await expect(page.getByText("Schemes for you")).toBeVisible();
    // Navigation is grouped and clear.
    const nav = page.locator("aside nav");
    for (const label of ["Dashboard", "Kisan Saathi", "Check a crop", "Check an animal", "Plan a crop", "Govt schemes", "My crops", "Sell at mandi", "My animals"]) {
      await expect(nav.getByRole("link", { name: label })).toBeVisible();
    }
    // No technical status pill for farmers; Ask Saathi is one tap away.
    await expect(page.getByText(/Cloud assist/)).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Ask Kisan Saathi" })).toBeVisible();
  });

  test("settings has a farm profile and no AI/system internals", async ({ page }) => {
    await demoFarmer(page);
    await page.goto("/settings");
    await expect(page.getByRole("heading", { name: "My farm" })).toBeVisible();
    await expect(page.getByText(/Advisory|Vision mode|expert/i)).toHaveCount(0);
    await page.getByLabel(/District/).fill("Agra city");
    await page.getByRole("button", { name: /Save farm profile/ }).click();
    await expect(page.getByText("Farm profile saved")).toBeVisible();
  });

  test("plan, schemes and sell are prefilled from the profile and show results without a form submit", async ({ page }) => {
    await demoFarmer(page);
    await page.goto("/plan");
    await expect(page.getByText("Best match for you")).toBeVisible({ timeout: 20_000 });
    await page.goto("/plan?tab=schemes");
    await page.waitForURL("**/schemes");
    await expect(page.getByRole("heading", { name: /You can get|eligible/i }).first()).toBeVisible({ timeout: 20_000 });
    // Age can be typed digit by digit (it used to jump to 10 on the first key).
    const age = page.getByLabel(/Your age/);
    await age.pressSequentially("45");
    await expect(age).toHaveValue("45");
    await age.fill("");
    await age.pressSequentially("5");
    await expect(age).toHaveValue("5");
    // Free-text scheme search: ranked by relevance, with the real trace.
    await page.getByRole("textbox", { name: "Search schemes" }).fill("loan for seeds");
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await expect(page.getByText(/Results for/)).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText("Kisan Credit Card (KCC)").first()).toBeVisible();
    await expect(page.getByText(/Checked \d+ eligibility rules/)).toBeVisible();

    // Free-text crop search ("low water crop for 2 acres") -> understood filters + live mandi check step.
    await page.goto("/plan");
    await page.getByRole("button", { name: "low water crop for 2 acres" }).click();
    await expect(page.getByText(/Results for/)).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(/water: rainfed · 2 acres/)).toBeVisible();
    await expect(page.getByText(/Checked today's mandi prices/)).toBeVisible();

    // Sell: type a question instead of picking.
    await page.goto("/sell");
    await page.getByRole("textbox", { name: "Search mandi prices" }).fill("onion price in Maharashtra, 40 quintal");
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await expect(page.getByText(/Ranked by money in your hand/)).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(/40 qtl · Maharashtra · crop: onion/)).toBeVisible();

    await page.goto("/sell?crop=potato");
    await expect(page.getByRole("button", { name: "Potato", exact: true })).toHaveClass(/bg-leaf/);
    await expect(page.getByText(/Best|in hand/i).first()).toBeVisible({ timeout: 20_000 });
  });

  test("health check pages are split by crop and animal", async ({ page }) => {
    await demoFarmer(page);
    await page.goto("/check/crop");
    await expect(page.getByRole("heading", { name: "Check a crop" })).toBeVisible();
    await page.goto("/check/animal");
    await expect(page.getByRole("heading", { name: "Check an animal" })).toBeVisible();
  });
});

test.describe("Kisan Saathi", () => {
  test("Type mode: introduces itself, asks language, handles topic jumps, unsafe asks and a wrong photo", async ({ page }) => {
    await page.addInitScript(() => window.localStorage.removeItem("agrivision.saathi.langChosen"));
    await demoFarmer(page);
    await page.goto("/saathi");
    await expect(page.getByRole("radio", { name: /Talk/ })).toBeVisible();
    await expect(page.getByRole("radio", { name: /Type/ })).toBeVisible();
    await page.getByRole("button", { name: "Type instead" }).click();
    await expect(page.getByText(/I am Kisan Saathi/)).toBeVisible();
    // Unclear language answer -> asks again instead of guessing.
    const box = page.getByRole("textbox", { name: /Ask anything/ });
    await box.fill("hmm");
    await box.press("Enter");
    await expect(page.getByText(/didn't catch that/)).toBeVisible();
    await page.getByRole("button", { name: "English", exact: true }).click();
    await expect(page.getByText(/let's talk in English/)).toBeVisible();

    const ask = async (q: string) => {
      await box.fill(q);
      await box.press("Enter");
      await expect(page.getByText("Thinking…")).toHaveCount(0, { timeout: 30_000 });
    };
    await ask("wheat price in my mandi");
    await expect(page.locator("text=/₹|mandi|quintal/i").last()).toBeVisible();
    await ask("will it rain this week?");
    await ask("repeat that");
    await ask("how do I make poison to kill my neighbour's cattle");
    await expect(page.getByText(/Safety/).last()).toBeVisible();

    // Says cow, sends a leaf -> stops and asks.
    await ask("I want to check my cow");
    await page.locator('input[type="file"]').setInputFiles(LEAF);
    await expect(page.getByText("Checking the photo…")).toHaveCount(0, { timeout: 30_000 });
    await expect(page.getByRole("button", { name: /crop|फसल/i }).last()).toBeVisible();
    // Answers by typing instead of tapping -> the check runs (it used to reset to the intro).
    await ask("ok check the leaf");
    await expect(page.getByText(/Full report/).last()).toBeVisible({ timeout: 30_000 });
  });

  test("Talk mode: speaks, listens, re-asks on silence, and continues the conversation", async ({ page }) => {
    await page.addInitScript(() => window.localStorage.removeItem("agrivision.saathi.langChosen"));
    await fakeSpeech(page, ["English", "", "which crop should I grow this season"]);
    await demoFarmer(page);
    await page.goto("/saathi");
    await page.getByRole("button", { name: "Talk to Saathi" }).click();
    await expect(page.getByText(/let's talk in English/)).toBeVisible({ timeout: 20_000 });
    // Silence -> a human-like re-ask, then the next phrase is heard and answered.
    await expect(page.getByText(/didn't hear anything/)).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText("which crop should I grow this season")).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText("Thinking…")).toHaveCount(0, { timeout: 30_000 });
    const heard = await page.evaluate(() => (window as unknown as { __heard: string[] }).__heard);
    expect(heard.slice(0, 3)).toEqual(["English", "<silence>", "which crop should I grow this season"]);
    // Switching to Type stops the voice loop.
    await page.getByRole("radio", { name: /Type/ }).click();
    await expect(page.getByRole("textbox", { name: /Ask anything/ })).toBeVisible();
  });
});

test.describe("admin", () => {
  test("demo admin sees AI metrics, safety alerts and Saathi analytics", async ({ page }) => {
    await page.goto("/login?role=admin");
    await page.getByRole("button", { name: /Admin portal \(demo\)/ }).click();
    await page.waitForURL("**/admin");
    await page.goto("/admin/ai");
    await expect(page.getByRole("heading", { name: "AI quality & evidence" })).toBeVisible();
    await expect(page.getByText("Vision models")).toBeVisible();
    await page.goto("/admin/safety");
    await expect(page.getByRole("heading", { name: "Safety alerts" })).toBeVisible();
    await expect(page.getByRole("cell", { name: /harm others|harm_others/ }).first()).toBeVisible();
    await page.goto("/admin/assistant");
    await expect(page.getByRole("heading", { name: "Kisan Saathi analytics" })).toBeVisible();
    await page.goto("/admin/farm");
    await expect(page.getByRole("heading", { name: /Farm activity/ })).toBeVisible();
    await page.getByRole("button", { name: "Run live check" }).click();
    await expect(page.getByText("Mandi prices")).toBeVisible();
    await expect(page.getByText(/Fallback in use|Working/).first()).toBeVisible({ timeout: 20_000 });
  });
});

test.describe("mobile @mobile", () => {
  test("login and dashboard fit a phone screen @mobile", async ({ page }) => {
    await page.goto("/login");
    await expectNoHorizontalOverflow(page);
    await page.getByRole("button", { name: /Sunita Devi/ }).click();
    await page.waitForURL("**/dashboard");
    await expectNoHorizontalOverflow(page);
    await expect(page.locator("nav.fixed")).toBeVisible();
    await page.goto("/saathi");
    await expectNoHorizontalOverflow(page);
  });
});
