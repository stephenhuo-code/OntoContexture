// 登录与会话
export default {
  session: {
    checking: "正在确认身份",
    login: "登录织境",
    loginDescription: "请使用企业账号登录。",
    loginAction: "使用企业账号登录",
    forbidden: "无权访问织境",
    forbiddenDescription: "当前账号需要管理员或 AI 工程师权限。",
    unavailable: "暂时无法确认身份",
    unavailableDescription: "服务暂时不可用，请稍后重试。",
    retry: "重试",
    logout: "退出",
    logoutFailure: "退出未完成，请重试。",
  },
  failure: {
    cancelled: {
      title: "登录已取消",
      description: "登录尚未完成，可以重新使用企业账号登录。",
    },
    invalid_response: {
      title: "登录未完成",
      description: "登录请求已失效或响应无效，请重新登录。",
    },
    unavailable: {
      title: "登录服务暂时不可用",
      description: "请稍后重新登录。",
    },
    internal: {
      title: "登录暂未完成",
      description: "服务处理遇到问题，请重新登录。",
    },
    // 044 FR-009：签名令牌中没有本部署组织（措辞待负责人验收确认）
    not_member: {
      title: "无法登录织境",
      description: "你的账号不属于本部署的组织，请联系企业管理员。",
    },
  },
};
