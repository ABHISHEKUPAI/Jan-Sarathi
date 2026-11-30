import React, { useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Building2,
  Loader2,
  Lock,
  Mail,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { api } from "../../api";
import type { User } from "../../types/api";

interface AdminAuthViewProps {
  onSuccess: (user: User) => void;
  onSwitchToCitizen: () => void;
}

export const AdminAuthView: React.FC<AdminAuthViewProps> = ({
  onSuccess,
  onSwitchToCitizen,
}) => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const performLogin = async (loginEmail: string, loginPassword: string) => {
    setError(null);
    setLoading(true);
    try {
      await api.admin.login(loginEmail, loginPassword);
      const userData = await api.auth.getMe();
      onSuccess(userData);
    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Official authentication failed. Verify your government credentials.");
      }
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await performLogin(email, password);
  };

  return (
    <div className="flex-1 flex flex-col items-center justify-center p-4 sm:p-6 lg:p-8 bg-[#0b0e14] text-zinc-100">
      <div className="w-full max-w-4xl grid grid-cols-1 md:grid-cols-2 gap-8 items-center">
        {/* Left: Authority Mandate */}
        <div className="space-y-6 text-left">
          <button
            type="button"
            onClick={onSwitchToCitizen}
            className="inline-flex items-center space-x-1.5 text-xs text-zinc-400 hover:text-zinc-100 transition-colors cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to Citizen Portal</span>
          </button>

          <div className="inline-flex items-center space-x-2 px-3 py-1 bg-amber-950/50 border border-amber-800/50 text-amber-200 text-xs font-medium rounded-full">
            <Building2 className="w-3.5 h-3.5 text-amber-300/85" />
            <span>Jaipur Municipal Corporation • Command Console</span>
          </div>

          <div>
            <h1 className="text-2xl sm:text-3xl font-bold text-zinc-100 tracking-tight leading-tight">
              Government Official &amp; Authority Portal
            </h1>
            <p className="mt-2 text-sm text-zinc-400 leading-relaxed">
              Resolve citizen grievances in respective area priority order, enforce Rajasthan Public
              Services Guarantee Act 2011 timelines, and monitor official responsiveness across
              departments.
            </p>
          </div>

          <div className="space-y-3 pt-1">
            <div className="flex items-start space-x-3 p-3.5 bg-[#12161f] border border-zinc-800/90 rounded-lg">
              <ShieldCheck className="w-5 h-5 text-emerald-400/80 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-xs font-semibold text-zinc-100">
                  Respective Area Priority Dispatch
                </h4>
                <p className="text-[11px] text-zinc-400 mt-0.5">
                  Zones &amp; wards automatically ranked by SLA breach risk, 181 escalations, verified
                  photo evidence, and chronic repeat clusters.
                </p>
              </div>
            </div>

            <div className="flex items-start space-x-3 p-3.5 bg-[#12161f] border border-zinc-800/90 rounded-lg">
              <ShieldAlert className="w-5 h-5 text-rose-400/80 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-xs font-semibold text-zinc-100">
                  Official Inaction &amp; Repeat-Complaint Watchlist
                </h4>
                <p className="text-[11px] text-zinc-400 mt-0.5">
                  Tracks officials failing to take action despite repeated complaints, enabling
                  show-cause notices and instant reassignment.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Right: Sign In Card */}
        <div className="w-full max-w-md mx-auto bg-[#12161f] text-zinc-100 rounded-xl shadow-2xl border border-zinc-800/90 overflow-hidden">
          <div className="px-6 py-5 border-b border-zinc-800/80 bg-[#161b25]">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold text-zinc-100">
                  Official Authority Sign In
                </h3>
                <p className="text-xs text-zinc-400 mt-0.5">
                  Restricted to verified municipal &amp; supervisory officers
                </p>
              </div>
              <div className="w-9 h-9 rounded-lg bg-[#1d2432] border border-zinc-700/80 text-zinc-100 flex items-center justify-center">
                <ShieldCheck className="w-5 h-5 text-amber-300/85" />
              </div>
            </div>
          </div>

          <div className="p-6 space-y-4">
            {error && (
              <div className="flex items-start space-x-2 p-3 text-xs bg-rose-950/50 border border-rose-800/60 text-rose-200 rounded-lg">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            {/* Quick Demo Credentials for Evaluation */}
            <div className="space-y-2">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-zinc-400">
                Pilot Demo Logins
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                <button
                  type="button"
                  disabled={loading}
                  onClick={() =>
                    performLogin("commissioner@jaipurmc.gov.in", "Commissioner@JMC2026")
                  }
                  className="text-left p-2.5 rounded-lg border border-amber-800/50 bg-amber-950/35 hover:bg-amber-950/55 transition-colors cursor-pointer disabled:opacity-50"
                >
                  <span className="block text-[11px] font-semibold text-amber-200">
                    Main Authority
                  </span>
                  <span className="block text-[10px] text-amber-300/75">
                    Municipal Commissioner
                  </span>
                </button>
                <button
                  type="button"
                  disabled={loading}
                  onClick={() =>
                    performLogin("je.lighting.mansarovar@jaipurmc.gov.in", "Official@JMC2026")
                  }
                  className="text-left p-2.5 rounded-lg border border-zinc-800 bg-[#181e29] hover:bg-zinc-800 transition-colors cursor-pointer disabled:opacity-50"
                >
                  <span className="block text-[11px] font-semibold text-zinc-100">
                    Zone Official
                  </span>
                  <span className="block text-[10px] text-zinc-400">
                    JE Lighting (Mansarovar)
                  </span>
                </button>
              </div>
            </div>

            <div className="flex items-center my-2">
              <div className="flex-1 border-t border-zinc-800" />
              <span className="px-3 text-[10px] text-zinc-400 uppercase font-semibold tracking-wider">
                Official Credentials
              </span>
              <div className="flex-1 border-t border-zinc-800" />
            </div>

            <form onSubmit={handleSubmit} className="space-y-3.5">
              <div>
                <label className="block text-xs font-medium text-zinc-300 mb-1">
                  Government Email
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-zinc-500 absolute left-3 top-2.5" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="officer@jaipurmc.gov.in"
                    className="w-full pl-9 pr-3 py-2 text-xs sm:text-sm border border-zinc-700 rounded-lg focus:outline-hidden focus:ring-1 focus:ring-zinc-500 focus:border-zinc-500 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-300 mb-1">
                  Password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-zinc-500 absolute left-3 top-2.5" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-9 pr-3 py-2 text-xs sm:text-sm border border-zinc-700 rounded-lg focus:outline-hidden focus:ring-1 focus:ring-zinc-500 focus:border-zinc-500 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full flex items-center justify-center space-x-2 py-2.5 px-4 bg-[#1d2432] hover:bg-[#263042] text-zinc-100 border border-zinc-700 font-medium text-xs sm:text-sm rounded-lg transition-colors disabled:opacity-50 cursor-pointer"
              >
                {loading ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <>
                    <span>Sign In to Command Console</span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </form>

            <p className="text-[11px] text-zinc-400 text-center pt-2 border-t border-zinc-800/80">
              Official accounts are provisioned exclusively by the Main Authority administrator.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
