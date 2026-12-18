export interface MyDataScope {
  session: string;
  tenant: string;
  user: string;
  persona: string | null;
  domain: string | null;
  membership: string;
  authorization: string;
  epoch: number;
}

// session 是登录实例比较标记，不是 Cookie 或令牌。
export function scopeKey(s: MyDataScope) {
  return JSON.stringify([
    s.session,
    s.tenant,
    s.user,
    s.persona,
    s.domain,
    s.membership,
    s.authorization,
    s.epoch,
  ]);
}

export function requestSlot(host: AbortSignal) {
  let current: AbortController | undefined;
  return {
    next() {
      current?.abort();
      current = new AbortController();
      return AbortSignal.any([host, current.signal]);
    },
    cancel() {
      current?.abort();
    },
  };
}
