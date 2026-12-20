import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { AppProviders } from "@/providers/app-providers";
import { Header } from "@/components/layout/header";
import { Footer } from "@/components/layout/footer";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "SmartSearch — Discover Smarter",
  description:
    "AI-powered product discovery with intelligent search and personalized recommendations.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
  lang="en"
  className={`${geistSans.variable} ${geistMono.variable}`}
>
  <body className="font-sans antialiased">
        <AppProviders>
          <div className="flex min-h-dvh flex-col">
            <Header />

            <main className="min-w-0 flex-1">
              {children}
            </main>

            <Footer />
          </div>
        </AppProviders>
      </body>
    </html>
  );
}