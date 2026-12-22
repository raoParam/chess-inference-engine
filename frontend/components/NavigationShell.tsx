"use client";

import React, { useState, useEffect, createContext, useContext, useRef } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";

interface NavigationShellProps {
  children: React.ReactNode;
}

const FocusContext = createContext({ focused: false, toggleFocus: () => {} });
export function useAnalysisFocus() { return useContext(FocusContext); }

export default function NavigationShell({ children }: NavigationShellProps): React.JSX.Element {
  const pathname = usePathname();
  const analysisPage = /^\/(analyse|analysis|analyze)(\/|$)/.test(pathname);
  const [isCollapsed, setIsCollapsed] = useState<boolean>(false);
  const [focused, setFocused] = useState(false);
  const [compactNav, setCompactNav] = useState(false);
  const shellRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let previous = window.scrollY;
    let frame = 0;
    const scroll = () => {
      if (frame) return;
      frame = requestAnimationFrame(() => {
        frame = 0;
        const current = Math.max(0, window.scrollY);
        if (current < 24) {
          setCompactNav(false);
          previous = current;
        } else if (Math.abs(current - previous) > 6) {
          setCompactNav(current > previous);
          previous = current;
        }
      });
    };
    window.addEventListener("scroll", scroll, { passive: true });
    return () => { window.removeEventListener("scroll", scroll); cancelAnimationFrame(frame); };
  }, []);

  useEffect(() => {
    const synchronize = () => {
      if (!document.fullscreenElement) setFocused(false);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setFocused(false);
    };
    document.addEventListener("fullscreenchange", synchronize);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("fullscreenchange", synchronize);
      document.removeEventListener("keydown", escape);
    };
  }, []);

  const toggleFocus = () => {
    if (focused) {
      setFocused(false);
      if (document.fullscreenElement === shellRef.current) void document.exitFullscreen().catch(() => {});
    } else {
      setFocused(true);
      if (shellRef.current?.requestFullscreen && !document.fullscreenElement) {
        void shellRef.current.requestFullscreen().catch(() => {});
      }
    }
  };

  // Load collapsed preference from localStorage
  useEffect(() => {
    try {
      const saved = localStorage.getItem("chesslysis_sidebar_collapsed");
      if (saved !== null) {
        setIsCollapsed(saved === "true");
      }
    } catch {}
  }, []);


  const toggleSidebar = () => {
    const next = !isCollapsed;
    setIsCollapsed(next);
    try {
      localStorage.setItem("chesslysis_sidebar_collapsed", String(next));
    } catch {}
  };

  const navItems = [
    {
      label: "Home",
      href: "/",
      isActive: pathname === "/",
      mobile: true,
      icon: (
        <svg className="w-6 h-6 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"
          />
        </svg>
      ),
    },
    {
      label: "History",
      href: "/history",
      isActive: pathname.startsWith("/history"),
      mobile: true,
      icon: (
        <svg className="w-6 h-6 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"
          />
        </svg>
      ),
    },
    {
      label: "Puzzles",
      href: "/puzzles",
      isActive: pathname.startsWith("/puzzles"),
      mobile: true,
      icon: (
        <svg className="w-6 h-6 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M11 4a2 2 0 114 0v1a1 1 0 001 1h3a1 1 0 011 1v3a1 1 0 01-1 1h-1a2 2 0 100 4h1a1 1 0 011 1v3a1 1 0 01-1 1h-3a1 1 0 01-1-1v-1a2 2 0 10-4 0v1a1 1 0 01-1 1H7a1 1 0 01-1-1v-3a1 1 0 00-1-1H4a2 2 0 110-4h1a1 1 0 001-1V7a1 1 0 011-1h3a1 1 0 001-1V4z"
          />
        </svg>
      ),
    },
    {
      label: "Repertoire",
      href: "/repertoire",
      isActive: pathname.startsWith("/repertoire"),
      mobile: false,
      icon: (
        <svg className="w-6 h-6 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"
          />
        </svg>
      ),
    },
    {
      label: "Bots",
      href: "/play",
      isActive: pathname.startsWith("/play"),
      mobile: true,
      icon: (
        <svg className="w-6 h-6 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M9 3v2m6-2v2M9 19v2m6-2v2M5 9H3m2 6H3m18-6h-2m2 6h-2M7 19h10a2 2 0 002-2V7a2 2 0 00-2-2H7a2 2 0 00-2 2v10a2 2 0 002 2zM9 9h6v6H9V9z"
          />
        </svg>
      ),
    },
    {
      label: "Analysis",
      href: "/analyse",
      isActive: analysisPage,
      mobile: false,
      icon: (
        <svg className="w-6 h-6 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"
          />
        </svg>
      ),
    },
    {
      label: "Profile",
      href: "/profile",
      isActive: pathname === "/profile",
      mobile: true,
      icon: (
        <svg className="w-6 h-6 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"
          />
        </svg>
      ),
    },
  ];

  return (
    <FocusContext.Provider value={{ focused, toggleFocus }}>
    <div ref={shellRef} className={`workspace-shell min-h-screen text-[#e0deda] flex flex-col md:flex-row ${focused ? "analysis-focus" : ""}`}>
      {/* Desktop Sidebar (hidden on mobile) */}
      <aside
        className={`hidden md:flex flex-col fixed top-0 bottom-0 left-0 z-40 bg-[#1b1a17] border-r border-[#2d2b27] transition-all duration-300 ease-in-out ${
          isCollapsed ? "w-20" : "w-64"
        }`}
      >
        {/* Brand / Logo Header */}
        <div className="h-16 flex items-center border-b border-[#2d2b27] px-3">
          {!isCollapsed ? (
            <div className="w-full flex items-center justify-between">
              <Link href="/" className="flex items-center gap-2.5 min-w-0 group">
                <img
                  src="/icon.png"
                  alt="Chesslysis"
                  className="w-8 h-8 rounded-lg object-contain shrink-0 shadow-sm"
                />
                <span className="font-bold text-base tracking-tight text-white group-hover:text-[#81b64c] transition-colors truncate">
                  Chesslysis
                </span>
              </Link>
              <button
                onClick={toggleSidebar}
                className="p-1.5 min-w-[40px] min-h-[40px] flex items-center justify-center rounded-lg text-[#9e9b94] hover:text-white hover:bg-[#262522] transition-colors shrink-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                title="Collapse sidebar"
                aria-label="Collapse sidebar"
              >
                <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
                </svg>
              </button>
            </div>
          ) : (
            <div className="w-full flex items-center justify-center">
              <button
                onClick={toggleSidebar}
                className="p-2 min-w-[44px] min-h-[44px] rounded-lg text-[#9e9b94] hover:text-white hover:bg-[#262522] transition-colors flex items-center justify-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c]"
                title="Expand sidebar"
                aria-label="Expand sidebar"
              >
                <svg className="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
                </svg>
              </button>
            </div>
          )}
        </div>

        {/* Navigation Items */}
        <nav className="flex-1 py-4 px-3 space-y-1.5 overflow-y-auto">
          {navItems.map((item) => {
            const activeClass = item.isActive
              ? "bg-[#81b64c]/15 text-[#81b64c] font-semibold border-l-4 border-[#81b64c]"
              : "text-[#9e9b94] hover:text-[#e0deda] hover:bg-[#262522]/80 border-l-4 border-transparent";

            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={item.isActive ? "page" : undefined}
                className={`flex items-center gap-3 px-3 py-2.5 min-h-[44px] rounded-xl transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${activeClass} ${
                  isCollapsed ? "justify-center" : ""
                }`}
                title={item.label}
              >
                {item.icon}
                {!isCollapsed && (
                  <div className="flex-1 flex items-center justify-between">
                    <span className="text-sm">{item.label}</span>
                  </div>
                )}
              </Link>
            );
          })}
        </nav>
      </aside>

      {/* Main Content Area */}
      <main
        className={`flex-1 min-w-0 flex flex-col transition-all duration-300 ${
          isCollapsed ? "md:pl-20" : "md:pl-64"
        } pb-[calc(5.25rem+env(safe-area-inset-bottom))] md:pb-0`}
      >
        {children}
      </main>

      {/* Mobile Bottom Navigation (fixed at bottom, hidden on desktop) */}
      <nav aria-label="Mobile navigation" className={`mobile-nav md:hidden fixed bottom-0 left-0 right-0 z-50 bg-[#1b1a17]/95 backdrop-blur-md border-t border-[#2d2b27] px-2 shadow-2xl flex justify-around items-center ${compactNav ? "compact" : ""}`}>
        {navItems.filter((item) => item.mobile).map((item) => {
          const active = item.isActive;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={`flex flex-col items-center justify-center gap-1 min-w-[48px] min-h-[44px] py-1.5 px-2.5 rounded-xl transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#81b64c] ${
                active ? "text-[#81b64c]" : "text-[#9e9b94] hover:text-[#e0deda]"
              }`}
            >
              <div className="relative">
                {item.icon}
              </div>
              <span className={`mobile-nav-label text-[11px] ${active ? "font-bold" : "font-medium"}`}>{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
    </FocusContext.Provider>
  );
}
