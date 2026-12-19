const roles = [
  "ADMIN",
  "MEMBER",
  "NAV_ONLY",
  "LOGOUT_RETRY",
  "NAV_READ",
  "GRANTS",
  "GRANTS_REVOKE",
  "PREF_DOMAIN",
  "SECOND",
  "PERSONA_USER",
  "PERSONA_CHANGE",
  "BIO_USER",
  "BIO_EXTENSION",
];

export function windowAccount(
  role: string,
  env: Record<string, string | undefined>,
) {
  if (env.CTX_E2E_045 !== "1" || !roles.includes(role))
    throw Error("045 未指定预约窗口或合法角色");
  const base = env.CTX_E2E_BASE_URL;
  const url = base && URL.canParse(base) ? new URL(base) : null;
  if (
    !url ||
    url.origin !== base ||
    !(
      url.protocol === "https:" ||
      (url.protocol === "http:" &&
        ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname))
    )
  )
    throw Error("045 需要已登记的 HTTPS 或本机回调源");
  const key = "CTX_E2E_045_" + role;
  const username = env[key];
  const password = env[key + "_PASSWORD"];
  if (!username || !/^t045-[a-z0-9-]+$/.test(username) || !password?.trim())
    throw Error("045 需要专用账号和显式口令 " + role);
  if (
    roles.some(
      (other) => other !== role && env["CTX_E2E_045_" + other] === username,
    )
  )
    throw Error("045 角色不能共用账号 " + role);
  return { username, password };
}
