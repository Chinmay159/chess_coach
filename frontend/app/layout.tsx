import type { Metadata } from "next";
import { Inter } from "next/font/google";
import AppChrome from "@/components/AppChrome";
import AuthGate from "@/components/AuthGate";
import { AuthProvider } from "@/components/AuthProvider";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Chess Coach",
  description: "Upload a PGN and get Stockfish-powered move feedback.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <AuthProvider>
          <AuthGate>
            <AppChrome>{children}</AppChrome>
          </AuthGate>
        </AuthProvider>
      </body>
    </html>
  );
}
