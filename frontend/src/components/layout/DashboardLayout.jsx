import { useState } from "react";
import { Outlet } from "react-router-dom";
import Navbar from "../common/Navbar";
import Sidebar from "../common/Sidebar";
import useAuthStore from "../../store/authStore";
import { useRealtimeSync } from "../../hooks/useRealtimeSync";
import { useKeyboardShortcuts } from "../../hooks/useKeyboardShortcuts";

export default function DashboardLayout() {
  const userId = useAuthStore((state) => state.user?.id);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useRealtimeSync(userId);
  useKeyboardShortcuts();

  return (
    <div className="flex h-screen w-full flex-col bg-[#F5F5F4] text-zinc-900 dark:bg-[#0B0C10] dark:text-zinc-100">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[100] focus:rounded-xl focus:bg-indigo-600 focus:px-3.5 focus:py-2 focus:text-[13px] focus:font-semibold focus:text-white focus:shadow-lg"
      >
        Skip to main content
      </a>

      <Navbar
        mobileMenuOpen={mobileMenuOpen}
        onToggleMobileMenu={() => setMobileMenuOpen((prev) => !prev)}
      />

      <div className="flex flex-1 overflow-hidden">
        <Sidebar
          mobileOpen={mobileMenuOpen}
          onCloseMobile={() => setMobileMenuOpen(false)}
        />

        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 overflow-y-auto p-4 focus:outline-none sm:p-6"
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
