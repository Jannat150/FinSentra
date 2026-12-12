"use client";
import { ShieldCheck } from "lucide-react";
import { useState } from "react";
import { call } from "@/lib/api";

export default function Login() {
  const [username, setUsername] = useState("analyst");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  return (
    <main className="grid min-h-screen place-items-center p-4">
      <form className="panel w-full max-w-sm space-y-4" onSubmit={async (e) => {
        e.preventDefault();
        try { await call("/login", "POST", { username, password }); location.href = "/"; }
        catch (err) { setError((err as Error).message.includes("429") ? "Too many attempts. Wait five minutes." : "Sign-in failed. Check the password and that the API is running."); }
      }}>
        <h1 className="flex items-center gap-2 text-xl font-bold tracking-wider"><ShieldCheck className="text-accent" />FINSENTRA</h1>
        <label className="block text-sm">Username<input autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} /></label>
        <label className="block text-sm">Password<input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
        {error && <p className="text-sm text-high">{error}</p>}
        <button className="btn primary w-full">Sign in</button>
        <p className="text-xs text-mute">Roles: admin, analyst, viewer. Passwords are set in the backend environment.</p>
      </form>
    </main>
  );
}
