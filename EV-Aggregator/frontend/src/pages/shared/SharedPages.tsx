import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Star, Bell, User as UserIcon, Settings, HelpCircle, Flag } from 'lucide-react';
import { authApi, reviewApi, supportApi } from '../../services/endpoints';
import { useAuth } from '../../context/AuthContext';
import { useNotifications } from '../../context/NotificationContext';
import { useTheme } from '../../context/ThemeContext';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';
import { EVAssistantPanel } from '../../components/EVAssistantWidget';
import { ConfirmDialog, EmptyState, LoadingSkeleton, RatingStars, StatusBadge } from '../../components/UIPrimitives';

export const ReviewsPage: React.FC = () => {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ['my-reviews'], queryFn: reviewApi.mine });

  const [ratingMap, setRatingMap] = useState<Record<number, number>>({});
  const [commentMap, setCommentMap] = useState<Record<number, string>>({});

  if (isLoading) return <LoadingSkeleton count={3} />;

  const pending = data?.pending_reviews || [];
  const authored = data?.authored || [];
  const received = data?.received || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <Star className="w-6 h-6 text-amber-400" /> Verified Ratings &amp; Reviews
        </h1>
        <p className="text-sm text-slate-500">Reviews are enabled strictly for completed &amp; paid charging bookings.</p>
      </div>

      {pending.length > 0 && (
        <div className="space-y-3">
          <h2 className="font-bold text-slate-900 dark:text-white">Pending Reviews</h2>
          {pending.map((p: any) => (
            <div key={p.booking_id} className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="font-bold text-sm">{p.booking_reference} • {p.station_name || p.customer_name}</div>
                <RatingStars
                  rating={ratingMap[p.booking_id] || 5}
                  interactive
                  onChange={(val) => setRatingMap({ ...ratingMap, [p.booking_id]: val })}
                />
              </div>
              <textarea
                rows={2}
                placeholder="Share your charging experience..."
                value={commentMap[p.booking_id] || ''}
                onChange={(e) => setCommentMap({ ...commentMap, [p.booking_id]: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
              />
              <button
                type="button"
                onClick={async () => {
                  try {
                    await reviewApi.submit({
                      booking_id: p.booking_id,
                      rating: ratingMap[p.booking_id] || 5,
                      comment: commentMap[p.booking_id],
                    });
                    showToast('Thank you for your verified review!', 'success');
                    queryClient.invalidateQueries({ queryKey: ['my-reviews'] });
                  } catch (err) {
                    showToast(extractErrorMessage(err), 'error');
                  }
                }}
                className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold"
              >
                Submit Review
              </button>
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="space-y-3">
          <h2 className="font-bold text-slate-900 dark:text-white">Reviews You Received ({received.length})</h2>
          {received.length === 0 ? (
            <EmptyState title="No reviews received yet" description="Completed paid bookings can receive reviews." />
          ) : (
            received.map((r: any) => (
              <div key={r.id} className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm">{r.reviewer_name}</span>
                  <RatingStars rating={r.rating} />
                </div>
                <p className="text-xs text-slate-500">{r.comment}</p>
                <div className="flex justify-between items-center pt-1 text-[11px] text-slate-400">
                  <span>{r.booking_reference}</span>
                  <button
                    type="button"
                    onClick={async () => {
                      await reviewApi.report(r.id, 'Flagged by recipient');
                      showToast('Review reported for moderation', 'info');
                    }}
                    className="text-rose-500 inline-flex items-center gap-1"
                  >
                    <Flag className="w-3 h-3" /> Report
                  </button>
                </div>
              </div>
            ))
          )}
        </div>

        <div className="space-y-3">
          <h2 className="font-bold text-slate-900 dark:text-white">Reviews You Submitted ({authored.length})</h2>
          {authored.length === 0 ? (
            <EmptyState title="No submitted reviews yet" description="Rate a completed session above." />
          ) : (
            authored.map((r: any) => (
              <div key={r.id} className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm">{r.station_name}</span>
                  <RatingStars rating={r.rating} />
                </div>
                <p className="text-xs text-slate-500">{r.comment}</p>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};

export const NotificationsPage: React.FC = () => {
  const { items, unreadCount, soundEnabled, markRead, markAllRead, clearAll, toggleSound } = useNotifications();
  return (
    <div className="max-w-3xl space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Bell className="w-6 h-6 text-emerald-500" /> Notifications ({unreadCount} unread)
          </h1>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={toggleSound} className="px-3 py-1.5 rounded-xl border text-xs font-semibold">
            Sound: {soundEnabled ? 'ON' : 'OFF'}
          </button>
          <button type="button" onClick={markAllRead} className="px-3 py-1.5 rounded-xl bg-emerald-600 text-white text-xs font-semibold">
            Mark All Read
          </button>
          <button type="button" onClick={clearAll} className="px-3 py-1.5 rounded-xl border border-rose-500/40 text-rose-500 text-xs font-semibold">
            Clear All
          </button>
        </div>
      </div>

      {items.length === 0 ? (
        <EmptyState title="All caught up" description="Real-time WebSocket and persistent notifications appear here." />
      ) : (
        <div className="space-y-2.5">
          {items.map((n) => (
            <div
              key={n.id}
              onClick={() => !n.is_read && markRead(n.id)}
              className={`rounded-2xl border p-4 cursor-pointer transition ${
                n.is_read
                  ? 'bg-white dark:bg-[#072217] border-slate-200 dark:border-emerald-900/60 opacity-75'
                  : 'bg-emerald-50/70 dark:bg-emerald-950/70 border-emerald-500/40'
              }`}
            >
              <div className="flex justify-between items-center">
                <span className="font-bold text-sm text-emerald-700 dark:text-emerald-300">{n.title}</span>
                <span className="text-[11px] text-slate-400">{new Date(n.created_at).toLocaleString()}</span>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">{n.message}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export const ProfilePage: React.FC = () => {
  const { user, refreshUser } = useAuth();
  const { showToast } = useToast();
  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    phone: user?.phone || '',
    city: user?.city || '',
    state: user?.state || '',
    address: user?.address || '',
    preferred_language: user?.preferred_language || 'en',
  });

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await authApi.updateProfile(form);
      await refreshUser();
      showToast('Profile saved!', 'success');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
        <UserIcon className="w-6 h-6 text-emerald-500" /> My Profile
      </h1>
      <form onSubmit={handleSave} className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} placeholder="Full Name" className="px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm" />
          <input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} placeholder="Phone" className="px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm" />
          <input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} placeholder="City" className="px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm" />
          <input value={form.state} onChange={(e) => setForm({ ...form, state: e.target.value })} placeholder="State" className="px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm" />
        </div>
        <select value={form.preferred_language} onChange={(e) => setForm({ ...form, preferred_language: e.target.value as any })} className="px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm">
          <option value="en">English</option>
          <option value="kn">ಕನ್ನಡ (Kannada)</option>
          <option value="hi">हिंदी (Hindi)</option>
        </select>
        <textarea rows={2} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} placeholder="Address" className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm" />
        <button type="submit" className="px-5 py-2.5 rounded-xl bg-emerald-600 text-white text-sm font-semibold">
          Save Profile
        </button>
      </form>
    </div>
  );
};

export const SettingsPage: React.FC = () => {
  const { theme, toggleTheme } = useTheme();
  const { logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [pwdForm, setPwdForm] = useState({ current_password: '', new_password: '', confirm_password: '' });
  const [confirmDeactivate, setConfirmDeactivate] = useState(false);

  const changePwd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await authApi.changePassword(pwdForm);
      showToast('Password updated successfully!', 'success');
      setPwdForm({ current_password: '', new_password: '', confirm_password: '' });
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
        <Settings className="w-6 h-6 text-emerald-500" /> Account &amp; Security Settings
      </h1>

      <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 flex items-center justify-between">
        <div>
          <h2 className="font-bold text-sm">Appearance Theme</h2>
          <p className="text-xs text-slate-500">Current: {theme === 'dark' ? 'Dark Emerald' : 'Clean Light'}</p>
        </div>
        <button type="button" onClick={toggleTheme} className="px-4 py-2 rounded-xl border border-emerald-500/40 text-xs font-semibold">
          Switch Theme
        </button>
      </div>

      <form onSubmit={changePwd} className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-3">
        <h2 className="font-bold text-sm">Change Password</h2>
        <input type="password" required placeholder="Current Password" value={pwdForm.current_password} onChange={(e) => setPwdForm({ ...pwdForm, current_password: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm" />
        <input type="password" required placeholder="New Strong Password" value={pwdForm.new_password} onChange={(e) => setPwdForm({ ...pwdForm, new_password: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm" />
        <input type="password" required placeholder="Confirm New Password" value={pwdForm.confirm_password} onChange={(e) => setPwdForm({ ...pwdForm, confirm_password: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm" />
        <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold">
          Update Password
        </button>
      </form>

      <div className="rounded-2xl bg-rose-500/5 border border-rose-500/30 p-6 flex items-center justify-between">
        <div>
          <h2 className="font-bold text-sm text-rose-600 dark:text-rose-300">Deactivate Account</h2>
          <p className="text-xs text-slate-500">Disable login and revoke all refresh sessions.</p>
        </div>
        <button type="button" onClick={() => setConfirmDeactivate(true)} className="px-4 py-2 rounded-xl bg-rose-600 text-white text-xs font-semibold">
          Deactivate
        </button>
      </div>

      <ConfirmDialog
        open={confirmDeactivate}
        title="Deactivate Your Account?"
        message="You will be signed out immediately and cannot log in until reactivated by an administrator."
        confirmLabel="Deactivate Account"
        danger
        onConfirm={async () => {
          await authApi.deactivate();
          await logout();
          navigate('/');
        }}
        onCancel={() => setConfirmDeactivate(false)}
      />
    </div>
  );
};

export const SupportPage: React.FC = () => {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const { data: tickets } = useQuery({ queryKey: ['my-tickets'], queryFn: supportApi.list });
  const [form, setForm] = useState({ subject: '', category: 'technical', description: '' });

  const submitTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await supportApi.create(form);
      showToast('Support ticket submitted!', 'success');
      setForm({ subject: '', category: 'technical', description: '' });
      queryClient.invalidateQueries({ queryKey: ['my-tickets'] });
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  return (
    <div className="max-w-3xl space-y-6">
      <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
        <HelpCircle className="w-6 h-6 text-emerald-500" /> Help &amp; Support
      </h1>
      <form onSubmit={submitTicket} className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <input required placeholder="Subject" value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} className="sm:col-span-2 px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm" />
          <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm">
            <option value="booking">Booking</option>
            <option value="payment">Payment</option>
            <option value="technical">Technical</option>
            <option value="safety">Safety</option>
            <option value="other">Other</option>
          </select>
        </div>
        <textarea required rows={3} placeholder="Describe your issue..." value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm" />
        <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold">
          Submit Ticket
        </button>
      </form>

      <div className="space-y-3">
        {(tickets || []).map((t: any) => (
          <div key={t.id} className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
            <div className="flex justify-between items-center">
              <span className="font-bold text-sm">{t.subject}</span>
              <StatusBadge status={t.status} />
            </div>
            <p className="text-xs text-slate-500 mt-1">{t.description}</p>
            {t.admin_response && (
              <p className="text-xs text-emerald-600 dark:text-emerald-300 mt-2">Admin Response: {t.admin_response}</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

export const AssistantPage: React.FC = () => (
  <div className="max-w-4xl mx-auto space-y-4">
    <div>
      <h1 className="text-2xl font-bold text-slate-900 dark:text-white">EV Assistant (RAG + Live Data)</h1>
      <p className="text-sm text-slate-500">
        Powered by ChromaDB knowledge retrieval and role-authorized backend queries in English, Kannada, and Hindi.
      </p>
    </div>
    <EVAssistantPanel embedded />
  </div>
);
