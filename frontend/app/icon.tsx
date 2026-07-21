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

      <g transform="translate(23.5 23) scale(1.28) translate(-24 -24)">
        <path
          d="M16 35h16v3H16v-3Zm3-2h10v-2H19v2Zm2.2-4h5.6c1.1 0 2-.9 2-2 0-.4-.1-.8-.3-1.1L25.5 24l1.8-2.9c.2-.3.3-.7.3-1.1 0-1.1-.9-2-2-2h-5.6c-1.1 0-2 .9-2 2 0 .4.1.8.3 1.1l1.8 2.9-1.8 2.9c-.2.3-.3.7-.3 1.1 0 1.1.9 2 2 2Z"
          fill="#ffffff"
        />
      </g>
    </svg>,
    size,
  );
}
