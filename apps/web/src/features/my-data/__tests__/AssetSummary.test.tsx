import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { AssetSummary } from "../AssetSummary";

it("retains known public references when some labels cannot be verified", () => {
  render(
    <AssetSummary
      data={{
        item: {
          name: "订单",
          asset: {
            entityType: "table",
            id: "00000000-0000-4000-a000-000000000001",
            fqn: "s.db.sales",
          },
          follow: "unknown",
        },
        domains: [{ type: "domain", id: "d", name: "财务" }],
        owners: [
          { type: "user", id: "u", displayName: "甲" },
          { type: "team", id: "t", name: "乙" },
        ],
        unavailable: ["owners", "domains", "description", "follow"],
        canChangeFollow: false,
      }}
    />,
  );
  for (const visible of ["财务", "甲", "乙"])
    expect(screen.getByText(new RegExp(visible))).toBeInTheDocument();
  expect(screen.getAllByText(/暂时无法核实/).length).toBeGreaterThan(0);
  expect(screen.queryByText("暂无描述")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});
