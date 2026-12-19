import type { MemberScope } from "./detailInvalidation";
import type { UserRef } from "@contexture/ts-api";
import { MemberLabel, UserList } from "./MemberDirectory";
export function MemberCandidateList({
  epoch,
  signal,
  selected,
  onChange,
  disabled,
  onReadyChange,
}: MemberScope & {
  selected: readonly UserRef[];
  onChange: (next: UserRef[]) => void;
  disabled?: boolean;
  onReadyChange?: (ready: boolean) => void;
}) {
  return (
    <UserList
      epoch={epoch}
      signal={signal}
      disabled={disabled}
      onReadyChange={onReadyChange}
      renderRow={(row) => {
        const same = (item: UserRef) =>
          item.type === row.user.type && item.id === row.user.id;
        return (
          <label className="flex cursor-pointer items-center gap-3 p-3 hover:bg-slate-50">
            <input
              type="checkbox"
              disabled={disabled}
              checked={selected.some(same)}
              onChange={(e) =>
                onChange(
                  e.target.checked
                    ? [...selected, row.user]
                    : selected.filter((item) => !same(item)),
                )
              }
            />
            <MemberLabel row={row} />
          </label>
        );
      }}
    />
  );
}
