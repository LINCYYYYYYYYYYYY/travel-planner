import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Yatra, plan your India trip",
  description: "Tell us where you want to go. Get trains, buses, stays, places and rupee costs in one plan.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <div className="toran" aria-hidden />
        <main className="mx-auto max-w-3xl px-5 pb-40 pt-8">{children}</main>
      </body>
    </html>
  );
}
