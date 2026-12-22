import Link from "next/link";
import { AuthProvider } from "@/lib/auth";

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <head>
        <link rel="manifest" href="/manifest.json" />
      </head>
      <body>
        <AuthProvider>
          <nav style={{ display: "flex", gap: 12, padding: 12, borderBottom: "1px solid #ddd" }}>
            <Link href="/">Dashboard</Link>
            <Link href="/contacts">Contacts</Link>
            <Link href="/sms">SMS</Link>
            <Link href="/whatsapp">WhatsApp</Link>
            <Link href="/compliance">Compliance</Link>
            <Link href="/audit">Audit</Link>
            <Link href="/ai/sentiment">Sentiment</Link>
            <Link href="/login">Login</Link>
          </nav>
          <main style={{ padding: 16 }}>{children}</main>
        </AuthProvider>
      </body>
    </html>
  );
}
