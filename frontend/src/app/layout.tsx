import type { Metadata } from "next";
import { inter, spaceGrotesk } from "@/lib/fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "FedUp: Centralized Federated Learning Framework",
    template: "%s | FedUp",
  },
  description:
    "A cross-silo federated learning framework with conformance checking, fault tolerance and observability. COMP 491 capstone by Team FedUp, Koç University.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${spaceGrotesk.variable} ${inter.variable} h-full`}>
      <body className="flex min-h-full flex-col">{children}</body>
    </html>
  );
}
