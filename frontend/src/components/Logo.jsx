import { useId } from "react";

export function LogoMark({ size = 36, className = "" }) {
  const id = useId();
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 48 48" fill="none" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={`${id}-a`} x1="8" y1="44" x2="40" y2="4" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#C2410C" />
          <stop offset="0.35" stopColor="#E4570C" />
          <stop offset="0.7" stopColor="#F97316" />
          <stop offset="1" stopColor="#FB923C" />
        </linearGradient>
      </defs>
      <path
        d="M13 43C13 31 21 26.5 23.5 19C25.8 12 33.5 10 35.6 15C37.2 19 32.6 21.6 29.6 19.4"
        stroke={`url(#${id}-a)`}
        strokeWidth="3.6"
        strokeLinecap="round"
      />
      <path d="M13.4 35.5C7 35.2 4.8 29.6 6 25c5.8-.3 9.6 4 7.4 10.5z" fill={`url(#${id}-a)`} />
      <path d="M19.6 30.2c5.8-1 10.4 1.8 11.6 7.4-6 1.4-11-1.4-11.6-7.4z" fill={`url(#${id}-a)`} opacity="0.88" />
      <path d="M38.5 3.5l1.7 4.3 4.3 1.7-4.3 1.7-1.7 4.3-1.7-4.3-4.3-1.7 4.3-1.7z" fill="#FB923C" />
    </svg>
  );
}

export default function Logo({ size = 36, text = true, className = "" }) {
  return (
    <span className={`logo ${className}`}>
      <LogoMark size={size} />
      {text ? (
        <span className="logo-text">
          Twiggy <i className="serif">Genie</i>
        </span>
      ) : null}
    </span>
  );
}
