import React from "react";
import { ShieldCheck, LogOut, Globe } from "lucide-react";
import type { User } from "../types/api";

interface NavbarProps {
  user: User | null;
  language: "en" | "hi";
  onLanguageChange: (lang: "en" | "hi") => void;
  onLogout: () => void;
  onOpenAuth: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({
  user,
  language,
  onLanguageChange,
  onLogout,
  onOpenAuth,
}) => {
  return (
    <header className="border-b border-slate-200 bg-white sticky top-0 z-30">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Left: Branding */}
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded bg-slate-900 flex items-center justify-center text-white font-bold shadow-sm">
            <ShieldCheck className="w-6 h-6 text-emerald-400" />
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <span className="text-xl font-bold tracking-tight text-slate-900">
                JanSaarthi
              </span>
              <span className="text-slate-400 font-light">|</span>
              <span className="text-base font-semibold text-slate-700">
                जनसारथी
              </span>
            </div>
            <p className="text-xs text-slate-500 font-medium">
              Citizen Assistance & Grievance Redressal Platform
            </p>
          </div>
        </div>

        {/* Right: Language, User Profile / Auth */}
        <div className="flex items-center space-x-4">
          {/* Language Selector */}
          <div className="flex items-center border border-slate-200 rounded-md bg-slate-50 px-2 py-1 text-xs font-medium text-slate-700">
            <Globe className="w-3.5 h-3.5 mr-1.5 text-slate-500" />
            <button
              onClick={() => onLanguageChange("en")}
              className={`px-1.5 py-0.5 rounded ${
                language === "en"
                  ? "bg-white font-semibold shadow-xs text-slate-900"
                  : "text-slate-500 hover:text-slate-900"
              }`}
            >
              English
            </button>
            <span className="text-slate-300 mx-1">|</span>
            <button
              onClick={() => onLanguageChange("hi")}
              className={`px-1.5 py-0.5 rounded ${
                language === "hi"
                  ? "bg-white font-semibold shadow-xs text-slate-900"
                  : "text-slate-500 hover:text-slate-900"
              }`}
            >
              हिंदी
            </button>
          </div>

          {user ? (
            <div className="flex items-center space-x-3">
              <div className="text-right hidden sm:block">
                <p className="text-xs font-semibold text-slate-900 leading-tight">
                  {user.full_name}
                </p>
                <p className="text-[11px] text-slate-500">{user.email}</p>
              </div>
              <button
                onClick={onLogout}
                title="Logout"
                className="p-1.5 text-slate-500 hover:text-rose-600 hover:bg-slate-100 rounded-md transition-colors"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <button
              onClick={onOpenAuth}
              className="bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium px-3.5 py-2 rounded-md transition-colors shadow-xs"
            >
              Sign In / Register
            </button>
          )}
        </div>
      </div>
    </header>
  );
};
