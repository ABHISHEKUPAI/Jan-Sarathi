import React, { useState } from "react";
import { ShieldCheck, LogOut, Globe, Menu, Building2, Bell, CheckCheck, Zap } from "lucide-react";
import type { CitizenNotificationItem, User } from "../types/api";

interface NavbarProps {
  user: User | null;
  language: "en" | "hi";
  onLanguageChange: (lang: "en" | "hi") => void;
  onLogout: () => void;
  onOpenAuth: () => void;
  onToggleSidebar?: () => void;
  isAdminMode?: boolean;
  onSwitchPortal?: () => void;
  notifications?: CitizenNotificationItem[];
  unreadCount?: number;
  onNotificationClick?: (item: CitizenNotificationItem) => void;
  onMarkAllRead?: () => void;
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
  notifications = [],
  unreadCount = 0,
  onNotificationClick,
  onMarkAllRead,
}) => {
  const [notifOpen, setNotifOpen] = useState(false);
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
              {/* Citizen SLA Auto-Escalation Notification Bell */}
              {!isOfficialUser && (
                <div className="relative">
                  <button
                    type="button"
                    onClick={() => setNotifOpen((prev) => !prev)}
                    title="Auto-Escalation & SLA Alerts"
                    className="relative p-1.5 text-slate-500 hover:text-slate-900 hover:bg-slate-100 rounded-md transition-colors cursor-pointer"
                  >
                    <Bell className="w-4 h-4" />
                    {unreadCount > 0 && (
                      <span className="absolute -top-0.5 -right-0.5 min-w-[16px] h-4 px-1 rounded-full bg-rose-600 text-white text-[9px] font-bold flex items-center justify-center">
                        {unreadCount > 9 ? "9+" : unreadCount}
                      </span>
                    )}
                  </button>

                  {notifOpen && (
                    <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white border border-slate-200 rounded-lg shadow-xl z-50 overflow-hidden">
                      <div className="px-3.5 py-2.5 bg-slate-50 border-b border-slate-100 flex items-center justify-between">
                        <span className="text-xs font-bold text-slate-800">
                          SLA &amp; Escalation Alerts
                        </span>
                        {unreadCount > 0 && onMarkAllRead && (
                          <button
                            type="button"
                            onClick={() => onMarkAllRead()}
                            className="inline-flex items-center space-x-1 text-[11px] font-medium text-indigo-600 hover:text-indigo-800 cursor-pointer"
                          >
                            <CheckCheck className="w-3.5 h-3.5" />
                            <span>Mark all read</span>
                          </button>
                        )}
                      </div>
                      <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                        {notifications.length === 0 ? (
                          <div className="p-4 text-center text-xs text-slate-400">
                            No automated escalation alerts yet.
                          </div>
                        ) : (
                          notifications.map((n) => (
                            <button
                              key={n.id}
                              type="button"
                              onClick={() => {
                                setNotifOpen(false);
                                if (onNotificationClick) onNotificationClick(n);
                              }}
                              className={`w-full text-left p-3 hover:bg-slate-50 transition-colors cursor-pointer ${
                                !n.is_read ? "bg-rose-50/40" : ""
                              }`}
                            >
                              <div className="flex items-start space-x-2">
                                <Zap className="w-3.5 h-3.5 text-rose-600 shrink-0 mt-0.5" />
                                <div className="min-w-0 flex-1">
                                  <p className="text-xs font-semibold text-slate-900">
                                    {n.title}
                                  </p>
                                  <p className="text-[11px] text-slate-600 mt-0.5 line-clamp-2">
                                    {n.message}
                                  </p>
                                  <div className="flex items-center justify-between mt-1">
                                    {n.refiled_grievance_id && (
                                      <span className="text-[10px] font-mono font-semibold text-rose-700 bg-rose-50 px-1.5 py-0.5 rounded border border-rose-200">
                                        {n.refiled_grievance_id}
                                      </span>
                                    )}
                                    <span className="text-[10px] text-slate-400">
                                      {new Date(n.created_at).toLocaleDateString()}
                                    </span>
                                  </div>
                                </div>
                              </div>
                            </button>
                          ))
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )}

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
