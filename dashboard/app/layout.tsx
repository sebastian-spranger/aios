import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "AIOS Executive Dashboard",
  description: "Personal AI Operating System – Live Health, Token Ledger & Approval Stream",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body style={{ margin: 0, padding: 0, background: "#080d18", color: "#f1f5f9" }}>
        {children}
      </body>
    </html>
  );
}
