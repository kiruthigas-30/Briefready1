import type { ReactNode } from "react";
import type { Metadata } from "next";
import { Inter, Space_Grotesk } from "next/font/google";
import "./globals.css";
import { AuthModalProvider } from "@/components/auth/auth-modal-provider";
import { Navbar } from "@/components/layout/navbar";

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  variable: "--font-space-grotesk",
  display: "swap",
});

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  applicationName: "BriefReady",
  title: "BriefReady: Clarity before code",
  description:
    "AI-powered requirement intelligence that turns vague client messages into structured, actionable project briefs.",
  openGraph: {
    title: "BriefReady: Clarity before code",
    description:
      "AI-powered requirement intelligence that turns vague client messages into structured, actionable project briefs.",
    type: "website",
  },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${spaceGrotesk.variable} ${inter.variable}`}>
      <body>
        <AuthModalProvider>
          <Navbar />
          {children}
        </AuthModalProvider>
      </body>
    </html>
  );
}
