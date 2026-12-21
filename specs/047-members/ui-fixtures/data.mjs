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
  const admin = {
    user,
    isAdmin: true,
    contactEmail: "admin047@example.invalid",
    roles: { state: "unavailable" },
    ...(teams ? { teams: [group.team] } : {}),
  };
  const node = {
    ...group,
    description: "维护质量报表",
    childCount: 0,
    assetCount: 1,
    ...(users ? { userCount: 1 } : {}),
  };
  const departmentPath = root + "/teams/" + dept.team.id;
  const department = {
    ...dept,
    childCount: 1,
    ...(users ? { userCount: 1 } : {}),
  };
  const data = {
    "/bff/v1/me": session.user,
    "/bff/v1/shell/session": session,
    "/bff/v1/settings/access": access,
    [root + "/users"]: {
      items: [admin],
    },
    [root + "/users/" + user.id]: {
      ...admin,
      domains: ready(domains),
      defaultPersona: ready(null),
      description: "offline profile",
      teams: teams ? ready([group.team]) : { state: "denied" },
      roles: { state: "unavailable" },
      personas: empty,
    },
    [root + "/organization"]: {
      name: "离线组织",
      description: "离线组织说明",
      email: "org047@example.invalid",
      subscription: "组织订阅",
      domains,
      owners: [group.team],
      ...(users ? { userCount: 1 } : {}),
    },
    [root + "/teams"]: { items: [node, department] },
    [departmentPath]: {
      node: department,
      description: "部门汇总说明",
      defaultRoles: ready([]),
      ...(users ? { userCount: 1 } : {}),
    },
    ...(users ? { [departmentPath + "/users"]: { items: [admin] } } : {}),
    [teamPath]: {
      node,
      description: node.description,
      email: "group047@example.invalid",
      subscription: "团队订阅",
      domains,
      owners: users ? [user] : [],
      ...(users ? { userCount: 1 } : {}),
      defaultRoles: ready([]),
      defaultPersona: ready(null),
    },
    [teamPath + "/users"]: { items: [admin] },
    [teamPath + "/assets"]: { state: "ready", items: [asset] },
    [teamPath + "/assets/" + asset.id]: {
      asset,
      teams: ready([group.team]),
      domains: ready([]),
    },
  };
  if (!users) {
    delete data[root + "/users"];
    delete data[root + "/users/" + user.id];
    delete data[teamPath + "/users"];
  }
  if (!teams)
    for (const path of Object.keys(data))
      if (path.startsWith(root + "/teams") || path === root + "/organization")
        delete data[path];
  return data;
}

const domains = [{ fqn: "quality", name: "质量域" }];
export function directory(users = true, teams = true) {
  const data = fixtures(users, teams);
  if (!users) return data;
  const admin = data[root + "/users"].items[0];
  admin.roles = ready({
    direct: [
      {
        type: "role",
        id: "00000000-0000-4000-8000-000000000009",
        name: "数据审核",
      },
    ],
    inherited: [],
  });
  data[root + "/users/" + admin.user.id].roles = admin.roles;
  const regular = {
    id: "00000000-0000-4000-8000-000000000005",
    type: "user",
    name: "offline-reader",
    displayName: "林澄",
  };

  const persona = {
    type: "persona",
    id: "00000000-0000-4000-8000-000000000008",
    name: "quality",
    displayName: "质量视角",
    disambiguate: false,
  };
  data[root + "/users/" + regular.id] = {
    user: regular,
    isAdmin: false,
    contactEmail: "reader047@example.invalid",
    domains: ready(domains),
    defaultPersona: ready(persona),
    description: "负责数据质量核对与报表维护。",
    teams: teams ? ready([dept.team]) : { state: "denied" },
    roles: {
      state: "ready",
      value: {
        direct: [
          {
            type: "role",
            id: "00000000-0000-4000-8000-000000000006",
            name: "报表维护",
          },
        ],
        inherited: [
          {
            type: "role",
            id: "00000000-0000-4000-8000-000000000007",
            name: "质量复核",
          },
        ],
      },
    },
    personas: ready({ direct: [persona], inherited: [] }),
  };

  const { user, roles, isAdmin, contactEmail } =
    data[root + "/users/" + regular.id];
  data[root + "/users"].items.unshift({
    user,
    roles,
    isAdmin,
    contactEmail,
    ...(teams ? { teams: [dept.team] } : {}),
  });
  if (teams) {
    data[root + "/organization"].userCount = 2;
    const path = root + "/teams/" + dept.team.id;
    data[path].node.userCount = data[path].userCount = 2;
    data[path + "/users"].items = [...data[root + "/users"].items];
  }
  return data;
}

export function response(data, url) {
  const result = data[url.pathname];
  if (!result) return result;
  // 同一组有两条完整路径。详情应保留点击时选择的路径。
  const nested = [dept.team.id, group.team.id];
  if (url.pathname === root + "/teams" && url.searchParams.has("parentPath")) {
    return {
      items:
        url.searchParams.get("parentPath") === dept.team.id
          ? [{ ...data[teamPath].node, path: nested }]
          : [],
    };
  }
  if (
    url.pathname === teamPath &&
    url.searchParams.get("path") === nested.join(",")
  ) {
    return { ...result, node: { ...result.node, path: nested } };
  }
  if (url.pathname !== root + "/users") return result;
  const q = (url.searchParams.get("q") ?? "").trim().toLowerCase();
  return {
    items: result.items.filter(
      ({ user, isAdmin }) =>
        (url.searchParams.get("adminsOnly") !== "true" || isAdmin === true) &&
        [user.name, user.displayName].some((name) =>
          name?.toLowerCase().includes(q),
        ),
    ),
  };
}
