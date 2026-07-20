import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LLM EVAL.STUDIO | Automated LLM Evaluation Platform",
  description: "Automated Quality System & RAG Debugger Engine.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="fr">
      <body className="bg-[#FAFAFA] text-black min-h-screen antialiased selection:bg-black selection:text-white">
        {children}
      </body>
    </html>
  );
}
