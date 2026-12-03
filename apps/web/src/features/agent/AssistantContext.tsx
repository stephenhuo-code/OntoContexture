import {
  createContext,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { PageContext } from "@contexture/ts-api";

/**
 * 007 页面助手的前端状态（data-model「状态与生命周期」）：只在内存中。
 * 放在受保护外壳内（随登录用户重建，FR-015），离开资产页去工作台再返回时保留（FR-013）。
 */
interface AssistantState {
  open: boolean;
  setOpen: (open: boolean) => void;
  sessionId: string | null;
  setSessionId: (id: string | null) => void;
  /** 资产页当前选中的资产（随下一条消息附带的候选） */
  asset: PageContext | null;
  setAsset: (asset: PageContext | null) => void;
  /** 用户可移除和恢复附带（FR-006） */
  attach: boolean;
  setAttach: (attach: boolean) => void;
  /** 「就此资产提问」：打开助手并附带该资产 */
  askAbout: (asset: PageContext) => void;
}

const Context = createContext<AssistantState | null>(null);

export function AssistantProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [asset, setAsset] = useState<PageContext | null>(null);
  const [attach, setAttach] = useState(true);
  const value = useMemo<AssistantState>(
    () => ({
      open,
      setOpen,
      sessionId,
      setSessionId,
      asset,
      setAsset,
      attach,
      setAttach,
      askAbout: (a) => {
        setAsset(a);
        setAttach(true);
        setOpen(true);
      },
    }),
    [open, sessionId, asset, attach],
  );
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useAssistant(): AssistantState {
  const value = useContext(Context);
  if (!value) throw new Error("useAssistant 须在 AssistantProvider 内使用");
  return value;
}
