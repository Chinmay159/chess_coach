import type { Metadata } from "next";
import AppChrome from "@/components/AppChrome";
import AuthGate from "@/components/AuthGate";
import { AuthProvider } from "@/components/AuthProvider";
import "./globals.css";

export const metadata: Metadata = {
  title: "SecondMove",
  description: "Upload a PGN and get Stockfish-powered move feedback.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>
          <AuthGate>
            <AppChrome>{children}</AppChrome>
          </AuthGate>
        </AuthProvider>
      </body>
    </html>
  );
}
