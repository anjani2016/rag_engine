import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "rag_engine — Project RAG Workspace",
  description:
    "Local RAG pilot: select a project, ask questions, and analyze vendor quotations, datasheets, and reports.",
};

/**
 * Root layout for the showcase UI.
 */
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Serif:wght@500;600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body>{children}</body>
    </html>
  );
}
