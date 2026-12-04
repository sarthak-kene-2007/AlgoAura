import type { Metadata } from "next";
import { WorkspaceProvider } from "@/context/WorkspaceContext";
import "./globals.css";

export const metadata: Metadata = {
  title: "VYOM AI — Adaptive AI Learning Assistant",
  description:
    "Think. Create. Achieve. Split-Screen OCR Note Vault, Interactive Prerequisite Knowledge Graph, and Adaptive Quiz Arena.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full bg-[#FFF9F3] text-[#10152F] font-sans selection:bg-[#E7DCFF] selection:text-[#10152F]">
        <WorkspaceProvider>{children}</WorkspaceProvider>
      </body>
    </html>
  );
}
