export function RescueBiteMark({ size = 28 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <path
        d="M3 5C3 3.895 3.895 3 5 3H19.2C19.07 3.47 19 3.97 19 4.5C19 7.538 21.462 10 24.5 10C24.67 10 24.836 9.992 25 9.977V23C25 24.105 24.105 25 23 25H5C3.895 25 3 24.105 3 23V5Z"
        fill="#F2B01E"
        stroke="currentColor"
        strokeWidth="1.75"
      />
      <path
        d="M7 11H16M7 16H20M7 20H14"
        stroke="#17140F"
        strokeWidth="1.75"
        strokeLinecap="square"
      />
    </svg>
  );
}
