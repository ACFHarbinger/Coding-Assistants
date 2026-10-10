export function Mark({ className = "" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      aria-hidden="true"
      className={className}
    >
      <rect
        x="4"
        y="4"
        width="56"
        height="56"
        rx="4"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      <path
        d="M18 44V20h10.5c5.2 0 8.5 2.8 8.5 7.2 0 3.2-1.8 5.6-4.6 6.6L38 44h-6.2l-4.8-9.2H24V44H18zm6-14.4h4.2c2.4 0 3.8-1.2 3.8-3.2s-1.4-3.1-3.8-3.1H24v6.3z"
        fill="currentColor"
      />
      <circle cx="46" cy="20" r="3" fill="currentColor" />
    </svg>
  );
}
