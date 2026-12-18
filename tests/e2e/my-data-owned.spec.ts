import { test, expect } from "@playwright/test";
import { login } from "./helpers/login";
import { fixture } from "./helpers/settings";
import { myDataView, myDataViewports } from "./helpers/my-data";

// 预约 048 隔离夹具后才执行。两个账号必须都有至少一条本人可见资产。
test.skip(
  process.env.CTX_E2E_048 !== "1",
  "等待 048 隔离验证，未执行不得计入验收",
);
for (const viewport of myDataViewports) {
  for (const role of ["ADMIN", "MEMBER"]) {
    test(`048 ${role} ${viewport.width} 头像入口、返回与重新进入`, async ({
      page,
    }) => {
      await page.setViewportSize(viewport);
      await login(page, fixture(role), "/assets");
      const before = page.url();
      const view = myDataView(page);
      const enter = async () => {
        await page.getByLabel(/当前账号：/).click();
        await page
          .getByRole("menuitem", { name: "我的数据与关注", exact: true })
          .click();
        await view.checkOwned();
        await expect(view.summary).toBeVisible();
      };
      await enter();
      await view.following.click();
      await expect(view.following).toHaveAttribute("aria-selected", "true");
      await expect(view.panel.locator(".md-counts")).toHaveCount(0);
      await view.search.fill("返回后不得恢复");
      await page.keyboard.press("Escape");
      await expect(view.panel).toHaveCount(0);
      await expect(page).toHaveURL(before);
      await enter();
      await expect(view.search).toHaveValue("");
      await expect(view.type).toHaveValue("");
    });
  }
}
