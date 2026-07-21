import { ImageResponse } from "next/og";

export const size = {
  width: 48,
  height: 48,
};

export const contentType = "image/png";
export const dynamic = "force-static";

export default function Icon() {
  return new ImageResponse(
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="48"
      height="48"
      viewBox="0 0 48 48"
      fill="none"
    >
      <rect width="48" height="48" rx="12" fill="#154212" />

      <g fill="#ffffff">
        <circle cx="24" cy="14.5" r="5.5" />
        <path
          d="M18.5 33.5h11c.6-4.8-2.1-7.1-4-9.1-1-1-1.5-2.1-1.5-3.4 0-1.1.3-2.1.8-3h-1.6c.5.9.8 1.9.8 3 0 1.3-.5 2.4-1.5 3.4-1.9 2-4.6 4.3-4 9.1Z"
        />
        <path d="M16 36h16v3H16v-3Z" />
        <path d="M13.5 40.5h21v3h-21v-3Z" />
      </g>
    </svg>,
    size,
  );
}
