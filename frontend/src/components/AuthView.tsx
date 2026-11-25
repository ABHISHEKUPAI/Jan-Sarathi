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
    <div className="flex-1 flex flex-col items-center justify-center p-4 sm:p-6 lg:p-8 bg-slate-50">
      <div className="w-full max-w-4xl grid grid-cols-1 md:grid-cols-2 gap-8 items-center">
        {/* Left Column: Platform Branding & Value Pillars */}
        <div className="space-y-6 text-left">
          <div className="inline-flex items-center space-x-2 px-3 py-1 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold rounded-full shadow-2xs">
            <Sparkles className="w-3.5 h-3.5 text-emerald-600" />
            <span>
              {language === "hi"
                ? "राजस्थान सरकार • जयपुर नगर निगम पायलट"
                : "Government of Rajasthan • Jaipur Pilot"}
            </span>
          </div>

          <div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight leading-tight">
              {language === "hi"
                ? "जन सारथी नागरिक पोर्टल"
                : "Jan Sarathi Citizen Portal"}
            </h1>
            <p className="mt-2 text-sm text-slate-600 leading-relaxed">
              {language === "hi"
                ? "संवादात्मक AI द्वारा सीधे नगर निगम और लोक सेवा गारंटी अधिनियम 2011 से जुड़ें। बिना किसी फॉर्म या जटिलता के अपनी समस्या कहें और समाधान पाएं।"
                : "Universal citizen-to-government interaction platform. Describe any civic problem in natural Hindi or English, and let intelligent agents classify, route, and file complaints under statutory guarantees."}
            </p>
          </div>

          <div className="space-y-3 pt-2">
            <div className="flex items-start space-x-3 p-3 bg-white border border-slate-200 rounded-lg shadow-2xs">
              <ShieldCheck className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-xs font-bold text-slate-800">
                  {language === "hi"
                    ? "राजस्थान लोक सेवा गारंटी अधिनियम 2011"
                    : "Rajasthan Public Services Guarantee Act 2011"}
                </h4>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  {language === "hi"
                    ? "स्ट्रीट लाइट (3 दिन), कचरा (1 दिन), गड्ढे (7 दिन) की वैधानिक समय-सीमा व अपीलीय अधिकारी तय।"
                    : "Statutory resolution SLAs and designated appellate authorities for lighting, sanitation, and roads."}
                </p>
              </div>
            </div>

            <div className="flex items-start space-x-3 p-3 bg-white border border-slate-200 rounded-lg shadow-2xs">
              <FileCheck className="w-5 h-5 text-indigo-600 shrink-0 mt-0.5" />
              <div>
                <h4 className="text-xs font-bold text-slate-800">
                  {language === "hi"
                    ? "नागरिक सहमति एवं SHA-256 सुरक्षा"
                    : "Cryptographic SHA-256 Citizen Consent"}
                </h4>
                <p className="text-[11px] text-slate-500 mt-0.5">
                  {language === "hi"
                    ? "आपकी अंतिम समीक्षा और सहमति के बिना कोई शिकायत दर्ज नहीं होती। पूर्ण पारदर्शिता।"
                    : "No complaint is ever dispatched without explicit human-in-the-loop citizen verification."}
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: Authentication Card */}
        <div className="w-full max-w-md mx-auto bg-white rounded-xl shadow-md border border-slate-200 overflow-hidden">
          {/* Card Header */}
          <div className="px-6 py-5 border-b border-slate-100 bg-slate-50/70">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  {isRegister
                    ? language === "hi"
                      ? "नया नागरिक खाता बनाएं"
                      : "Create Citizen Account"
                    : language === "hi"
                    ? "नागरिक लॉगिन"
                    : "Citizen Sign In"}
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  {language === "hi"
                    ? "संवादात्मक शिकायत प्रणाली में प्रवेश करें"
                    : "Sign in to access your cases and chat assistance"}
                </p>
              </div>
              <div className="w-9 h-9 rounded-lg bg-slate-900 text-white flex items-center justify-center shadow-2xs">
                <ShieldCheck className="w-5 h-5 text-emerald-400" />
              </div>
            </div>
          </div>

          {/* Form Content */}
          <div className="p-6 space-y-4">
            {error && (
              <div className="flex items-start space-x-2 p-3 text-xs bg-rose-50 border border-rose-200 text-rose-700 rounded-lg">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            {/* Quick Demo One-Click Login */}
            <button
              type="button"
              onClick={handleQuickDemoLogin}
              disabled={loading}
              className="w-full flex items-center justify-center space-x-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold py-2.5 px-4 rounded-lg shadow-2xs transition-colors cursor-pointer disabled:opacity-50"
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
              <div className="flex-1 border-t border-slate-200" />
              <span className="px-3 text-[10px] text-slate-400 uppercase font-semibold tracking-wider">
                {language === "hi" ? "या क्रेडेंशियल्स के साथ जारी रखें" : "Or with credentials"}
              </span>
              <div className="flex-1 border-t border-slate-200" />
            </div>

            <form onSubmit={handleSubmit} className="space-y-3.5">
              {isRegister && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    {language === "hi" ? "पूरा नाम" : "Full Name"}
                  </label>
                  <div className="relative">
                    <UserIcon className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder={language === "hi" ? "उदा. रमेश कुमार" : "e.g. Ramesh Kumar"}
                      className="w-full pl-9 pr-3 py-2 text-xs sm:text-sm border border-slate-300 rounded-lg focus:outline-hidden focus:ring-1 focus:ring-slate-900 focus:border-slate-900 bg-white"
                    />
                  </div>
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {language === "hi" ? "ईमेल पता" : "Email Address"}
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="citizen@jansaarthi.in"
                    className="w-full pl-9 pr-3 py-2 text-xs sm:text-sm border border-slate-300 rounded-lg focus:outline-hidden focus:ring-1 focus:ring-slate-900 focus:border-slate-900 bg-white"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  {language === "hi" ? "पासवर्ड" : "Password"}
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-9 pr-3 py-2 text-xs sm:text-sm border border-slate-300 rounded-lg focus:outline-hidden focus:ring-1 focus:ring-slate-900 focus:border-slate-900 bg-white"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full flex items-center justify-center space-x-2 py-2.5 px-4 bg-slate-900 hover:bg-slate-800 text-white font-medium text-xs sm:text-sm rounded-lg transition-colors disabled:opacity-50 shadow-xs cursor-pointer"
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

            <div className="text-center pt-2 border-t border-slate-100 space-y-2">
              <button
                type="button"
                onClick={() => {
                  setIsRegister(!isRegister);
                  setError(null);
                }}
                className="text-xs text-slate-600 hover:text-slate-900 font-medium underline underline-offset-2 cursor-pointer block mx-auto"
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
                  className="text-[11px] text-amber-800 hover:text-amber-950 font-semibold cursor-pointer block mx-auto"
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
