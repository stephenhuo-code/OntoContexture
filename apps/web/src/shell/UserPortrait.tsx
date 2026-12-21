export function UserPortrait({ className }: { className: string }) {
  return (
    <svg
      aria-hidden="true"
      className={className}
      style={{ backgroundColor: "#deebff" }}
      viewBox="0 0 48 48"
    >
      <path fill="#3468be" d="M4 49q1-13 15-15h10q14 2 15 15" />
      <path fill="#fff" d="m16 35 8 12 8-12-4-2h-8z" />
      <path fill="#efb58f" d="M20 28h8v7q-4 6-8 0z" />
      <path
        fill="#ffdab6"
        d="M12 17q0-11 12-11t12 11v4q5-2 1 5l-2 1q-3 7-11 7t-11-7l-2-1q-4-7 1-5z"
      />
      <path
        fill="#223751"
        d="M12 22C7 10 15 4 22 5c6-3 14 1 16 6l-3-1q4 5 1 12l-3-7q-8 3-16-2-1 5-3 5l-1 4z"
      />
      <g stroke="#223751" strokeWidth="1.5" fill="none">
        <rect x="14" y="19" width="9" height="7" rx="3" />
        <rect x="25" y="19" width="9" height="7" rx="3" />
        <path d="M23 21h2M12 20l2 1m20 0 2-1" />
      </g>
      <g fill="#223751">
        <circle cx="19" cy="22" r="1" />
        <circle cx="29" cy="22" r="1" />
      </g>
      <path
        d="M21 29q3 2 6 0"
        fill="none"
        stroke="#ad604b"
        strokeLinecap="round"
      />
      <path fill="#558ce2" d="m16 34 8 13-11-8zm16 0-8 13 11-8z" />
    </svg>
  );
}
