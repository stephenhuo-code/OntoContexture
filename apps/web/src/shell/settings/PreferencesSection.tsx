import { useState } from "react";
import { useShellSession } from "../ShellSessionProvider";
import { useCompact, writeCompact } from "./compact";
export function PreferencesSection() {
  const {
    session: { user },
  } = useShellSession();
  const compact = useCompact(user);
  const [failed, set] = useState(false);
  return (
    <>
      <div className="account-row">
        <div>
          <strong>紧凑侧栏</strong>
          <p>默认仅显示主栏图标，偏好保存在当前浏览器。</p>
        </div>
        <button
          role="switch"
          aria-label="紧凑侧栏"
          aria-checked={compact}
          onClick={() => set(!writeCompact(user, !compact))}
        />
      </div>
      {failed && <p role="alert">无法保存偏好，本次设置仅在当前页面生效。</p>}
    </>
  );
}
