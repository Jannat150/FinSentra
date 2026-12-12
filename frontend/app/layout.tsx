import "@xyflow/react/dist/style.css";
import "./globals.css";
import Shell from "@/components/Shell";

export const metadata = { title: "FinSentra: UPI fraud intelligence", description: "Real-time UPI fraud scoring, network analysis and case management" };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body><Shell>{children}</Shell></body>
    </html>
  );
}
