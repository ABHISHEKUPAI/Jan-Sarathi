import React, { useState } from "react";
import { X, Lock, Mail, User as UserIcon } from "lucide-react";
import { api } from "../api";
import type { User } from "../types/api";

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (user: User) => void;
}

export const AuthModal: React.FC<AuthModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
}) => {
  const [isRegister, setIsRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      if (isRegister) {
        await api.auth.register(email, password, fullName);
      }
      await api.auth.login(email, password);
      const user = await api.auth.getMe();
      onSuccess(user);
      onClose();
    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError("Authentication failed");
      }
    } finally {
      setLoading(false);
    }
  };

  const handleQuickDemoLogin = async () => {
    setError(null);
    setLoading(true);
    const demoEmail = "citizen@jansaarthi.in";
    const demoPass = "Citizen@Jaipur123";
    try {
      try {
        await api.auth.login(demoEmail, demoPass);
      } catch {
        await api.auth.register(demoEmail, demoPass, "Jaipur Citizen");
        await api.auth.login(demoEmail, demoPass);
      }
      const u = await api.auth.getMe();
      onSuccess(u);
      onClose();
    } catch {
      setError("Demo login failed. Please register a test account below.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-xs p-4">
      <div className="bg-[#12161f] rounded-lg shadow-2xl border border-zinc-800 w-full max-w-md overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Modal Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-zinc-800 bg-[#161b25]">
          <div>
            <h3 className="text-base font-semibold text-zinc-100">
              {isRegister ? "Create Citizen Account" : "Citizen Sign In"}
            </h3>
            <p className="text-xs text-zinc-400">
              Access your verified cases and grievances
            </p>
          </div>
          <button
            onClick={onClose}
            className="text-zinc-400 hover:text-zinc-100 p-1 rounded-md cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="p-3 text-xs bg-rose-950/50 border border-rose-800/60 text-rose-200 rounded-md">
              {error}
            </div>
          )}

          <button
            type="button"
            onClick={handleQuickDemoLogin}
            disabled={loading}
            className="w-full flex items-center justify-center space-x-2 bg-emerald-950/60 hover:bg-emerald-900/70 text-emerald-200 border border-emerald-800/60 text-xs font-semibold py-2.5 rounded-md transition-colors cursor-pointer"
          >
            <span>⚡ One-Click Citizen Demo Login</span>
          </button>

          <div className="flex items-center my-2">
            <div className="flex-1 border-t border-zinc-800" />
            <span className="px-2 text-[10px] text-zinc-400 uppercase font-medium">Or continue with credentials</span>
            <div className="flex-1 border-t border-zinc-800" />
          </div>

          {isRegister && (
            <div>
              <label className="block text-xs font-medium text-zinc-300 mb-1">
                Full Name
              </label>
              <div className="relative">
                <UserIcon className="w-4 h-4 text-zinc-500 absolute left-3 top-2.5" />
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g. Ramesh Kumar"
                  className="w-full pl-9 pr-3 py-2 text-sm bg-[#181e29] border border-zinc-700 text-zinc-100 placeholder:text-zinc-500 rounded-md focus:outline-hidden focus:ring-1 focus:ring-zinc-500 focus:border-zinc-500"
                />
              </div>
            </div>
          )}

          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1">
              Email Address
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-zinc-500 absolute left-3 top-2.5" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="citizen@example.com"
                className="w-full pl-9 pr-3 py-2 text-sm bg-[#181e29] border border-zinc-700 text-zinc-100 placeholder:text-zinc-500 rounded-md focus:outline-hidden focus:ring-1 focus:ring-zinc-500 focus:border-zinc-500"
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
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full pl-9 pr-3 py-2 text-sm bg-[#181e29] border border-zinc-700 text-zinc-100 placeholder:text-zinc-500 rounded-md focus:outline-hidden focus:ring-1 focus:ring-zinc-500 focus:border-zinc-500"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 bg-[#1d2432] hover:bg-[#263042] text-zinc-100 border border-zinc-700 font-medium text-sm rounded-md transition-colors disabled:opacity-50 cursor-pointer"
          >
            {loading ? "Processing..." : isRegister ? "Register Account" : "Sign In"}
          </button>

          <div className="text-center pt-2">
            <button
              type="button"
              onClick={() => {
                setIsRegister(!isRegister);
                setError(null);
              }}
              className="text-xs text-zinc-400 hover:text-zinc-100 font-medium underline underline-offset-2 cursor-pointer"
            >
              {isRegister
                ? "Already have an account? Sign in"
                : "Don't have an account? Register as a citizen"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
