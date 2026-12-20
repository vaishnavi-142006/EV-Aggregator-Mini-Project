import React, { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate, useLocation } from 'react-router-dom';
import {
  Menu,
  X,
  LogOut,
  Bot,
  Sun,
  Moon,
  LayoutDashboard,
  Search,
  Map as MapIcon,
  Sparkles,
  CalendarPlus,
  CalendarCheck,
  Zap,
  History,
  Calculator,
  CreditCard,
  Receipt,
  FileDown,
  Car,
  Heart,
  Star,
  Bell,
  User as UserIcon,
  Settings,
  HelpCircle,
  PlusCircle,
  PlugZap,
  ShieldCheck,
  Clock,
  IndianRupee,
  TrendingUp,
  BarChart3,
  Cpu,
  Leaf,
  Users,
  FileText,
  Sliders,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { EVLogo } from '../components/EVLogo';
import { NotificationBell } from '../components/NotificationBell';
import { EVAssistantFloatingWidget } from '../components/EVAssistantWidget';

interface NavSection {
  title: string;
  items: Array<{ label: string; to: string; icon: React.ReactNode }>;
}

function getSectionsForRole(role: string): NavSection[] {
  if (role === 'charging_host') {
    return [
      {
        title: 'Main Menu',
        items: [
          { label: 'Dashboard', to: '/host/dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
          { label: 'Add Charger', to: '/host/chargers/new', icon: <PlusCircle className="w-4 h-4" /> },
          { label: 'My Chargers', to: '/host/chargers', icon: <PlugZap className="w-4 h-4" /> },
          { label: 'Host Verification', to: '/host/verification', icon: <ShieldCheck className="w-4 h-4" /> },
        ],
      },
      {
        title: 'Charging Management',
        items: [
          { label: 'Booking Requests', to: '/host/bookings/requests', icon: <CalendarPlus className="w-4 h-4" /> },
          { label: 'Accepted Bookings', to: '/host/bookings/accepted', icon: <CalendarCheck className="w-4 h-4" /> },
          { label: 'Active Sessions', to: '/host/sessions/active', icon: <Zap className="w-4 h-4" /> },
          { label: 'Charging History', to: '/host/history', icon: <History className="w-4 h-4" /> },
          { label: 'Availability Schedule', to: '/host/schedule', icon: <Clock className="w-4 h-4" /> },
        ],
      },
      {
        title: 'Financial Management',
        items: [
          { label: 'Earnings', to: '/host/earnings', icon: <IndianRupee className="w-4 h-4" /> },
          { label: 'Transactions', to: '/host/transactions', icon: <Receipt className="w-4 h-4" /> },
          { label: 'Smart Pricing', to: '/host/pricing', icon: <TrendingUp className="w-4 h-4" /> },
          { label: 'Revenue Analytics', to: '/host/analytics', icon: <BarChart3 className="w-4 h-4" /> },
        ],
      },
      {
        title: 'AI and Energy Management',
        items: [
          { label: 'Demand Prediction', to: '/host/demand-prediction', icon: <Cpu className="w-4 h-4" /> },
          { label: 'Energy Analytics', to: '/host/energy', icon: <Zap className="w-4 h-4" /> },
          { label: 'Solar Energy Management', to: '/host/solar', icon: <Leaf className="w-4 h-4" /> },
          { label: 'AI Assistant', to: '/host/assistant', icon: <Bot className="w-4 h-4" /> },
        ],
      },
      {
        title: 'Account',
        items: [
          { label: 'Ratings and Reviews', to: '/host/reviews', icon: <Star className="w-4 h-4" /> },
          { label: 'Notifications', to: '/host/notifications', icon: <Bell className="w-4 h-4" /> },
          { label: 'Profile', to: '/host/profile', icon: <UserIcon className="w-4 h-4" /> },
          { label: 'Settings', to: '/host/settings', icon: <Settings className="w-4 h-4" /> },
          { label: 'Help and Support', to: '/host/support', icon: <HelpCircle className="w-4 h-4" /> },
        ],
      },
    ];
  }

  if (role === 'admin') {
    return [
      {
        title: 'Administration',
        items: [
          { label: 'Dashboard', to: '/admin/dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
          { label: 'Manage Users', to: '/admin/users', icon: <Users className="w-4 h-4" /> },
          { label: 'Host Verifications', to: '/admin/verifications', icon: <ShieldCheck className="w-4 h-4" /> },
          { label: 'Charging Stations', to: '/admin/stations', icon: <PlugZap className="w-4 h-4" /> },
          { label: 'Bookings & Sessions', to: '/admin/bookings', icon: <CalendarCheck className="w-4 h-4" /> },
          { label: 'Payments & Refunds', to: '/admin/payments', icon: <CreditCard className="w-4 h-4" /> },
          { label: 'Reviews Moderation', to: '/admin/reviews', icon: <Star className="w-4 h-4" /> },
          { label: 'Support Tickets', to: '/admin/support', icon: <HelpCircle className="w-4 h-4" /> },
          { label: 'AI Assistant', to: '/admin/assistant', icon: <Bot className="w-4 h-4" /> },
          { label: 'AI & Energy Analytics', to: '/admin/analytics', icon: <Cpu className="w-4 h-4" /> },
          { label: 'Audit Logs', to: '/admin/audit-logs', icon: <FileText className="w-4 h-4" /> },
          { label: 'Platform Settings', to: '/admin/settings', icon: <Sliders className="w-4 h-4" /> },
          { label: 'Notifications', to: '/admin/notifications', icon: <Bell className="w-4 h-4" /> },
        ],
      },
    ];
  }

  return [
    {
      title: 'Main Menu',
      items: [
        { label: 'Dashboard', to: '/user/dashboard', icon: <LayoutDashboard className="w-4 h-4" /> },
        { label: 'Find Chargers', to: '/user/chargers', icon: <Search className="w-4 h-4" /> },
        { label: 'Charging Map', to: '/user/map', icon: <MapIcon className="w-4 h-4" /> },
        { label: 'Smart Recommendations', to: '/user/recommendations', icon: <Sparkles className="w-4 h-4" /> },
      ],
    },
    {
      title: 'Charging Management',
      items: [
        { label: 'Book Charging Slot', to: '/user/book', icon: <CalendarPlus className="w-4 h-4" /> },
        { label: 'My Bookings', to: '/user/bookings', icon: <CalendarCheck className="w-4 h-4" /> },
        { label: 'Active Charging Session', to: '/user/sessions/active', icon: <Zap className="w-4 h-4" /> },
        { label: 'Charging History', to: '/user/history', icon: <History className="w-4 h-4" /> },
        { label: 'Cost Calculator', to: '/user/calculator', icon: <Calculator className="w-4 h-4" /> },
      ],
    },
    {
      title: 'Financial Management',
      items: [
        { label: 'Payments', to: '/user/payments', icon: <CreditCard className="w-4 h-4" /> },
        { label: 'Transaction History', to: '/user/transactions', icon: <Receipt className="w-4 h-4" /> },
        { label: 'Download Receipts', to: '/user/receipts', icon: <FileDown className="w-4 h-4" /> },
      ],
    },
    {
      title: 'Additional Features',
      items: [
        { label: 'My Vehicles', to: '/user/vehicles', icon: <Car className="w-4 h-4" /> },
        { label: 'Favorites', to: '/user/favorites', icon: <Heart className="w-4 h-4" /> },
        { label: 'Ratings and Reviews', to: '/user/reviews', icon: <Star className="w-4 h-4" /> },
        { label: 'AI Assistant', to: '/user/assistant', icon: <Bot className="w-4 h-4" /> },
        { label: 'Notifications', to: '/user/notifications', icon: <Bell className="w-4 h-4" /> },
        { label: 'Profile', to: '/user/profile', icon: <UserIcon className="w-4 h-4" /> },
        { label: 'Settings', to: '/user/settings', icon: <Settings className="w-4 h-4" /> },
        { label: 'Help and Support', to: '/user/support', icon: <HelpCircle className="w-4 h-4" /> },
      ],
    },
  ];
}

export const DashboardLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location=useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const role = user?.role || 'ev_user';
  const sections = getSectionsForRole(role);
  const assistantPath = role === 'charging_host' ? '/host/assistant' : role === 'admin' ? '/admin/assistant' : '/user/assistant';

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 dark:bg-[#04140e]">
      {/* Top Bar: Hamburger Menu + Brand + Utilities (no horizontal nav bar!) */}
      <header className="sticky top-0 z-30 h-16 bg-white/90 dark:bg-[#051b13]/90 backdrop-blur-md border-b border-slate-200 dark:border-emerald-900/70 px-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open navigation menu"
            data-testid="hamburger-menu-btn"
            className="p-2 rounded-xl border border-slate-200 dark:border-emerald-800/80 bg-white dark:bg-emerald-950/60 text-slate-700 dark:text-emerald-200 hover:bg-emerald-50 dark:hover:bg-emerald-900/50 transition"
          >
            <Menu className="w-5 h-5" />
          </button>
          <Link to={role === 'charging_host' ? '/host/dashboard' : role === 'admin' ? '/admin/dashboard' : '/user/dashboard'}>
            <EVLogo size="sm" />
          </Link>
          <span className="hidden sm:inline-flex px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30 capitalize">
            {role.replace('_', ' ')}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle color theme"
            className="p-2 rounded-xl border border-slate-200 dark:border-emerald-800/70 bg-white dark:bg-emerald-950/60 text-slate-700 dark:text-emerald-200 hover:bg-emerald-50 dark:hover:bg-emerald-900/50"
          >
            {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
          <NotificationBell />
          <Link
            to={assistantPath}
            className="hidden sm:inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30 hover:bg-emerald-500/25"
          >
            <Bot className="w-4 h-4" /> AI Assistant
          </Link>
          <button
            type="button"
            onClick={handleLogout}
            data-testid="header-logout-btn"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-rose-500/10 text-rose-600 dark:text-rose-300 border border-rose-500/30 hover:bg-rose-500/20"
          >
            <LogOut className="w-4 h-4" />
            <span className="hidden sm:inline">Logout</span>
          </button>
        </div>
      </header>

      {/* Sliding Sidebar Drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 flex">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-sm"
            onClick={() => setSidebarOpen(false)}
          />
          <aside
            aria-label="Role navigation sidebar"
            className="relative w-72 max-w-[85vw] h-full bg-white dark:bg-[#051d14] border-r border-slate-200 dark:border-emerald-800/80 flex flex-col shadow-2xl z-10"
          >
            <div className="p-4 border-b border-slate-200 dark:border-emerald-900/70 flex items-center justify-between shrink-0">
              <EVLogo size="sm" />
              <button
                type="button"
                onClick={() => setSidebarOpen(false)}
                aria-label="Close sidebar"
                className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-emerald-900/50 text-slate-500 dark:text-emerald-200"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="px-4 py-3 border-b border-slate-100 dark:border-emerald-900/60 shrink-0">
              <div className="text-sm font-semibold text-slate-900 dark:text-white truncate">{user?.full_name}</div>
              <div className="text-xs text-slate-500 dark:text-emerald-300/80 truncate">{user?.email}</div>
            </div>

            <nav className="flex-1 overflow-y-auto p-3 space-y-5">
              {sections.map((sec) => (
                <div key={sec.title}>
                  <div className="px-3 mb-1.5 text-[11px] font-bold uppercase tracking-wider text-slate-400 dark:text-emerald-400/70">
                    {sec.title}
                  </div>
                  <div className="space-y-0.5">
                    {sec.items.map((item) => (
                      <NavLink
                        key={item.to}
                        to={item.to}
                        onClick={() => setSidebarOpen(false)}
                        className={({ isActive }) =>
                          `flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium transition ${
                            isActive
                              ? 'bg-emerald-600 text-white shadow-sm'
                              : 'text-slate-700 dark:text-slate-200 hover:bg-emerald-50 dark:hover:bg-emerald-900/40'
                          }`
                        }
                      >
                        {item.icon}
                        <span>{item.label}</span>
                      </NavLink>
                    ))}
                  </div>
                </div>
              ))}
            </nav>

            <div className="p-3 border-t border-slate-200 dark:border-emerald-900/70 space-y-2 shrink-0 bg-slate-50 dark:bg-[#04170f]">
              <button
                type="button"
                onClick={handleLogout}
                data-testid="sidebar-logout-btn"
                className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-sm font-semibold bg-rose-600 hover:bg-rose-500 text-white transition"
              >
                <LogOut className="w-4 h-4" /> Logout
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <Outlet />
      </main>

      {location.pathname!==assistantPath && <EVAssistantFloatingWidget />}
    </div>
  );
};
