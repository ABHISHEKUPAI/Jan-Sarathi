import { useState, useEffect } from "react";
import { Navbar } from "./components/Navbar";
import { CaseSidebar } from "./components/CaseSidebar";
import { CaseWorkspace } from "./components/CaseWorkspace";
import { TrackingView } from "./components/TrackingView";
import { AuthModal } from "./components/AuthModal";
import { AuthView } from "./components/AuthView";
import { api } from "./api";
import type { Case, User, GrievanceTrackingResponse } from "./types/api";
import { ShieldCheck, Loader2 } from "lucide-react";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [isCheckingAuth, setIsCheckingAuth] = useState(true);
  const [language, setLanguage] = useState<"en" | "hi">("en");
  const [cases, setCases] = useState<Case[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [isAuthOpen, setIsAuthOpen] = useState(false);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  // Tracking View State
  const [trackingData, setTrackingData] = useState<GrievanceTrackingResponse | null>(null);

  // Check login on initial load
  useEffect(() => {
    const token = localStorage.getItem("jansaarthi_token");
    if (token) {
      api.auth
        .getMe()
        .then((userData) => {
          setUser(userData);
          loadCases();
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

  const handleLogout = () => {
    api.auth.logout();
    setUser(null);
    setCases([]);
    setSelectedCaseId(null);
    setTrackingData(null);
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

  const currentCase = cases.find((c) => c.id === selectedCaseId) || null;

  if (isCheckingAuth) {
    return (
      <div className="min-h-screen bg-slate-50 flex flex-col items-center justify-center font-['Inter',sans-serif]">
        <div className="flex flex-col items-center space-y-3">
          <div className="w-10 h-10 rounded-xl bg-slate-900 flex items-center justify-center text-white shadow-sm">
            <ShieldCheck className="w-6 h-6 text-emerald-400" />
          </div>
          <div className="flex items-center space-x-2 text-slate-600 text-xs font-medium">
            <Loader2 className="w-4 h-4 animate-spin text-slate-800" />
            <span>Connecting to Jan Sarathi...</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col font-['Inter',sans-serif]">
      <Navbar
        user={user}
        language={language}
        onLanguageChange={setLanguage}
        onLogout={handleLogout}
        onOpenAuth={() => setIsAuthOpen(true)}
        onToggleSidebar={() => setIsMobileSidebarOpen((prev) => !prev)}
      />

      {!user ? (
        <AuthView
          language={language}
          onSuccess={(newUser) => {
            setUser(newUser);
            loadCases();
          }}
        />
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
            />
          </div>

          {/* Mobile Slide-Over Drawer */}
          {isMobileSidebarOpen && (
            <div className="fixed inset-0 z-40 flex md:hidden">
              <div
                className="fixed inset-0 bg-slate-900/40 backdrop-blur-2xs transition-opacity"
                onClick={() => setIsMobileSidebarOpen(false)}
              />
              <div className="relative w-80 max-w-[80vw] bg-white h-full z-50 shadow-xl flex flex-col">
                <CaseSidebar
                  cases={cases}
                  selectedCaseId={selectedCaseId}
                  onSelectCase={(id) => {
                    setSelectedCaseId(id);
                    setTrackingData(null);
                    setIsMobileSidebarOpen(false);
                  }}
                  onNewCase={handleNewChat}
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
            />
          ) : (
            <CaseWorkspace
              currentCase={currentCase}
              language={language}
              onOpenTracking={handleOpenTracking}
              onToggleSidebar={() => setIsMobileSidebarOpen((prev) => !prev)}
              onCaseCreated={handleCaseCreated}
            />
          )}
        </main>
      )}

      {/* Auth Modal for re-authenticating if needed */}
      <AuthModal
        isOpen={isAuthOpen}
        onClose={() => setIsAuthOpen(false)}
        onSuccess={(newUser) => {
          setUser(newUser);
          loadCases();
        }}
      />
    </div>
  );
}

export default App;
