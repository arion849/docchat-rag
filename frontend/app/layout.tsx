import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DocChat — answers you can check",
  description:
    "Upload a document and ask it questions. Every answer shows the exact passages it was built from.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full">
      <body className="h-full bg-paper font-sans text-ink antialiased">
        {children}
      </body>
    </html>
  );
}
