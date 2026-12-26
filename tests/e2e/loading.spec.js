const { test, expect } = require("@playwright/test");

const baseUrl = process.env.BASE_URL || "http://127.0.0.1:8000";

async function openLogin(page) {
    await page.goto(new URL("/login/", baseUrl).toString());
}

test("shows the loading overlay when submitting a form", async ({ page }) => {
    await openLogin(page);
    await page.evaluate(() => {
        document.addEventListener("submit", (event) => event.preventDefault(), {
            once: true,
        });
    });

    await page.getByLabel("Username").fill("loading-test");
    await page.getByLabel("Password").fill("not-a-real-password");

    await page.getByRole("button", { name: "Sign in" }).click();

    await expect(page.locator("#loading-overlay")).toBeVisible();
    await expect(page.locator("body")).toHaveAttribute("aria-busy", "true");
});

test("shows the loading overlay when navigating to another page", async ({ page }) => {
    await openLogin(page);
    await page.evaluate(() => {
        const link = document.createElement("a");
        link.href = "/loading-test/";
        link.textContent = "Test navigation";
        document.body.append(link);
        document.addEventListener("click", (event) => {
            if (event.target.closest("a")) {
                event.preventDefault();
            }
        }, { once: true });
    });

    await page.getByRole("link", { name: "Test navigation" }).click();

    await expect(page.locator("#loading-overlay")).toBeVisible();
    await expect(page.locator("body")).toHaveAttribute("aria-busy", "true");
});

test("hides the loading overlay after a page is shown", async ({ page }) => {
    await openLogin(page);
    await page.evaluate(() => {
        window.dispatchEvent(new Event("pagehide"));
    });
    await expect(page.locator("#loading-overlay")).toBeVisible();

    await page.evaluate(() => {
        window.dispatchEvent(new Event("pageshow"));
    });
    await expect(page.locator("#loading-overlay")).toBeHidden();
});

test("shows Lord Venkateswara Swamy as the full-page login background", async ({ page }) => {
    await openLogin(page);

    const background = page.getByRole("img", {
        name: "Lord Venkateswara Swamy",
    });
    await expect(background).toBeVisible();

    const backgroundImage = await background.evaluate((element) => ({
        image: getComputedStyle(element).backgroundImage,
        size: getComputedStyle(element).backgroundSize,
        bounds: element.getBoundingClientRect().toJSON(),
    }));
    expect(backgroundImage.image).toContain(
        "/static/dashboard/images/venkateswara-swamy.jpg"
    );
    expect(backgroundImage.size).toContain("cover");
    expect(backgroundImage.bounds.x).toBe(0);
    expect(backgroundImage.bounds.y).toBe(0);
    expect(backgroundImage.bounds.width).toBe(page.viewportSize().width);
    expect(backgroundImage.bounds.height).toBe(page.viewportSize().height);
});

test("number fields do not change with the mouse wheel or arrow keys", async ({ page }) => {
    await openLogin(page);
    await page.evaluate(() => {
        const input = document.createElement("input");
        input.id = "wheel-test-amount";
        input.type = "number";
        input.step = "1";
        input.value = "100";
        document.body.append(input);
    });

    const input = page.locator("#wheel-test-amount");
    await input.hover();
    await input.focus();
    await page.mouse.wheel(0, 500);
    await page.keyboard.press("ArrowUp");
    await page.keyboard.press("ArrowDown");

    await expect(input).toHaveValue("100");
});
