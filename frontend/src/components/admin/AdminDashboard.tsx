import React from "react";
import type { User } from "../../types/api";

interface AdminDashboardProps {
  user: User;
}

export const AdminDashboard: React.FC<AdminDashboardProps> = ({ user }) => {
  return (
    <div className="flex-1 p-6 max-w-7xl mx-auto w-full">
      <h2 className="text-lg font-bold text-slate-900">
        Authority Console — {user.full_name}
      </h2>
      <p className="text-xs text-slate-500">{user.designation || user.role}</p>
    </div>
  );
};
