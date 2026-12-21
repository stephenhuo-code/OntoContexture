export function CategoryIcon({ kind }: { kind: string }) {
  return (
    <svg
      width="22"
      height="22"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
    >
      {kind === "团队" ? (
        <>
          <circle cx="12" cy="8" r="3.5" />
          <path d="M5 20v-1a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v1M5 7a3 3 0 0 0 0 6m14-6a3 3 0 0 1 0 6M1 19a4 4 0 0 1 3-4m19 4a4 4 0 0 0-3-4" />
        </>
      ) : kind === "管理员" ? (
        <>
          <circle cx="9" cy="7" r="4" />
          <path d="M2 21v-2a6 6 0 0 1 6-6h2M18 12l1.6 3.2 3.4.5-2.5 2.5.6 3.5-3.1-1.6-3.1 1.6.6-3.5-2.5-2.5 3.4-.5z" />
        </>
      ) : (
        <>
          <circle cx="12" cy="7" r="4" />
          <path d="M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2" />
        </>
      )}
    </svg>
  );
}
export const descriptions = {
  团队: "按组织层级查看团队及其可见信息。",
  管理员: "查看组织中的管理员及其个人资料。",
  用户: "按姓名或用户名查找成员，查看个人资料。",
};
export function Title({
  kind,
  teamName,
  reveal,
}: {
  kind?: keyof typeof descriptions;
  teamName?: string;
  reveal?: (heading: HTMLHeadingElement | null) => void;
}) {
  return (
    <div className="members-title">
      <span className="account-heading-icon" aria-hidden>
        <CategoryIcon kind={kind ?? "团队"} />
      </span>
      <div>
        <h2 ref={reveal} tabIndex={reveal ? -1 : undefined}>
          {teamName ?? (kind === "团队" ? "组织" : (kind ?? "成员与团队"))}
        </h2>
        <p>{kind ? descriptions[kind] : "查看组织中的团队和成员。"}</p>
      </div>
    </div>
  );
}
