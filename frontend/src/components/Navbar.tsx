import React from "react";
import { ShieldCheck, LogOut, Globe, Menu, Building2 } from "lucide-react";
import type { User } from "../types/api";

interface NavbarProps {
  user: User | null;
  language: "en" | "hi";
  onLanguageChange: (lang: "en" | "hi") => void;
  onLogout: () => void;
  onOpenAuth: () => void;
  onToggleSidebar?: () => void;
  isAdminMode?: boolean;
  onSwitchPortal?: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({
  user,
  language,
  onLanguageChange,
  onLogout,
  onOpenAuth,
  onToggleSidebar,
  isAdminMode = false,
  onSwitchPortal,
}) => {
  const isOfficialUser =
    user?.role === "official" || user?.role === "authority_admin";

  return (
    <header className="border-b border-slate-200 bg-white sticky top-0 z-30">
      <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 h-14 sm:h-16 flex items-center justify-between">
        {/* Left: Branding & Mobile Menu */}
        <div className="flex items-center space-x-2.5 sm:space-x-3">
          {user && !isOfficialUser && onToggleSidebar && (
            <button
              onClick={onToggleSidebar}
              className="md:hidden p-1.5 -ml-1 text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded-md transition-colors"
              title="Toggle Cases Drawer"
            >
              <Menu className="w-5 h-5" />
            </button>
          )}

          <div className="w-8 h-8 sm:w-9 sm:h-9 rounded-md bg-slate-900 flex items-center justify-center text-white shadow-2xs shrink-0">
            <ShieldCheck
              className={`w-4 h-4 sm:w-5 sm:h-5 ${
                isOfficialUser || isAdminMode ? "text-amber-400" : "text-emerald-400"
              }`}
            />
          </div>

          <div>
            <div className="flex items-center space-x-1.5">
              <span className="text-sm sm:text-base font-semibold tracking-tight text-slate-900">
                JanSaarthi
              </span>
              <span className="text-slate-300 font-light hidden sm:inline">|</span>
              <span className="text-xs sm:text-sm font-medium text-slate-600 hidden sm:inline">
                {isOfficialUser || isAdminMode ? "Authority Console" : "जनसारथी"}
              </span>
            </div>
            <p className="text-[10px] sm:text-[11px] text-slate-400 font-normal hidden xs:block">
              {isOfficialUser || isAdminMode
                ? "Jaipur Municipal Administration & Accountability"
                : "Jaipur Civic Assistance"}
            </p>
          </div>
        </div>

        {/* Right: Language, Portal Switch, User Profile / Auth */}
        <div className="flex items-center space-x-2 sm:space-x-3">
          {!user && onSwitchPortal && (
            <button
              type="button"
              onClick={onSwitchPortal}
              className="inline-flex items-center space-x-1.5 px-2.5 py-1.5 rounded-md border border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700 text-xs font-medium transition-colors cursor-pointer"
            >
              <Building2 className="w-3.5 h-3.5 text-slate-500" />
              <span>{isAdminMode ? "Citizen Portal" : "Official Portal"}</span>
            </button>
          )}

          {/* Language Selector (citizen mode) */}
          {!isOfficialUser && !isAdminMode && (
            <div className="flex items-center border border-slate-200 rounded-md bg-slate-50 px-1.5 sm:px-2 py-0.5 text-xs text-slate-700">
              <Globe className="w-3 h-3 mr-1 text-slate-400 hidden xs:inline" />
              <button
                onClick={() => onLanguageChange("en")}
                className={`px-1.5 py-0.5 rounded text-[11px] sm:text-xs transition-colors ${
                  language === "en"
                    ? "bg-white font-semibold text-slate-900 shadow-2xs"
                    : "text-slate-500 hover:text-slate-900"
                }`}
              >
                EN
              </button>
              <span className="text-slate-300 mx-0.5">/</span>
              <button
                onClick={() => onLanguageChange("hi")}
                className={`px-1.5 py-0.5 rounded text-[11px] sm:text-xs transition-colors ${
                  language === "hi"
                    ? "bg-white font-semibold text-slate-900 shadow-2xs"
                    : "text-slate-500 hover:text-slate-900"
                }`}
              >
                हिन्दी
              </button>
            </div>
          )}

          {user ? (
            <div className="flex items-center space-x-2 sm:space-x-3">
              <div className="text-right hidden sm:block">
                <div className="flex items-center justify-end space-x-1.5">
                  <p className="text-xs font-medium text-slate-800 leading-tight">
                    {user.full_name}
                  </p>
                  {user.role === "authority_admin" && (
                    <span className="px-1.5 py-0.5 text-[10px] font-bold bg-amber-100 text-amber-900 border border-amber-200 rounded">
                      Main Authority
                    </span>
                  )}
                  {user.role === "official" && (
                    <span className="px-1.5 py-0.5 text-[10px] font-bold bg-slate-100 text-slate-800 border border-slate-200 rounded">
                      Official
                    </span>
                  )}
                </div>
                {user.designation && (
                  <p className="text-[10px] text-slate-400 leading-tight">
                    {user.designation}
                  </p>
                )}
              </div>
              <button
                onClick={onLogout}
                title="Logout"
                className="p-1.5 text-slate-400 hover:text-slate-800 hover:bg-slate-100 rounded-md transition-colors cursor-pointer"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            !isAdminMode && (
              <button
                onClick={onOpenAuth}
                className="bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium px-3 py-1.5 rounded-md transition-colors shadow-2xs"
              >
                Sign In
              </button>
            )
          )}
        </div>
      </div>
    </header>
  );
};
