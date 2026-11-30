import React, { useState } from "react";
import {
  Lock,
  Mail,
  User as UserIcon,
  ShieldCheck,
  Sparkles,
  ArrowRight,
  FileCheck,
  AlertCircle,
  Loader2,
} from "lucide-react";
import { api } from "../api";
import type { User } from "../types/api";

interface AuthViewProps {
  language: "en" | "hi";
  onSuccess: (user: User) => void;
  onOpenOfficialPortal?: () => void;
}

export const AuthView: React.FC<AuthViewProps> = ({
  language,
  onSuccess,
  onOpenOfficialPortal,
}) => {
  const [isRegister, setIsRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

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
    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError(
          language === "hi"
            ? "लॉगिन करने में त्रुटि हुई। कृपया अपनी जानकारी जांचें।"
            : "Authentication failed. Please verify your credentials."
        );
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
    } catch {
      setError(
        language === "hi"
          ? "डेमो लॉगिन विफल रहा। कृपया नीचे नया खाता बनाएं।"
          : "Demo login failed. Please register a test account below."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col items-center justify-center p-4 sm:p-6 lg:p-8 bg-[#0b0e14]">
      <div className="w-full max-w-4xl grid grid-cols-1 md:grid-cols-2 gap-8 items-center">
        {/* Left Column: Platform Branding & Value Pillars */}
        <div className="space-y-6 text-left">
          <div className="inline-flex items-center space-x-2 px-3 py-1 bg-emerald-950/50 border border-emerald-800/50 text-emerald-300 text-xs font-medium rounded-full">
            <Sparkles className="w-3.5 h-3.5 text-emerald-400/80" />
            <span>
              {language === "hi"
                ? "राजस्थान सरकार • जयपुर नगर निगम पायलट"
                : "Government of Rajasthan • Jaipur Pilot"}
            </span>
          </div>

          <div>
            <h1 className="text-2xl sm:text-3xl font-bold text-zinc-100 tracking-tight leading-tight">
              {language === "hi"
                ? "जन सारथी नागरिक पोर्टल"
                : "Jan Sarathi Citizen Portal"}
            </h1>
            <p className="mt-2 text-sm text-zinc-400 leading-relaxed">
              {language === "hi"
                ? "संवादात्मक AI द्वारा सीधे नगर निगम और लोक सेवा गारंटी अधिनियम 2011 से जुड़ें। बिना किसी फॉर्म या जटिलता के अपनी समस्या कहें और समाधान पाएं।"
                : "Universal citizen-to-government interaction platform. Describe any civic problem in natural Hindi or English, and let intelligent agents classify, route, and file complaints under statutory guarantees."}
            </p>
          </div>

          <div className="space-y-3 pt-2">
            <div className="flex items-start space-x-3 p-3.5 bg-[#12161f] border border-zinc-800/90 rounded-lg">
              <ShieldCheck className="w-5 h-5 text-emerald-400/80 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-xs font-semibold text-zinc-100">
                  {language === "hi"
                    ? "राजस्थान लोक सेवा गारंटी अधिनियम 2011"
                    : "Rajasthan Public Services Guarantee Act 2011"}
                </h4>
                <p className="text-[11px] text-zinc-400 mt-0.5">
                  {language === "hi"
                    ? "स्ट्रीट लाइट (3 दिन), कचरा (1 दिन), गड्ढे (7 दिन) की वैधानिक समय-सीमा व अपीलीय अधिकारी तय।"
                    : "Statutory resolution SLAs and designated appellate authorities for lighting, sanitation, and roads."}
                </p>
              </div>
            </div>

            <div className="flex items-start space-x-3 p-3.5 bg-[#12161f] border border-zinc-800/90 rounded-lg">
              <FileCheck className="w-5 h-5 text-zinc-300 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-xs font-semibold text-zinc-100">
                  {language === "hi"
                    ? "नागरिक सहमति एवं SHA-256 सुरक्षा"
                    : "Cryptographic SHA-256 Citizen Consent"}
                </h4>
                <p className="text-[11px] text-zinc-400 mt-0.5">
                  {language === "hi"
                    ? "आपकी अंतिम समीक्षा और सहमति के बिना कोई शिकायत दर्ज नहीं होती। पूर्ण पारदर्शिता।"
                    : "No complaint is ever dispatched without explicit human-in-the-loop citizen verification."}
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: Authentication Card */}
        <div className="w-full max-w-md mx-auto bg-[#12161f] rounded-xl shadow-2xl border border-zinc-800/90 overflow-hidden">
          {/* Card Header */}
          <div className="px-6 py-5 border-b border-zinc-800/80 bg-[#161b25]">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold text-zinc-100">
                  {isRegister
                    ? language === "hi"
                      ? "नया नागरिक खाता बनाएं"
                      : "Create Citizen Account"
                    : language === "hi"
                    ? "नागरिक लॉगिन"
                    : "Citizen Sign In"}
                </h3>
                <p className="text-xs text-zinc-400 mt-0.5">
                  {language === "hi"
                    ? "संवादात्मक शिकायत प्रणाली में प्रवेश करें"
                    : "Sign in to access your cases and chat assistance"}
                </p>
              </div>
              <div className="w-9 h-9 rounded-lg bg-[#1d2432] border border-zinc-700/80 text-zinc-100 flex items-center justify-center">
                <ShieldCheck className="w-5 h-5 text-emerald-400/85" />
              </div>
            </div>
          </div>

          {/* Form Content */}
          <div className="p-6 space-y-4">
            {error && (
              <div className="flex items-start space-x-2 p-3 text-xs bg-rose-950/50 border border-rose-800/60 text-rose-200 rounded-lg">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-rose-300" />
                <span>{error}</span>
              </div>
            )}

            {/* Quick Demo One-Click Login */}
            <button
              type="button"
              onClick={handleQuickDemoLogin}
              disabled={loading}
              className="w-full flex items-center justify-center space-x-2 bg-emerald-900/75 hover:bg-emerald-800/85 text-emerald-50 border border-emerald-700/70 text-xs font-semibold py-2.5 px-4 rounded-lg transition-colors cursor-pointer disabled:opacity-50"
            >
              {loading ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <>
                  <span>⚡</span>
                  <span>
                    {language === "hi"
                      ? "एक-क्लिक डेमो नागरिक लॉगिन"
                      : "One-Click Citizen Demo Login"}
                  </span>
                </>
              )}
            </button>

            <div className="flex items-center my-3">
              <div className="flex-1 border-t border-zinc-800" />
              <span className="px-3 text-[10px] text-zinc-400 uppercase font-semibold tracking-wider">
                {language === "hi" ? "या क्रेडेंशियल्स के साथ जारी रखें" : "Or with credentials"}
              </span>
              <div className="flex-1 border-t border-zinc-800" />
            </div>

            <form onSubmit={handleSubmit} className="space-y-3.5">
              {isRegister && (
                <div>
                  <label className="block text-xs font-medium text-zinc-300 mb-1">
                    {language === "hi" ? "पूरा नाम" : "Full Name"}
                  </label>
                  <div className="relative">
                    <UserIcon className="w-4 h-4 text-zinc-500 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder={language === "hi" ? "उदा. रमेश कुमार" : "e.g. Ramesh Kumar"}
                      className="w-full pl-9 pr-3 py-2 text-xs sm:text-sm border border-zinc-700 rounded-lg focus:outline-hidden focus:ring-1 focus:ring-zinc-500 focus:border-zinc-500 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-zinc-300 mb-1">
                  {language === "hi" ? "ईमेल पता" : "Email Address"}
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-zinc-500 absolute left-3 top-2.5" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="citizen@jansaarthi.in"
                    className="w-full pl-9 pr-3 py-2 text-xs sm:text-sm border border-zinc-700 rounded-lg focus:outline-hidden focus:ring-1 focus:ring-zinc-500 focus:border-zinc-500 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-300 mb-1">
                  {language === "hi" ? "पासवर्ड" : "Password"}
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
                    <span>
                      {isRegister
                        ? language === "hi"
                          ? "खाता पंजीकृत करें"
                          : "Register Account"
                        : language === "hi"
                        ? "लॉगिन करें"
                        : "Sign In"}
                    </span>
                    <ArrowRight className="w-4 h-4" />
                  </>
                )}
              </button>
            </form>

            <div className="text-center pt-2 border-t border-zinc-800/80 space-y-2">
              <button
                type="button"
                onClick={() => {
                  setIsRegister(!isRegister);
                  setError(null);
                }}
                className="text-xs text-zinc-400 hover:text-zinc-100 font-medium underline underline-offset-2 cursor-pointer block mx-auto"
              >
                {isRegister
                  ? language === "hi"
                    ? "पहले से खाता है? लॉगिन करें"
                    : "Already have an account? Sign in"
                  : language === "hi"
                  ? "खाता नहीं है? नागरिक के रूप में पंजीकरण करें"
                  : "Don't have an account? Register as a citizen"}
              </button>

              {onOpenOfficialPortal && (
                <button
                  type="button"
                  onClick={onOpenOfficialPortal}
                  className="text-[11px] text-amber-300/80 hover:text-amber-200 font-medium cursor-pointer block mx-auto"
                >
                  {language === "hi"
                    ? "सरकारी अधिकारी? प्राधिकरण पोर्टल में लॉगिन करें →"
                    : "Government Official? Sign in to Authority Console →"}
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
