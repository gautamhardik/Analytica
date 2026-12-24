import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "@fontsource-variable/bricolage-grotesque";
import "@fontsource-variable/geist-mono";
import { Shell } from "@/ui/shell";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Analytica", template: "%s · Analytica" },
  description: "Fly through two years of a Brazilian marketplace: 98,666 orders drawn as points of light.",
};
export const viewport: Viewport = { themeColor: "#0a1210", colorScheme: "dark" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body><Shell>{children}</Shell></body>
    </html>
  );
}
