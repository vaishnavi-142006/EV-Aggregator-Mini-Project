import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Eye,
  EyeOff,
  Lock,
  Mail,
  User as UserIcon,
  Phone,
  MapPin,
  Building2,
  Zap,
  ShieldCheck,
  Car,
} from 'lucide-react';
import { authApi } from '../services/endpoints';
import { api, extractErrorMessage } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { EVLogo } from '../components/EVLogo';

function routeForRole(role: string): string {
  if (role === 'charging_host') return '/host/dashboard';
  if (role === 'admin') return '/admin/dashboard';
  return '/user/dashboard';
}

export const LoginPage: React.FC = () => {
  const { setSessionUser } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [demo, setDemo] = useState(false);
  React.useEffect(() => {
    api
      .get('/status')
      .then((r) => setDemo(!!r.data.demo_mode))
      .catch(() => {});
  }, []);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPwd, setShowPwd] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const res = await authApi.login({ email: email.trim(), password });
      setSessionUser(res.user, res.access_token);
      showToast(`Welcome back, ${res.user.full_name}`, 'success');
      const next = params.get('next');
      navigate(
        next && /^\/(user|host|admin)\/[a-zA-Z0-9/-]+$/.test(next) ? next : routeForRole(res.user.role),
        { replace: true },
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoLogin = async (role: 'ev_user' | 'charging_host' | 'admin') => {
    setError('');
    setSubmitting(true);
    try {
      const res = await authApi.demoLogin(role);
      setSessionUser(res.user, res.access_token);
      showToast(`Signed in as ${res.user.full_name}`, 'success');
      const next = params.get('next');
      navigate(
        next && /^\/(user|host|admin)\/[a-zA-Z0-9/-]+$/.test(next) ? next : routeForRole(res.user.role),
        { replace: true },
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-[82vh] flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md rounded-3xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-8 shadow-xl space-y-6">
        <div className="text-center space-y-2">
          <EVLogo />
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white pt-2">Sign in to EV Aggregator</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Access your EV Driver, Host, or Admin portal
          </p>
        </div>

        {error && (
          <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 px-4 py-3 text-sm text-rose-600 dark:text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
              Email Address
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
            </div>
          </div>

          <div>
            <div className="flex justify-between items-center mb-1">
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">Password</label>
              <Link
                to="/forgot-password"
                className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline"
              >
                Forgot password?
              </Link>
            </div>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
              <input
                type={showPwd ? 'text' : 'password'}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full pl-10 pr-10 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
              <button
                type="button"
                onClick={() => setShowPwd((v) => !v)}
                aria-label="Toggle password visibility"
                className="absolute right-3 top-2.5 text-slate-400 hover:text-emerald-500"
              >
                {showPwd ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-semibold text-sm transition"
          >
            {submitting ? 'Signing in...' : 'Sign In'}
          </button>
        </form>

        {!demo && (
          <details className="text-sm text-slate-600 dark:text-slate-300">
            <summary className="cursor-pointer font-semibold">Signing in as an administrator?</summary>
            <p className="mt-2">
              Use your separate admin email and password here. A driver or host account opens its own
              dashboard. The project owner creates admin accounts separately.
            </p>
            <Link to="/forgot-password" className="inline-block mt-2 text-emerald-700 dark:text-emerald-300 underline">
              Reset an existing admin password
            </Link>
          </details>
        )}

        {demo && (
          <div className="pt-4 border-t border-slate-100 dark:border-emerald-900/60 space-y-2.5">
            <div className="text-center text-[11px] font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
              Quick Academic Demo Login
            </div>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleDemoLogin('ev_user')}
                data-testid="demo-login-user"
                className="py-2 px-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-800 dark:text-emerald-200 text-xs font-semibold flex flex-col items-center gap-1 transition"
              >
                <Car className="w-4 h-4 text-emerald-500" />
                <span>EV User</span>
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleDemoLogin('charging_host')}
                data-testid="demo-login-host"
                className="py-2 px-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-800 dark:text-emerald-200 text-xs font-semibold flex flex-col items-center gap-1 transition"
              >
                <Zap className="w-4 h-4 text-amber-400" />
                <span>Host</span>
              </button>
              <button
                type="button"
                disabled={submitting}
                onClick={() => handleDemoLogin('admin')}
                data-testid="demo-login-admin"
                className="py-2 px-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-800 dark:text-emerald-200 text-xs font-semibold flex flex-col items-center gap-1 transition"
              >
                <ShieldCheck className="w-4 h-4 text-sky-400" />
                <span>Admin</span>
              </button>
            </div>
            <p className="text-[11px] text-center text-slate-400">
              One-click academic demo access (disabled in production mode).
            </p>
          </div>
        )}

        <div className="pt-3 border-t border-slate-100 dark:border-emerald-900/60 text-center text-xs text-slate-500 dark:text-slate-400 space-y-1.5">
          <div>
            New EV Driver?{' '}
            <Link
              to="/register"
              className="text-emerald-600 dark:text-emerald-400 font-semibold hover:underline"
            >
              Create EV User Account
            </Link>
          </div>
          <div>
            Own a charger?{' '}
            <Link
              to="/host-register"
              className="text-emerald-600 dark:text-emerald-400 font-semibold hover:underline"
            >
              Register as Charging Host
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};

export const RegisterPage: React.FC<{ isHost?: boolean }> = ({ isHost = false }) => {
  const { setSessionUser } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    city: 'Davanagere',
    state: 'Karnataka',
    business_name: '',
    host_type: 'home',
    password: '',
    confirm_password: '',
  });
  const [showPwd, setShowPwd] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const strengthScore =
    (form.password.length >= 8 ? 1 : 0) +
    (/[A-Z]/.test(form.password) ? 1 : 0) +
    (/[a-z]/.test(form.password) ? 1 : 0) +
    (/\d/.test(form.password) ? 1 : 0) +
    (/[!@#$%^&*(),.?":{}|<>_\-+=/\\\[\]]/.test(form.password) ? 1 : 0);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (form.password !== form.confirm_password) {
      setError('Passwords do not match.');
      return;
    }
    setSubmitting(true);
    try {
      const res = isHost ? await authApi.registerHost(form) : await authApi.registerUser(form);
      setSessionUser(res.user, res.access_token);
      showToast('Account created successfully!', 'success');
      navigate(routeForRole(res.user.role), { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-[85vh] flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-lg rounded-3xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-8 shadow-xl space-y-5">
        <div className="text-center space-y-1.5">
          <EVLogo />
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white pt-2">
            {isHost ? 'Charging Host Registration' : 'EV User Registration'}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {isHost
              ? 'Share your EV charger and earn income across Karnataka'
              : 'Find, book, and pay for verified EV charging points'}
          </p>
        </div>

        {error && (
          <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 px-4 py-3 text-sm text-rose-600 dark:text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                Full Name
              </label>
              <div className="relative">
                <UserIcon className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="text"
                  required
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                  className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                Phone Number
              </label>
              <div className="relative">
                <Phone className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="tel"
                  required={isHost}
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  placeholder="+91 98XXXXXXXX"
                  className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
                />
              </div>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
              Email Address
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="email"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                City
              </label>
              <div className="relative">
                <MapPin className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                <input
                  type="text"
                  required
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                  className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                State
              </label>
              <input
                type="text"
                required
                value={form.state}
                onChange={(e) => setForm({ ...form, state: e.target.value })}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
            </div>
          </div>

          {isHost && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Station / Business Name
                </label>
                <div className="relative">
                  <Building2 className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    type="text"
                    value={form.business_name}
                    onChange={(e) => setForm({ ...form, business_name: e.target.value })}
                    placeholder="e.g. Vidyanagar EV Point"
                    className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Facility Type
                </label>
                <select
                  value={form.host_type}
                  onChange={(e) => setForm({ ...form, host_type: e.target.value })}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
                >
                  <option value="home">Home Driveway</option>
                  <option value="shop">Shop / Retail</option>
                  <option value="commercial">Commercial Hub</option>
                  <option value="public">Public Parking</option>
                </select>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                Password
              </label>
              <div className="relative">
                <input
                  type={showPwd ? 'text' : 'password'}
                  required
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                  className="w-full px-3 pr-9 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
                />
                <button
                  type="button"
                  onClick={() => setShowPwd((v) => !v)}
                  className="absolute right-3 top-2.5 text-slate-400"
                >
                  {showPwd ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                Confirm Password
              </label>
              <input
                type={showPwd ? 'text' : 'password'}
                required
                value={form.confirm_password}
                onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
            </div>
          </div>

          <div className="space-y-1">
            <div className="flex gap-1">
              {[1, 2, 3, 4, 5].map((lvl) => (
                <div
                  key={lvl}
                  className={`h-1.5 flex-1 rounded-full ${
                    strengthScore >= lvl
                      ? strengthScore >= 4
                        ? 'bg-emerald-500'
                        : 'bg-amber-500'
                      : 'bg-slate-200 dark:bg-emerald-950'
                  }`}
                />
              ))}
            </div>
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              Use 8+ chars with uppercase, lowercase, number, and special character.
            </p>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-semibold text-sm transition"
          >
            {submitting ? 'Creating account...' : isHost ? 'Register as Host' : 'Create EV User Account'}
          </button>
        </form>

        <div className="text-center text-xs text-slate-500 dark:text-slate-400">
          Already have an account?{' '}
          <Link to="/login" className="text-emerald-600 dark:text-emerald-400 font-semibold hover:underline">
            Sign In
          </Link>
        </div>
      </div>
    </div>
  );
};

export const ForgotPasswordPage: React.FC = () => {
  const { showToast } = useToast();
  const [email, setEmail] = useState('');
  const [demoToken, setDemoToken] = useState<string | null>(null);
  const [manual, setManual] = useState(false);
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [localOnly, setLocalOnly] = useState(false);
  const [fromLink, setFromLink] = useState(() => !!new URLSearchParams(location.hash.slice(1)).get('token'));
  React.useEffect(() => {
    if (fromLink) window.history.replaceState({}, '', location.pathname);
    api
      .get('/status')
      .then((r) => setLocalOnly(!!r.data.account_links_local_only))
      .catch(() => {});
  }, [fromLink]);
  const [resetForm, setResetForm] = useState({
    token: new URLSearchParams(location.hash.slice(1)).get('token') || '',
    new_password: '',
    confirm_password: '',
  });
  const navigate = useNavigate();

  const requestReset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    try {
      const res = await authApi.forgotPassword(email);
      setSent(true);
      showToast(res.message, 'info');
      if (res.data?.reset_token_demo) {
        setDemoToken(res.data.reset_token_demo);
        setResetForm((f) => ({ ...f, token: res.data.reset_token_demo }));
      }
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  const completeReset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    try {
      if (resetForm.new_password !== resetForm.confirm_password) throw new Error('Passwords do not match.');
      await authApi.resetPassword({ ...resetForm, token: resetForm.token.trim() });
      showToast('Password reset successful! Sign in with your new password.', 'success');
      navigate('/login', { replace: true });
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-[78vh] flex items-center justify-center px-4 py-12">
      <div className="w-full max-w-md rounded-3xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-8 shadow-xl space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Reset Your Password</h1>
        {!manual && !fromLink && !demoToken && (
          <>
            <p className="text-sm text-slate-500">
              Request a private password reset link. It expires in 30 minutes.
            </p>
            <form onSubmit={requestReset} className="space-y-3">
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300">
                Account Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
              <button
                disabled={busy}
                type="submit"
                className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm"
              >
                {busy ? 'Sending…' : sent ? 'Send a new link' : 'Send reset link'}
              </button>
            </form>

            {sent && (
              <p role="status" className="text-sm">
                If this account exists, check your inbox and spam folder.
              </p>
            )}
            {localOnly && (
              <p className="text-sm text-amber-700 dark:text-amber-200">
                This link opens on the computer running EV Aggregator. Reading the email on a phone? Enter the
                private code on this computer instead.
              </p>
            )}
            <button
              type="button"
              className="text-sm font-semibold text-emerald-600 dark:text-emerald-300 underline"
              onClick={() => setManual(true)}
            >
              Enter reset code
            </button>
          </>
        )}
        {demoToken && (
          <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-700 dark:text-emerald-300 break-all">
            Demo reset link prepared. Enter a new password below.
          </div>
        )}

        {(manual || fromLink || demoToken) && (
          <>
            <form
              onSubmit={completeReset}
              className="space-y-3 pt-4 border-t border-slate-200 dark:border-emerald-900/60"
            >
              {manual && (
                <input
                  type="password"
                  autoComplete="one-time-code"
                  required
                  placeholder="Private reset code from email"
                  value={resetForm.token}
                  onChange={(e) => setResetForm({ ...resetForm, token: e.target.value })}
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
                />
              )}
              <input
                type="password"
                required
                placeholder="New strong password"
                value={resetForm.new_password}
                onChange={(e) => setResetForm({ ...resetForm, new_password: e.target.value })}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
              <input
                type="password"
                required
                placeholder="Confirm new password"
                value={resetForm.confirm_password}
                onChange={(e) => setResetForm({ ...resetForm, confirm_password: e.target.value })}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
              <button
                disabled={busy}
                type="submit"
                className="w-full py-2.5 rounded-xl bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 font-semibold text-sm"
              >
                {busy ? 'Saving…' : 'Confirm New Password'}
              </button>
            </form>
            <button
              type="button"
              className="text-sm underline"
              onClick={() => {
                setManual(false);
                setFromLink(false);
                setDemoToken(null);
                setSent(false);
                setResetForm({ token: '', new_password: '', confirm_password: '' });
              }}
            >
              Request a different link
            </button>
          </>
        )}
        <Link className="block text-sm font-semibold text-emerald-600 dark:text-emerald-300" to="/login">
          Back to sign in
        </Link>
      </div>
    </div>
  );
};

export const VerifyEmailPage = () => {
  const [message, setMessage] = useState('Confirm your EV Aggregator email address.');
  const token = new URLSearchParams(location.hash.slice(1)).get('token');
  return (
    <div className="max-w-md mx-auto p-8 space-y-4">
      <h1 className="text-2xl font-bold">Verify email</h1>
      <p role="status">{message}</p>
      {token && (
        <button
          className="bg-emerald-600 text-white rounded-xl px-4 py-2"
          onClick={async () => {
            try {
              await api.post('/auth/verify-email', { token });
              history.replaceState({}, '', location.pathname);
              setMessage('Email verified. You can return to your account.');
            } catch (e) {
              setMessage(extractErrorMessage(e));
            }
          }}
        >
          Verify this address
        </button>
      )}{' '}
      <Link to="/login">Sign in</Link>
    </div>
  );
};
