import React, { useEffect, useState } from "react";
import { AlertCircle, Loader2, Plus, ShieldCheck, X } from "lucide-react";
import { api } from "../../api";
import type {
  AuthorityInfo,
  JurisdictionTreeItem,
  OfficialAccountResponse,
} from "../../types/api";

interface OfficialsManagementModalProps {
  isOpen: boolean;
  onClose: () => void;
  authorities: AuthorityInfo[];
  officials: OfficialAccountResponse[];
  onRefresh: () => void;
}

export const OfficialsManagementModal: React.FC<
  OfficialsManagementModalProps
> = ({ isOpen, onClose, authorities, officials, onRefresh }) => {
  const [jurisdictions, setJurisdictions] = useState<JurisdictionTreeItem[]>(
    []
  );
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [designation, setDesignation] = useState("");
  const [role, setRole] = useState<"official" | "authority_admin">("official");
  const [authorityId, setAuthorityId] = useState("");
  const [jurisdictionId, setJurisdictionId] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      api.jurisdiction
        .listTree()
        .then(setJurisdictions)
        .catch(() => setJurisdictions([]));
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await api.admin.createOfficial({
        full_name: fullName,
        email,
        password,
        designation,
        role,
        authority_id: authorityId || null,
        jurisdiction_id: jurisdictionId || null,
      });
      setFullName("");
      setEmail("");
      setPassword("");
      setDesignation("");
      setAuthorityId("");
      setJurisdictionId("");
      onRefresh();
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to create official account"
      );
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async (off: OfficialAccountResponse) => {
    setError(null);
    try {
      await api.admin.updateOfficial(off.id, { is_active: !off.is_active });
      onRefresh();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Update failed");
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-xs">
      <div className="bg-[#12161f] rounded-xl shadow-2xl border border-zinc-800 w-full max-w-4xl max-h-[90vh] flex flex-col overflow-hidden text-zinc-100">
        <div className="px-6 py-4 bg-[#171d28] border-b border-zinc-800 text-zinc-100 flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <ShieldCheck className="w-5 h-5 text-amber-300/85" />
            <div>
              <h3 className="text-sm font-semibold">
                Government Officials &amp; Jurisdiction Provisioning
              </h3>
              <p className="text-[11px] text-zinc-400">
                Assign department wings and zones/wards to accountable officials
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1 text-zinc-400 hover:text-zinc-100 cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {error && (
            <div className="p-3 bg-rose-950/50 border border-rose-800/60 text-rose-200 text-xs rounded-lg flex items-start space-x-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* Create Form */}
          <form
            onSubmit={handleCreate}
            className="p-4 rounded-lg bg-[#161b25] border border-zinc-800 space-y-3"
          >
            <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-300 flex items-center">
              <Plus className="w-3.5 h-3.5 mr-1" /> Provision New Official Account
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Full Name"
                className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
              />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="official@jaipurmc.gov.in"
                className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
              />
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Initial Password (min 8 chars)"
                className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-4 gap-2.5">
              <input
                type="text"
                required
                minLength={2}
                value={designation}
                onChange={(e) => setDesignation(e.target.value)}
                placeholder="Designation (e.g. Junior Engineer)"
                className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100 placeholder:text-zinc-500"
              />
              <select
                value={role}
                onChange={(e) =>
                  setRole(e.target.value as "official" | "authority_admin")
                }
                className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100"
              >
                <option value="official">Zone / Wing Official</option>
                <option value="authority_admin">Main Authority Admin</option>
              </select>
              <select
                value={authorityId}
                onChange={(e) => setAuthorityId(e.target.value)}
                className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100"
              >
                <option value="">All Department Wings</option>
                {authorities.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
              <select
                value={jurisdictionId}
                onChange={(e) => setJurisdictionId(e.target.value)}
                className="text-xs p-2 rounded border border-zinc-700 bg-[#181e29] text-zinc-100"
              >
                <option value="">All Jaipur Areas</option>
                {jurisdictions.map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.name} ({j.level})
                  </option>
                ))}
              </select>
            </div>

            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center space-x-1.5 px-4 py-2 rounded-md bg-[#1d2432] hover:bg-[#263042] text-zinc-100 border border-zinc-700 text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              {saving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              <span>Create Official Account</span>
            </button>
          </form>

          {/* Accounts Table */}
          <div className="border border-zinc-800 rounded-lg overflow-hidden">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="bg-[#161b25] border-b border-zinc-800 text-[10px] font-semibold uppercase text-zinc-400">
                  <th className="py-2.5 px-3">Official</th>
                  <th className="py-2.5 px-3">Role &amp; Wing</th>
                  <th className="py-2.5 px-3">Assigned Area</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800/70">
                {officials.map((off) => (
                  <tr key={off.id} className="hover:bg-[#161b25]">
                    <td className="py-2.5 px-3">
                      <p className="font-semibold text-zinc-100">
                        {off.full_name}
                      </p>
                      <p className="text-[11px] text-zinc-400">{off.email}</p>
                    </td>
                    <td className="py-2.5 px-3">
                      <span className="text-[10px] font-semibold uppercase px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-200 border border-zinc-700">
                        {off.role}
                      </span>
                      <p className="text-[11px] text-zinc-400 mt-0.5">
                        {off.authority_name || "All Wings"}
                      </p>
                    </td>
                    <td className="py-2.5 px-3">
                      <p className="font-medium text-zinc-200">
                        {off.jurisdiction_name || "All Jaipur"}
                      </p>
                      <p className="text-[11px] text-zinc-400">
                        {off.designation}
                      </p>
                    </td>
                    <td className="py-2.5 px-3">
                      <span
                        className={`text-[10px] font-semibold px-2 py-0.5 rounded border ${
                          off.is_active
                            ? "bg-emerald-950/60 text-emerald-300 border-emerald-800/60"
                            : "bg-zinc-900 text-zinc-400 border-zinc-800"
                        }`}
                      >
                        {off.is_active ? "ACTIVE" : "DISABLED"}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleToggleActive(off)}
                        className="text-[11px] font-semibold text-zinc-300 hover:text-zinc-100 underline cursor-pointer"
                      >
                        {off.is_active ? "Disable" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
};
