import { Inter, Space_Grotesk } from "next/font/google";

// Space Grotesk for the logo, menu and headlines of the public pages; Inter for body text and buttons.
export const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  variable: "--font-space-grotesk",
  display: "swap",
});

export const inter = Inter({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-inter",
  display: "swap",
});
