import type { Metadata, Viewport } from "next";
import { Manrope, Noto_Sans_Devanagari, Source_Serif_4, Tiro_Devanagari_Hindi } from "next/font/google";

import { SplashScreen } from "@/components/brand/splash-screen";
import { AppProviders } from "@/providers/app-providers";

import "./globals.css";

const serif = Source_Serif_4({ subsets: ["latin"], weight: ["500", "600", "700"], variable: "--font-serif", display: "swap" });
const manrope = Manrope({ subsets: ["latin"], variable: "--font-manrope", display: "swap" });
const devaSans = Noto_Sans_Devanagari({ subsets: ["devanagari"], weight: ["400", "500", "600", "700"], variable: "--font-deva-sans", display: "swap" });
const devaSerif = Tiro_Devanagari_Hindi({ subsets: ["devanagari"], weight: "400", variable: "--font-deva-serif", display: "swap" });

export const metadata: Metadata = {
  title: { default: "Agri-Vision — AI farm assistant for crops & livestock", template: "%s · Agri-Vision" },
  description:
    "Offline-first, bilingual (Hindi/English) farm assistant: crop & livestock disease checks, Kisan Saathi chat and voice, crop planning, government schemes, crop tracking and best-mandi selling.",
  icons: { icon: "/icon.svg" },
};

export const viewport: Viewport = {
  themeColor: "#f6f6f1",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${serif.variable} ${manrope.variable} ${devaSans.variable} ${devaSerif.variable}`}
      data-scroll-behavior="smooth"
      suppressHydrationWarning
    >
      <body className="relative min-h-dvh">
        <AppProviders>
          <SplashScreen />
          <div className="relative z-10 flex min-h-dvh flex-col">{children}</div>
        </AppProviders>
      </body>
    </html>
  );
}
