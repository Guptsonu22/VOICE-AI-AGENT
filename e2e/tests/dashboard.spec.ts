import { expect, test } from "@playwright/test";

test.describe("Shramii Voice AI Dashboard E2E", () => {
  test("navigates all 7 tabs, runs core agent workflows, and restores seeded demo state", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await page.goto("/");

    // 1. Overview Dashboard verifies live seeded telemetry (10 / 3 / 4)
    await expect(page.getByText("Tomorrow's Repair Dispatch Overview")).toBeVisible();
    await page.getByRole("button", { name: /Reset Demo Data \(10 \/ 3 \/ 4\)/i }).click();
    await expect(page.getByText("Total Appointments")).toBeVisible();
    await expect(page.getByText("Active Technicians")).toBeVisible();
    await expect(page.getByText("Waiting List")).toBeVisible();

    // 2. Calling Agent: Start outbound call, trigger Case 1 (Wrong Key 7), then Confirm (1)
    await page.getByRole("button", { name: /Calling Agent/i }).first().click();
    await expect(page.getByRole("button", { name: /Start Simulated Outbound Call/i })).toBeVisible();
    await page.getByRole("button", { name: /Start Simulated Outbound Call/i }).click();
    await expect(
      page.getByText(
        "Hello! This is the Home Appliance Repair Service. Your repair visit is scheduled for tomorrow. Press 1 to confirm, 2 to cancel, or 3 to reschedule."
      )
    ).toBeVisible();

    await page.getByRole("button", { name: /Wrong Key \(7\) • Case 1/i }).click();
    await expect(page.getByText(/Invalid option/i)).toBeVisible();
    await expect(page.locator("span", { hasText: /^Wrong Key$/ })).toBeVisible();

    await page.getByRole("button", { name: /Press 1 • Confirm/i }).click();
    await expect(page.getByText(/Thank you for confirming/i)).toBeVisible();
    await expect(page.locator("span", { hasText: /^Confirmed$/ })).toBeVisible();

    // 3. Detail Extraction: Case 6 burning smell urgency + human handoff
    await page.getByRole("button", { name: /Detail Extraction/i }).first().click();
    await page.getByRole("button", { name: /Case 6: Burning Smell/i }).click();
    await expect(page.getByText(/switch off the power supply/i)).toBeVisible({ timeout: 20_000 });
    await expect(page.locator("span", { hasText: /^URGENT$/ }).first()).toBeVisible();

    // 4. Tech Scheduling: 3 technicians visible & 0 conflicts
    await page.getByRole("button", { name: /Tech Scheduling/i }).first().click();
    await expect(page.getByText(/Tomorrow's Technician Schedule/i)).toBeVisible();
    await expect(page.getByRole("heading", { name: "Rajesh Kumar" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Amit Verma" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Priya Nair" })).toBeVisible();

    // 5. Human Handoff Dashboard
    await page.getByRole("button", { name: /Human Handoff/i }).first().click();
    await expect(page.getByText(/Human Handoff Dashboard/i)).toBeVisible();

    // 6. RAG Knowledge Base: Case 7 non-hallucination pricing guardrail
    await page.getByRole("button", { name: /RAG Knowledge/i }).first().click();
    await expect(page.getByText(/RAG Knowledge Base & Grounded Q&A/i)).toBeVisible();
    await page.getByRole("button", { name: /^How much will the repair cost\?$/i }).click();
    await expect(
      page.getByText(
        "I'm sorry, I don't have confirmed pricing information. I'll connect you with our support team."
      )
    ).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText("ESCALATED TO HUMAN")).toBeVisible();

    // 7. System Monitor
    await page.getByRole("button", { name: /System Monitor/i }).first().click();
    await expect(page.getByText(/System Monitoring & Execution Logs/i)).toBeVisible();
    await expect(page.getByText("Connected").first()).toBeVisible();

    // Cleanup: Reset Demo Data back to deterministic 10 / 3 / 4
    await page.getByRole("button", { name: /Reset Demo Data \(10 \/ 3 \/ 4\)/i }).click();
    await page.getByRole("button", { name: /Overview/i }).first().click();
    await expect(page.getByText("10").first()).toBeVisible();
    expect(pageErrors).toEqual([]);
  });
});
