// 通用文案
import identity from "@contexture/ui/identity/copy.zh-CN.json";

export default {
  identity,
  brand: "织境",
  notConnected: "尚未接入",
  notFound: "页面不存在",
  userId: "用户 ID",
  tenant: "租户",
  currentAccount: (name: string, id: string) => `当前账号：${name}，${id}`,
  relogin: "重新登录",
  home: "返回首页",
  httpFailure: "请求失败",
  roles: {
    admin: "管理员",
    "ai-engineer": "AI 工程师",
    "business-user": "业务用户",
  } as Record<string, string>,
  // 005 源系统元数据采集
  sources: {},
  notOpen: "尚未开放",
  pendingTitle: (title: string) => `${title}尚未开放`,
  pendingDescription: "此功能正在建设中，你可以先返回首页查看当前工作空间。",
  missingDescription: "这个地址没有对应的页面，请返回首页继续。",
};
