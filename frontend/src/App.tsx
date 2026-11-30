import { useState, useEffect } from "react";
import { Navbar } from "./components/Navbar";
import { CaseSidebar } from "./components/CaseSidebar";
import { CaseWorkspace } from "./components/CaseWorkspace";
import { TrackingView } from "./components/TrackingView";
import { AuthModal } from "./components/AuthModal";
import { AuthView } from "./components/AuthView";
import { AdminAuthView } from "./components/admin/AdminAuthView";
import { AdminDashboard } from "./components/admin/AdminDashboard";
import { SharedIssueView } from "./components/SharedIssueView";
import { api } from "./api";
import type {
  Case,
  CitizenNotificationItem,
  User,
  GrievanceTrackingResponse,
} from "./types/api";
import { ShieldCheck, Loader2 } from "lucide-react";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [isCheckingAuth, setIsCheckingAuth] = useState(true);
  const [language, setLanguage] = useState<"en" | "hi">("en");
  const [cases, setCases] = useState<Case[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [isAuthOpen, setIsAuthOpen] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isAdminRoute, setIsAdminRoute] = useState<boolean>(() =>
    window.location.pathname.startsWith("/admin")
  );
  const [sharedIssueToken, setSharedIssueToken] = useState<string | null>(() =>
    new URLSearchParams(window.location.search).get("issue")
  );

  // Tracking View State
  const [trackingData, setTrackingData] = useState<GrievanceTrackingResponse | null>(null);
  const [notifications, setNotifications] = useState<CitizenNotificationItem[]>([]);
  const [unreadNotifications, setUnreadNotifications] = useState(0);

  const navigatePortal = (mode: "citizen" | "admin") => {
    const targetPath = mode === "admin" ? "/admin" : "/";
    if (window.location.pathname !== targetPath) {
      window.history.pushState({}, "", targetPath);
    }
    setIsAdminRoute(mode === "admin");
  };

  useEffect(() => {
    const onPopState = () => {
      setIsAdminRoute(window.location.pathname.startsWith("/admin"));
    };
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const handleAuthenticatedUser = (userData: User) => {
    setUser(userData);
    const isOff = userData.role === "official" || userData.role === "authority_admin";
    if (isOff) {
      navigatePortal("admin");
    } else {
      navigatePortal("citizen");
      loadCases();
      loadNotifications();
    }
  };

  // Check login on initial load
  useEffect(() => {
    const token = localStorage.getItem("jansaarthi_token");
    if (token) {
      api.auth
        .getMe()
        .then((userData) => {
          setUser(userData);
          if (userData.role === "official" || userData.role === "authority_admin") {
            if (!window.location.pathname.startsWith("/admin")) {
              window.history.replaceState({}, "", "/admin");
              setIsAdminRoute(true);
            }
          } else {
            loadCases();
            loadNotifications();
          }
        })
        .catch(() => {
          api.auth.logout();
          setUser(null);
        })
        .finally(() => {
          setIsCheckingAuth(false);
        });
    } else {
      setIsCheckingAuth(false);
    }
  }, []);

  const loadCases = async () => {
    try {
      const caseList = await api.cases.list();
      setCases(caseList);
    } catch (err) {
      console.error("Failed to load cases", err);
    }
  };

  const loadNotifications = async () => {
    try {
      const resp = await api.notifications.list();
      setNotifications(resp.items);
      setUnreadNotifications(resp.unread_count);
    } catch (err) {
      console.error("Failed to load notifications", err);
    }
  };

  const handleNotificationClick = async (item: CitizenNotificationItem) => {
    if (!item.is_read) {
      try {
        await api.notifications.markRead(item.id);
        setNotifications((prev) =>
          prev.map((n) => (n.id === item.id ? { ...n, is_read: true } : n))
        );
        setUnreadNotifications((prev) => Math.max(0, prev - 1));
      } catch (err) {
        console.error("Failed to mark notification read", err);
      }
    }
    setSelectedCaseId(item.case_id);
    await handleOpenTracking(item.complaint_id);
  };

  const handleMarkAllRead = async () => {
    try {
      await api.notifications.markAllRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadNotifications(0);
    } catch (err) {
      console.error("Failed to mark all notifications read", err);
    }
  };

  const handleLogout = () => {
    api.auth.logout();
    setUser(null);
    setCases([]);
    setSelectedCaseId(null);
    setTrackingData(null);
    setNotifications([]);
    setUnreadNotifications(0);
    setIsMobileSidebarOpen(false);
  };

  const handleCaseCreated = (newCase: Case) => {
    setCases((prev) => [newCase, ...prev.filter((c) => c.id !== newCase.id)]);
    setSelectedCaseId(newCase.id);
  };

  const handleNewChat = () => {
    setSelectedCaseId(null);
    setTrackingData(null);
    setIsMobileSidebarOpen(false);
  };

  const handleOpenTracking = async (complaintId: string) => {
    try {
      const tracking = await api.complaints.track(complaintId);
      setTrackingData(tracking);
    } catch (err) {
      console.error("Failed to load tracking data", err);
    }
  };

  const handleRemindComplaint = async (reason: string) => {
    if (!trackingData) return;
    await api.complaints.remind(trackingData.complaint_id, reason);
    const updated = await api.complaints.track(trackingData.complaint_id);
    setTrackingData(updated);
  };

  const handleConfirmResolved = async () => {
    if (!trackingData) return;
    const updated = await api.complaints.confirmResolved(trackingData.complaint_id);
    setTrackingData(updated);
    await loadCases();
  };

  const handleDeleteCase = async (caseId: string) => {
    await api.cases.delete(caseId);
    setCases((prev) => prev.filter((c) => c.id !== caseId));
    if (selectedCaseId === caseId) {
      setSelectedCaseId(null);
      setTrackingData(null);
    }
  };

  const currentCase = cases.find((c) => c.id === selectedCaseId) || null;
  const isOfficialUser =
    user?.role === "official" || user?.role === "authority_admin";

  if (isCheckingAuth) {
    return (
      <div className="min-h-screen bg-[#0b0e14] flex flex-col items-center justify-center font-['Inter',sans-serif]">
        <div className="flex flex-col items-center space-y-3">
          <div className="w-10 h-10 rounded-xl bg-[#141923] border border-zinc-800 flex items-center justify-center text-zinc-100 shadow-sm">
            <ShieldCheck className="w-6 h-6 text-emerald-400/80" />
          </div>
          <div className="flex items-center space-x-2 text-zinc-400 text-xs font-medium">
            <Loader2 className="w-4 h-4 animate-spin text-zinc-300" />
            <span>Connecting to Jan Sarathi...</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#0b0e14] text-zinc-100 flex flex-col font-['Inter',sans-serif]">
      <Navbar
        user={user}
        language={language}
        onLanguageChange={setLanguage}
        onLogout={handleLogout}
        onOpenAuth={() => setIsAuthOpen(true)}
        onToggleSidebar={() => setIsMobileSidebarOpen((prev) => !prev)}
        isAdminMode={isAdminRoute || isOfficialUser}
        onSwitchPortal={() =>
          navigatePortal(isAdminRoute ? "citizen" : "admin")
        }
        notifications={notifications}
        unreadCount={unreadNotifications}
        onNotificationClick={handleNotificationClick}
        onMarkAllRead={handleMarkAllRead}
      />

      {sharedIssueToken ? (
        <SharedIssueView
          shareToken={sharedIssueToken}
          user={user}
          language={language}
          onRequireAuth={() => setIsAuthOpen(true)}
          onBackToHome={() => {
            setSharedIssueToken(null);
            window.history.pushState({}, "", "/");
          }}
        />
      ) : !user ? (
        isAdminRoute ? (
          <AdminAuthView
            onSuccess={handleAuthenticatedUser}
            onSwitchToCitizen={() => navigatePortal("citizen")}
          />
        ) : (
          <AuthView
            language={language}
            onSuccess={handleAuthenticatedUser}
            onOpenOfficialPortal={() => navigatePortal("admin")}
          />
        )
      ) : isOfficialUser ? (
        <AdminDashboard user={user} />
      ) : (
        <main className="flex-1 flex overflow-hidden relative">
          {/* Desktop Persistent Sidebar */}
          <div className="hidden md:flex shrink-0">
            <CaseSidebar
              cases={cases}
              selectedCaseId={selectedCaseId}
              onSelectCase={(id) => {
                setSelectedCaseId(id);
                setTrackingData(null);
              }}
              onNewCase={handleNewChat}
              onDeleteCase={handleDeleteCase}
            />
          </div>

          {/* Mobile Slide-Over Drawer */}
          {isMobileSidebarOpen && (
            <div className="fixed inset-0 z-40 flex md:hidden">
              <div
                className="fixed inset-0 bg-slate-900/40 backdrop-blur-2xs transition-opacity"
                onClick={() => setIsMobileSidebarOpen(false)}
              />
              <div className="relative w-80 max-w-[80vw] bg-[#11151e] border-r border-zinc-800 h-full z-50 shadow-2xl flex flex-col">
                <CaseSidebar
                  cases={cases}
                  selectedCaseId={selectedCaseId}
                  onSelectCase={(id) => {
                    setSelectedCaseId(id);
                    setTrackingData(null);
                    setIsMobileSidebarOpen(false);
                  }}
                  onNewCase={handleNewChat}
                  onDeleteCase={handleDeleteCase}
                  onCloseMobile={() => setIsMobileSidebarOpen(false)}
                />
              </div>
            </div>
          )}

          {/* Workspace or Tracking View */}
          {trackingData ? (
            <TrackingView
              trackingData={trackingData}
              onBack={() => setTrackingData(null)}
              onRemind={handleRemindComplaint}
              onConfirmResolved={handleConfirmResolved}
              onDeleteChat={
                selectedCaseId
                  ? () => handleDeleteCase(selectedCaseId)
                  : undefined
              }
            />
          ) : (
            <CaseWorkspace
              currentCase={currentCase}
              language={language}
              onOpenTracking={handleOpenTracking}
              onToggleSidebar={() => setIsMobileSidebarOpen((prev) => !prev)}
              onCaseCreated={handleCaseCreated}
              onDeleteCase={handleDeleteCase}
            />
          )}
        </main>
      )}

      {/* Auth Modal for re-authenticating if needed */}
      <AuthModal
        isOpen={isAuthOpen}
        onClose={() => setIsAuthOpen(false)}
        onSuccess={handleAuthenticatedUser}
      />
    </div>
  );
}

export default App;
