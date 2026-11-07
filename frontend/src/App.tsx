import { useState, useEffect } from "react";
import { Navbar } from "./components/Navbar";
import { CaseSidebar } from "./components/CaseSidebar";
import { CaseWorkspace } from "./components/CaseWorkspace";
import { TrackingView } from "./components/TrackingView";
import { AuthModal } from "./components/AuthModal";
import { api } from "./api";
import type { Case, User, GrievanceTrackingResponse } from "./types/api";
import { PlusCircle, X } from "lucide-react";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [language, setLanguage] = useState<"en" | "hi">("en");
  const [cases, setCases] = useState<Case[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [isAuthOpen, setIsAuthOpen] = useState(false);
  const [isNewCaseOpen, setIsNewCaseOpen] = useState(false);
  const [newCaseTitle, setNewCaseTitle] = useState("");
  const [newCaseServiceType, setNewCaseServiceType] = useState("Municipal Grievance");

  // Tracking View State
  const [trackingData, setTrackingData] = useState<GrievanceTrackingResponse | null>(null);

  // Check login on load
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
        });
    }
  }, []);

  const loadCases = async () => {
    try {
      const caseList = await api.cases.list();
      setCases(caseList);
      if (caseList.length > 0 && !selectedCaseId) {
        setSelectedCaseId(caseList[0].id);
      }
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
  };

  const handleCreateCase = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCaseTitle.trim()) return;

    try {
      const created = await api.cases.create(newCaseTitle, newCaseServiceType);
      setCases((prev) => [created, ...prev]);
      setSelectedCaseId(created.id);
      setIsNewCaseOpen(false);
      setNewCaseTitle("");
      setTrackingData(null);
    } catch (err) {
      console.error("Failed to create case", err);
    }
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
    // Refresh tracking
    const updated = await api.complaints.track(trackingData.complaint_id);
    setTrackingData(updated);
  };

  const currentCase = cases.find((c) => c.id === selectedCaseId) || null;

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col font-['Inter',sans-serif]">
      <Navbar
        user={user}
        language={language}
        onLanguageChange={setLanguage}
        onLogout={handleLogout}
        onOpenAuth={() => setIsAuthOpen(true)}
      />

      <main className="flex-1 flex overflow-hidden">
        {user ? (
          <>
            <CaseSidebar
              cases={cases}
              selectedCaseId={selectedCaseId}
              onSelectCase={(id) => {
                setSelectedCaseId(id);
                setTrackingData(null);
              }}
              onNewCase={() => setIsNewCaseOpen(true)}
            />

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
              />
            )}
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center p-8 text-center max-w-xl mx-auto">
            <div className="w-16 h-16 rounded-full bg-slate-900 text-white flex items-center justify-center mb-4 shadow-sm">
              <PlusCircle className="w-8 h-8 text-emerald-400" />
            </div>
            <h2 className="text-xl font-bold text-slate-900 tracking-tight">
              Welcome to JanSaarthi (जनसारथी)
            </h2>
            <p className="text-xs text-slate-600 mt-2 leading-relaxed">
              Nationwide citizen assistance platform providing state-aware procedural guidance and
              verified municipal grievance resolution for Jaipur Municipal Corporation.
            </p>
            <button
              onClick={() => setIsAuthOpen(true)}
              className="mt-6 bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold px-6 py-2.5 rounded-md shadow-xs transition-colors cursor-pointer"
            >
              Sign In to Your Citizen Account
            </button>
          </div>
        )}
      </main>

      {/* Auth Modal */}
      <AuthModal
        isOpen={isAuthOpen}
        onClose={() => setIsAuthOpen(false)}
        onSuccess={(newUser) => {
          setUser(newUser);
          loadCases();
        }}
      />

      {/* New Case Modal */}
      {isNewCaseOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-lg shadow-xl border border-slate-200 w-full max-w-md overflow-hidden">
            <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 bg-slate-50/50">
              <h3 className="text-sm font-semibold text-slate-900">
                Create New Assistance Case
              </h3>
              <button
                onClick={() => setIsNewCaseOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleCreateCase} className="p-6 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Case Title
                </label>
                <input
                  type="text"
                  required
                  value={newCaseTitle}
                  onChange={(e) => setNewCaseTitle(e.target.value)}
                  placeholder="e.g. Non-functional Streetlight - Sector 3"
                  className="w-full text-xs p-2.5 border border-slate-300 rounded focus:ring-1 focus:ring-slate-900 focus:outline-hidden"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Service Domain
                </label>
                <select
                  value={newCaseServiceType}
                  onChange={(e) => setNewCaseServiceType(e.target.value)}
                  className="w-full text-xs p-2.5 border border-slate-300 rounded focus:ring-1 focus:ring-slate-900 focus:outline-hidden"
                >
                  <option value="Municipal Grievance">Municipal Grievance (JMC)</option>
                  <option value="Street Lighting">Street Lighting & Dark Poles</option>
                  <option value="Sanitation & Cleanliness">Garbage & Sanitation</option>
                  <option value="Roads & Drainage">Roads, Potholes & Drainage</option>
                </select>
              </div>

              <div className="flex items-center justify-end space-x-2 pt-2">
                <button
                  type="button"
                  onClick={() => setIsNewCaseOpen(false)}
                  className="text-xs text-slate-500 hover:text-slate-700 px-3 py-2 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold px-4 py-2 rounded shadow-xs transition-colors cursor-pointer"
                >
                  Create Case
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;
