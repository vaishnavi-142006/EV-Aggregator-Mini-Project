import React from 'react';
import { Link, Outlet } from 'react-router-dom';
import { Sun, Moon } from 'lucide-react';
import { EVLogo } from '../components/EVLogo';
import { useTheme } from '../context/ThemeContext';
import { useAuth } from '../context/AuthContext';

export const PublicLayout: React.FC = () => {
  const { theme, toggleTheme } = useTheme();
  const { user } = useAuth();

  const dashboardHome =
    user?.role === 'charging_host'
      ? '/host/dashboard'
      : user?.role === 'admin'
      ? '/admin/dashboard'
      : '/user/dashboard';

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 dark:bg-[#04140e]">
      <header className="sticky top-0 z-30 h-16 bg-white/90 dark:bg-[#04140e]/90 backdrop-blur-md border-b border-slate-200 dark:border-emerald-900/60">
        <div className="max-w-7xl mx-auto h-full px-4 sm:px-6 flex items-center justify-between gap-4">
          <Link to="/">
            <EVLogo />
          </Link>

          <nav className="hidden md:flex items-center gap-6 text-sm font-medium text-slate-600 dark:text-slate-300">
            <a href="/#how-it-works" className="hover:text-emerald-500 transition">How It Works</a>
            <a href="/#features" className="hover:text-emerald-500 transition">Features</a>
            <Link to="/stations" className="hover:text-emerald-500 transition">Explore Chargers</Link>
            <a href="/#faq" className="hover:text-emerald-500 transition">FAQ</a>
            <a href="/#contact" className="hover:text-emerald-500 transition">Contact</a>
          </nav>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="p-2 rounded-xl border border-slate-200 dark:border-emerald-800/70 text-slate-700 dark:text-emerald-200 hover:bg-emerald-50 dark:hover:bg-emerald-900/40"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            {user ? (
              <Link
                to={dashboardHome}
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold transition"
              >
                Go to Dashboard
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-3.5 py-2 rounded-xl border border-slate-300 dark:border-emerald-800 text-slate-700 dark:text-emerald-200 text-sm font-medium hover:bg-slate-100 dark:hover:bg-emerald-900/40"
                >
                  Sign In
                </Link>
                <Link
                  to="/register"
                  className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold transition"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="bg-slate-900 dark:bg-[#020c08] text-slate-300 border-t border-emerald-900/50 py-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 grid grid-cols-1 md:grid-cols-4 gap-8">
          <div className="md:col-span-2 space-y-3">
            <EVLogo />
            <p className="text-sm text-slate-400 max-w-md leading-relaxed">
              EV Aggregator connects EV owners with verified peer-to-peer and commercial charging hosts across Karnataka with smart pricing, ML demand forecasting, and RAG-powered EV assistance.
            </p>
          </div>
          <div>
            <h4 className="font-semibold text-white mb-3 text-sm">Platform</h4>
            <ul className="space-y-2 text-sm text-slate-400">
              <li><Link to="/stations" className="hover:text-emerald-400">Find Chargers</Link></li>
              <li><Link to="/host-register" className="hover:text-emerald-400">Become a Host</Link></li>
              <li><Link to="/register" className="hover:text-emerald-400">EV User Registration</Link></li>
            </ul>
          </div>
          <div>
            <h4 className="font-semibold text-white mb-3 text-sm">Academic Notice</h4>
            <p className="text-xs text-slate-400 leading-relaxed">
              Academic engineering platform featuring clearly labelled demonstration stations, simulated charging telemetry, and simulated INR payments.
            </p>
          </div>
        </div>
        <div className="max-w-7xl mx-auto px-4 sm:px-6 mt-8 pt-6 border-t border-slate-800 text-xs text-slate-500 flex flex-col sm:flex-row justify-between gap-2">
          <span>&copy; {new Date().getFullYear()} EV Aggregator Platform</span>
          <span>Davanagere &amp; Karnataka EV Smart Grid Initiative</span>
        </div>
      </footer>
    </div>
  );
};
