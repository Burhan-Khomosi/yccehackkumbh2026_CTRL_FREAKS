import React from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  Award,
  CalendarDays,
  FileText,
  LayoutDashboard,
  LogOut,
  ShieldAlert,
  Users,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import type { Role } from "../types";

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_BY_ROLE: Record<Role, NavItem[]> = {
  STUDENT: [
    { to: "/student", label: "Dashboard", icon: LayoutDashboard },
    { to: "/student/development", label: "Portfolio & Growth", icon: Award },
    { to: "/student/workflows", label: "Requests & Grievances", icon: FileText },
    { to: "/student/zero-mile", label: "Zero Mile", icon: Activity },
  ],
  MENTOR: [
    { to: "/mentor", label: "Mentor Console", icon: Users },
    { to: "/mentor/schedule", label: "My Schedule", icon: CalendarDays },
  ],
  HOD: [
    { to: "/hod", label: "Department Overview", icon: LayoutDashboard },
    { to: "/hod/schedule", label: "Dept Timetable", icon: CalendarDays },
  ],
  ADMIN: [
    { to: "/admin", label: "System Console", icon: LayoutDashboard },
    { to: "/admin/judge", label: "Judge Mode", icon: ShieldAlert },
  ],
};

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  if (!user) return null;

  const navItems = NAV_BY_ROLE[user.role];

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-slate-900 text-slate-100 md:flex">
        <div className="border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-400">
            <Activity className="h-4 w-4" />
            <span>CTRL_FREAKS · ED-04</span>
          </div>
          <div className="mt-1 text-base font-bold text-white">YCCE Campus ERP</div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to.split("/").length <= 2}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? "bg-indigo-600 text-white shadow-sm"
                      : "text-slate-300 hover:bg-slate-800 hover:text-white"
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-slate-800 p-4 text-xs text-slate-400">
          <div className="font-semibold text-slate-200">{user.name}</div>
          <div className="mt-0.5 truncate">{user.email}</div>
          <div className="mt-1.5 flex items-center gap-2">
            <span className="rounded bg-indigo-500/20 px-2 py-0.5 font-semibold text-indigo-300">
              {user.role}
            </span>
            {user.department_name && (
              <span className="truncate text-slate-400">{user.department_name}</span>
            )}
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/95 px-6 py-3 backdrop-blur">
          <div className="flex items-center gap-3">
            <span className="rounded-md bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700">
              {user.role}
            </span>
            <span className="text-sm font-medium text-slate-700">
              {user.name}
              {user.department_name ? ` · ${user.department_name}` : ""}
            </span>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex gap-1.5 md:hidden">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to.split("/").length <= 2}
                  className={({ isActive }) =>
                    `rounded-lg px-2.5 py-1.5 text-xs font-medium ${
                      isActive ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-700"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </div>
            <button
              onClick={() => {
                logout();
                navigate("/login");
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Sign Out</span>
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-5 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
