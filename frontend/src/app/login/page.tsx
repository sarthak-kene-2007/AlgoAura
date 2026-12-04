"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Eye,
  EyeOff,
  FileScan,
  GitFork,
  Info,
  Lock,
  Mail,
  Sparkles,
  User,
} from "lucide-react";
import { VyomLogo } from "@/components/brand/VyomLogo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { authenticateUser, saveUserSession } from "@/lib/workspaceClient";
import { cn } from "@/lib/utils";

type AuthMode = "login" | "signup";

const HIGHLIGHTS = [
  {
    icon: FileScan,
    title: "Handwritten Note Vault",
    desc: "Side-by-side OCR & Note Auditor catches contradictions and missing concepts.",
    accent: "bg-[#FF781F]/20 text-[#FFD5B5]",
  },
  {
    icon: GitFork,
    title: "Prerequisite Knowledge Graph",
    desc: "Visual mastery map highlighting gaps, developing topics, and mastered roots.",
    accent: "bg-[#168BEA]/20 text-[#B8E1FF]",
  },
  {
    icon: Sparkles,
    title: "Adaptive Quiz & Feynman",
    desc: "Voice or text teach-back paired with a Live Agent Reasoning Trace.",
    accent: "bg-[#36B978]/20 text-[#B9F0DA]",
  },
];

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<AuthMode>("login");
  const [name, setName] = useState<string>("");
  const [email, setEmail] = useState<string>("");
  const [password, setPassword] = useState<string>("");
  const [showPassword, setShowPassword] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !trimmedEmail.includes("@")) {
      setError("Please enter a valid email address.");
      return;
    }
    if (password.length < 4) {
      setError("Password must be at least 4 characters.");
      return;
    }
    if (mode === "signup" && !name.trim()) {
      setError("Please enter your full name.");
      return;
    }

    setLoading(true);
    try {
      await authenticateUser({
        mode,
        email: trimmedEmail,
        password,
        name: mode === "signup" ? name.trim() : undefined,
      });
      router.push("/");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to sign in right now. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleDemoContinue = () => {
    saveUserSession({
      user_id: "demo-student-01",
      name: "Demo Student",
      email: "student@vyom.ai",
      is_demo_session: true,
    });
    router.push("/");
  };

  return (
    <div className="flex min-h-screen w-full bg-[#FFF9F3] text-[#10152F]">
      {/* Left Brand Showcase Panel (Desktop) */}
      <aside className="relative hidden lg:flex lg:w-[46%] xl:w-[44%] flex-col justify-between overflow-hidden vyom-sidebar-gradient p-10 xl:p-12 text-white">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-24 h-80 w-80 rounded-full bg-[#813DE0]/25 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-24 -left-20 h-80 w-80 rounded-full bg-[#FF781F]/20 blur-3xl"
        />

        <div className="relative z-10">
          <VyomLogo variant="on-dark" size="lg" showTagline />

          <div className="mt-10 max-w-md space-y-3">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-xs font-semibold text-[#FFD5B5]">
              <Sparkles className="h-3.5 w-3.5 text-[#FF781F]" />
              Adaptive AI Learning Assistant
            </span>
            <h1 className="text-3xl xl:text-4xl font-extrabold leading-tight tracking-tight">
              Turn handwritten notes into{" "}
              <span className="bg-gradient-to-r from-[#FFD5B5] via-[#FF781F] to-[#168BEA] bg-clip-text text-transparent">
                verified mastery
              </span>
              .
            </h1>
            <p className="text-sm leading-relaxed text-white/70">
              Sign in to access your Note Vault, Prerequisite Knowledge Graph,
              and Feynman Adaptive Quiz Arena.
            </p>
          </div>
        </div>

        {/* Feature Highlights */}
        <div className="relative z-10 my-8 space-y-3.5">
          {HIGHLIGHTS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="flex items-start gap-3.5 rounded-2xl border border-white/12 bg-white/8 p-4 backdrop-blur-sm"
              >
                <div
                  className={cn(
                    "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl",
                    item.accent
                  )}
                >
                  <Icon className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-sm font-bold text-white">{item.title}</h2>
                  <p className="mt-0.5 text-xs leading-relaxed text-white/65">
                    {item.desc}
                  </p>
                </div>
              </div>
            );
          })}
        </div>

        <p className="relative z-10 text-xs text-white/45">
          VYOM AI • Think. Create. Achieve.
        </p>
      </aside>

      {/* Right Login Card Surface */}
      <main className="relative flex flex-1 flex-col items-center justify-center px-4 py-10 sm:px-8">
        {/* Pastel Ambient Accents */}
        <div
          aria-hidden="true"
          className="pointer-events-none fixed inset-0 -z-10 overflow-hidden"
        >
          <div className="absolute -top-20 right-12 h-72 w-72 rounded-full bg-[#F3EEFF] blur-3xl opacity-90" />
          <div className="absolute bottom-6 left-1/3 h-72 w-72 rounded-full bg-[#FFF3E8] blur-3xl opacity-90" />
        </div>

        <div className="w-full max-w-md space-y-6">
          {/* Mobile/Tablet Logo */}
          <div className="flex flex-col items-center text-center lg:hidden">
            <VyomLogo variant="on-light" size="lg" showTagline />
          </div>

          <Card className="overflow-hidden rounded-3xl border-[#E7DCFF] bg-white vyom-card-shadow">
            <div className="border-b border-[#F3EEFF] bg-gradient-to-r from-[#FFF3E8]/70 via-white to-[#F3EEFF]/70 px-6 py-5 sm:px-8">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-xl font-extrabold tracking-tight text-[#10152F]">
                  {mode === "login" ? "Welcome back" : "Create your account"}
                </h2>
                <Badge variant="purple">Student Portal</Badge>
              </div>
              <p className="mt-1 text-xs text-[#10152F]/65">
                {mode === "login"
                  ? "Sign in to open your VYOM AI learning workspace."
                  : "Join VYOM AI to audit notes and track concept mastery."}
              </p>

              {/* Sign In / Sign Up Switcher */}
              <div className="mt-4 grid grid-cols-2 rounded-2xl border border-[#E7DCFF] bg-[#FFF9F3] p-1">
                <button
                  type="button"
                  onClick={() => {
                    setMode("login");
                    setError(null);
                  }}
                  className={cn(
                    "rounded-xl py-2 text-xs font-bold transition-all cursor-pointer",
                    mode === "login"
                      ? "vyom-cta-gradient text-white shadow-sm"
                      : "text-[#10152F]/65 hover:text-[#5527C8]"
                  )}
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMode("signup");
                    setError(null);
                  }}
                  className={cn(
                    "rounded-xl py-2 text-xs font-bold transition-all cursor-pointer",
                    mode === "signup"
                      ? "vyom-cta-gradient text-white shadow-sm"
                      : "text-[#10152F]/65 hover:text-[#5527C8]"
                  )}
                >
                  Create Account
                </button>
              </div>
            </div>

            <CardContent className="p-6 sm:p-8">
              <form onSubmit={handleSubmit} className="space-y-4">
                {mode === "signup" && (
                  <div className="space-y-1.5">
                    <label
                      htmlFor="vyom-name"
                      className="text-xs font-bold text-[#10152F]/80"
                    >
                      Full Name
                    </label>
                    <div className="relative">
                      <User className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#5527C8]/65" />
                      <input
                        id="vyom-name"
                        type="text"
                        autoComplete="name"
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="Aarav Sharma"
                        className="h-11 w-full rounded-xl border border-[#E7DCFF] bg-[#FFF9F3]/60 pr-4 pl-10 text-sm text-[#10152F] placeholder:text-[#10152F]/40 focus:border-[#5527C8] focus:bg-white focus:outline-none focus:ring-4 focus:ring-[#813DE0]/15 transition-all"
                      />
                    </div>
                  </div>
                )}

                <div className="space-y-1.5">
                  <label
                    htmlFor="vyom-email"
                    className="text-xs font-bold text-[#10152F]/80"
                  >
                    Email Address
                  </label>
                  <div className="relative">
                    <Mail className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#5527C8]/65" />
                    <input
                      id="vyom-email"
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="student@university.edu"
                      className="h-11 w-full rounded-xl border border-[#E7DCFF] bg-[#FFF9F3]/60 pr-4 pl-10 text-sm text-[#10152F] placeholder:text-[#10152F]/40 focus:border-[#5527C8] focus:bg-white focus:outline-none focus:ring-4 focus:ring-[#813DE0]/15 transition-all"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="vyom-password"
                    className="text-xs font-bold text-[#10152F]/80"
                  >
                    Password
                  </label>
                  <div className="relative">
                    <Lock className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#5527C8]/65" />
                    <input
                      id="vyom-password"
                      type={showPassword ? "text" : "password"}
                      autoComplete={
                        mode === "login" ? "current-password" : "new-password"
                      }
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Enter your password"
                      className="h-11 w-full rounded-xl border border-[#E7DCFF] bg-[#FFF9F3]/60 pr-11 pl-10 text-sm text-[#10152F] placeholder:text-[#10152F]/40 focus:border-[#5527C8] focus:bg-white focus:outline-none focus:ring-4 focus:ring-[#813DE0]/15 transition-all"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((prev) => !prev)}
                      aria-label={
                        showPassword ? "Hide password" : "Show password"
                      }
                      className="absolute top-1/2 right-3 -translate-y-1/2 rounded-lg p-1 text-[#10152F]/50 hover:bg-[#F3EEFF] hover:text-[#5527C8] cursor-pointer"
                    >
                      {showPassword ? (
                        <EyeOff className="h-4 w-4" />
                      ) : (
                        <Eye className="h-4 w-4" />
                      )}
                    </button>
                  </div>
                </div>

                {error && (
                  <div
                    role="alert"
                    className="rounded-xl border border-[#EF5350]/40 bg-[#FEECEC] px-3.5 py-2.5 text-xs font-semibold text-[#C62828]"
                  >
                    {error}
                  </div>
                )}

                <Button
                  type="submit"
                  variant="vyom"
                  size="lg"
                  className="w-full mt-2"
                  disabled={loading}
                >
                  <span>
                    {loading
                      ? "Signing in..."
                      : mode === "login"
                      ? "Sign In to VYOM AI"
                      : "Create Account & Continue"}
                  </span>
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </form>

              <div className="my-5 flex items-center gap-3">
                <div className="h-px flex-1 bg-[#E7DCFF]" />
                <span className="text-[11px] font-bold uppercase tracking-wider text-[#10152F]/45">
                  or
                </span>
                <div className="h-px flex-1 bg-[#E7DCFF]" />
              </div>

              <Button
                type="button"
                variant="softOrange"
                size="lg"
                className="w-full"
                onClick={handleDemoContinue}
              >
                <Sparkles className="h-4 w-4 text-[#FF781F]" />
                Continue as Demo Student
              </Button>

              <div className="mt-4 flex items-start gap-2 rounded-xl border border-[#E7DCFF]/80 bg-[#F3EEFF]/50 px-3.5 py-2.5 text-[11px] leading-relaxed text-[#10152F]/65">
                <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5527C8]" />
                <span>
                  Calls backend auth endpoints when live and falls back cleanly
                  to a local Demo Session when running standalone.
                </span>
              </div>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
