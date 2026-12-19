import process from "node:process";
import console from "node:console";
import { windowAccount } from "./helpers/settings-window.ts";

const roles = process.argv.slice(2);
if (!roles.length) throw Error("045 请指定本窗口角色");
for (const role of roles) windowAccount(role, process.env);
console.info("045 本地配置检查通过，未登录", roles.length);
