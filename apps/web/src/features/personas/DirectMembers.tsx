import { MemberCandidateList, type UserRef } from "../members";

export function DirectMembers({
  epoch,
  signal,
  selected,
  onChange,
  disabled,
  creating,
  onReadyChange,
}: {
  epoch: number;
  signal: AbortSignal;
  selected: UserRef[];
  onChange: (next: UserRef[]) => void;
  disabled: boolean;
  creating: boolean;
  onReadyChange: (ready: boolean) => void;
}) {
  return (
    <section>
      {creating ? (
        <h2>直接成员（可选）</h2>
      ) : (
        <p>取消勾选只移除直接分配，团队继承仍然有效。</p>
      )}
      <MemberCandidateList
        {...{ epoch, signal }}
        onReadyChange={onReadyChange}
        selected={selected}
        onChange={onChange}
        disabled={disabled}
      />
    </section>
  );
}
