import { shellSession } from "../../../apps/web/src/__tests__/shell-fixtures.ts";
const user = {
  type: "user",
  id: "00000000-0000-4000-8000-000000000001",
  name: "offline-047",
};
const group = {
  team: {
    type: "team",
    id: "00000000-0000-4000-8000-000000000002",
    name: "group-047",
  },
  teamType: "Group",
  hasVisibleChildren: false,
};
group.path = [group.team.id];
const dept = {
  team: {
    ...group.team,
    name: "dept-047",
    id: "00000000-0000-4000-8000-000000000003",
  },
  teamType: "Department",
  hasVisibleChildren: true,
};
dept.path = [dept.team.id];
const asset = {
  id: "00000000-0000-4000-8000-000000000004",
  name: "asset-047",
  entityType: "table",
  fqn: "test.asset",
};
const teamPath = "/bff/v1/members/teams/" + group.team.id;
const ready = (value) => ({ state: "ready", value });
const empty = ready({ direct: [], inherited: [] });
const session = shellSession({ loginInstance: "a".repeat(64) });
export const root = "/bff/v1/members";
export function fixtures(users, teams) {
  const access = {
    personal: "visible",
    members: users || teams ? "visible" : "denied",
    memberUsers: users ? "visible" : "denied",
    memberTeams: teams ? "visible" : "denied",
  };
  const data = {
    "/bff/v1/me": session.user,
    "/bff/v1/shell/session": session,
    "/bff/v1/settings/access": access,
    [root + "/users"]: {
      items: [{ user, ...(teams ? { teams: [group.team] } : {}) }],
    },
    [root + "/users/" + user.id]: {
      user,
      description: "offline profile",
      teams: teams ? ready([group.team]) : { state: "denied" },
      roles: { state: "unavailable" },
      personas: empty,
    },
    [root + "/teams"]: { items: [group, dept] },
    [teamPath]: {
      node: group,
      defaultRoles: ready([]),
      defaultPersona: ready(null),
    },
    [teamPath + "/users"]: { items: [{ user }] },
    [teamPath + "/assets"]: { state: "ready", items: [asset] },
    [teamPath + "/assets/" + asset.id]: {
      asset,
      teams: ready([group.team]),
      domains: ready([]),
    },
  };
  return data;
}
