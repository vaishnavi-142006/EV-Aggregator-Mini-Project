import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, X, Play, StopCircle, RefreshCw, Zap } from 'lucide-react';
import { bookingApi, sessionApi } from '../../services/endpoints';
import { Booking, ChargingSession } from '../../types';
import { BatteryGauge, EmptyState, LoadingSkeleton, StatusBadge } from '../../components/UIPrimitives';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';

export const HostBookingsAndSessionsPage: React.FC<{
  mode: 'requests' | 'accepted' | 'sessions' | 'history';
}> = ({ mode }) => {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [remarksMap, setRemarksMap] = useState<Record<number, string>>({});
  const [busyBooking, setBusyBooking] = useState<{ id: number; action: 'accept' | 'reject' | 'start' } | null>(null);
  const [busySessionId, setBusySessionId] = useState<number | null>(null);

  const {
    data: bookings,
    isLoading: loadingBookings,
    isError: bookingsError,
    isFetching: fetchingBookings,
    refetch: refetchBookings,
  } = useQuery<Booking[]>({
    queryKey: ['host-bookings'],
    queryFn: () => bookingApi.hostList(),
    enabled: mode !== 'sessions',
    staleTime: 0,
    refetchOnMount: 'always',
  });

  const {
    data: sessions,
    isLoading: loadingSessions,
    isError: sessionsError,
    isFetching: fetchingSessions,
    refetch: refetchSessions,
  } = useQuery<ChargingSession[]>({
    queryKey: ['host-sessions'],
    queryFn: sessionApi.hostList,
    enabled: mode === 'sessions',
    staleTime: 0,
    refetchOnMount: 'always',
  });

  const pendingCount = (bookings || []).filter((b) => b.status === 'pending').length;
  const acceptedCount = (bookings || []).filter((b) => ['accepted', 'charging'].includes(b.status)).length;

  const handleDecision = async (id: number, action: 'accept' | 'reject') => {
    if (busyBooking) return;
    setBusyBooking({ id, action });
    try {
      const remark = remarksMap[id]?.trim();
      const updated =
        action === 'accept'
          ? await bookingApi.accept(id, remark || 'Welcome! Bay is ready.')
          : await bookingApi.reject(id, remark || 'Slot unavailable');
      queryClient.setQueryData<Booking[]>(['host-bookings'], (prev) =>
        prev ? prev.map((item) => (item.id === id ? updated : item)) : [updated]
      );
      showToast(
        action === 'accept'
          ? `Booking ${updated.booking_reference} accepted and EV user notified.`
          : `Booking ${updated.booking_reference} rejected and slot released.`,
        action === 'accept' ? 'success' : 'info'
      );
      queryClient.invalidateQueries({ queryKey: ['host-bookings'] });
      queryClient.invalidateQueries({ queryKey: ['host-dashboard'] });
      queryClient.invalidateQueries({ queryKey: ['my-bookings'] });
      queryClient.invalidateQueries({ queryKey: ['user-dashboard'] });
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
      queryClient.invalidateQueries({ queryKey: ['host-bookings'] });
    } finally {
      setBusyBooking(null);
    }
  };

  const handleStartSession = async (bookingId: number) => {
    if (busyBooking) return;
    setBusyBooking({ id: bookingId, action: 'start' });
    try {
      await sessionApi.start(bookingId);
      showToast('Charging session started!', 'success');
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['host-bookings'] }),
        queryClient.invalidateQueries({ queryKey: ['host-sessions'] }),
        queryClient.invalidateQueries({ queryKey: ['host-dashboard'] }),
      ]);
      navigate('/host/sessions/active');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setBusyBooking(null);
    }
  };

  const handleStopSession = async (sessionId: number) => {
    if (busySessionId) return;
    setBusySessionId(sessionId);
    try {
      await sessionApi.stop(sessionId);
      showToast('Session stopped and billed.', 'success');
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['host-sessions'] }),
        queryClient.invalidateQueries({ queryKey: ['host-bookings'] }),
        queryClient.invalidateQueries({ queryKey: ['host-dashboard'] }),
      ]);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setBusySessionId(null);
    }
  };

  const tabs = [
    { key: 'requests', label: mode !== 'sessions' ? `Pending Requests (${pendingCount})` : 'Pending Requests', to: '/host/bookings/requests' },
    { key: 'accepted', label: mode !== 'sessions' ? `Accepted (${acceptedCount})` : 'Accepted', to: '/host/bookings/accepted' },
    { key: 'sessions', label: 'Active Sessions', to: '/host/sessions/active' },
    { key: 'history', label: 'History', to: '/host/history' },
  ] as const;

  const headerTabs = (onRefresh: () => void, isRefreshing: boolean) => (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          {mode === 'requests'
            ? 'Pending Booking Requests'
            : mode === 'accepted'
              ? 'Accepted Bookings'
              : mode === 'sessions'
                ? 'Host Charging Sessions'
                : 'Host Charging History'}
        </h1>
        <button
          type="button"
          onClick={onRefresh}
          disabled={isRefreshing}
          className="self-start sm:self-auto px-3.5 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-white dark:bg-[#072217] text-xs font-semibold text-slate-700 dark:text-emerald-200 hover:bg-slate-50 dark:hover:bg-emerald-900/40 flex items-center gap-1.5 disabled:opacity-60"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin' : ''}`} />
          {isRefreshing ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>
      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => (
          <Link
            key={t.key}
            to={t.to}
            className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold transition-colors ${
              mode === t.key
                ? 'bg-emerald-600 text-white'
                : 'bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 text-slate-600 dark:text-slate-300 hover:border-emerald-500/60'
            }`}
          >
            {t.label}
          </Link>
        ))}
      </div>
    </div>
  );

  if (mode === 'sessions') {
    if (loadingSessions) return <LoadingSkeleton count={3} />;
    if (sessionsError) {
      return (
        <div className="space-y-6">
          {headerTabs(() => refetchSessions(), fetchingSessions)}
          <EmptyState
            title="Unable to load host charging sessions"
            description="Could not fetch sessions from the backend. Please try again."
            action={
              <button
                type="button"
                onClick={() => refetchSessions()}
                className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold"
              >
                Retry
              </button>
            }
          />
        </div>
      );
    }
    return (
      <div className="space-y-6">
        {headerTabs(() => refetchSessions(), fetchingSessions)}
        {!sessions?.length ? (
          <EmptyState title="No active or recent sessions" description="Accepted bookings started by you or the EV user appear here." />
        ) : (
          <div className="space-y-4">
            {sessions.map((s) => (
              <div key={s.id} className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-emerald-500">{s.session_code}</span>
                    <StatusBadge status={s.status} />
                  </div>
                  <div className="font-bold text-slate-900 dark:text-white">{s.station_name} • {s.vehicle_label}</div>
                  <div className="text-xs text-slate-500 dark:text-slate-400">
                    {s.billable_energy_kwh} kWh delivered • ₹{s.total_cost_inr} • {s.effective_power_kw} kW
                  </div>
                </div>
                <div className="flex items-center gap-4">
                  <BatteryGauge pct={Number(s.current_battery_pct)} charging={s.status === 'active'} />
                  {s.status === 'active' && (
                    <button
                      type="button"
                      disabled={busySessionId === s.id}
                      onClick={() => handleStopSession(s.id)}
                      className="px-3.5 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 disabled:opacity-60 text-white text-xs font-semibold flex items-center gap-1"
                    >
                      <StopCircle className="w-4 h-4" />
                      {busySessionId === s.id ? 'Stopping...' : 'Stop'}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (loadingBookings) return <LoadingSkeleton count={3} />;
  if (bookingsError) {
    return (
      <div className="space-y-6">
        {headerTabs(() => refetchBookings(), fetchingBookings)}
        <EmptyState
          title="Unable to load host bookings"
          description="Could not fetch booking requests from the backend. Please try again."
          action={
            <button
              type="button"
              onClick={() => refetchBookings()}
              className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold"
            >
              Retry
            </button>
          }
        />
      </div>
    );
  }

  const filtered = (bookings || []).filter((b) => {
    if (mode === 'requests') return b.status === 'pending';
    if (mode === 'accepted') return ['accepted', 'charging'].includes(b.status);
    return ['completed', 'paid', 'refunded', 'rejected', 'cancelled', 'expired'].includes(b.status);
  });

  return (
    <div className="space-y-6">
      {headerTabs(() => refetchBookings(), fetchingBookings)}
      {filtered.length === 0 ? (
        <EmptyState
          title="No bookings in this view"
          description={
            mode === 'requests'
              ? 'Pending EV driver booking requests awaiting your decision appear here.'
              : mode === 'accepted'
                ? 'Accepted bookings ready for charging appear here.'
                : 'Completed, paid, cancelled, or rejected bookings appear here.'
          }
        />
      ) : (
        <div className="space-y-4">
          {filtered.map((b) => {
            const isBusy = busyBooking?.id === b.id;
            return (
              <div key={b.id} className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-xs font-bold text-emerald-500">{b.booking_reference}</span>
                    <StatusBadge status={b.status} />
                  </div>
                  <div className="font-bold text-slate-900 dark:text-white">
                    {b.station_name} — {b.user_name || 'EV Driver'} ({b.vehicle_label})
                  </div>
                  <div className="text-xs text-slate-500 dark:text-slate-400">
                    {new Date(b.start_time).toLocaleString()} ({b.duration_minutes} min) • {b.connector_type} • Battery {b.initial_battery_pct}% → {b.target_battery_pct}% (~{b.estimated_energy_kwh} kWh) • Est. ₹{b.estimated_cost_inr}
                  </div>
                  {b.host_remarks && (
                    <div className="text-xs text-emerald-600 dark:text-emerald-300">Note: {b.host_remarks}</div>
                  )}
                </div>

                {mode === 'requests' && (
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      type="text"
                      placeholder="Optional remark..."
                      disabled={isBusy}
                      value={remarksMap[b.id] || ''}
                      onChange={(e) => setRemarksMap({ ...remarksMap, [b.id]: e.target.value })}
                      className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-xs text-slate-900 dark:text-white"
                    />
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleDecision(b.id, 'accept')}
                      className="px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 text-white text-xs font-semibold flex items-center gap-1"
                    >
                      <Check className="w-3.5 h-3.5" />
                      {isBusy && busyBooking?.action === 'accept' ? 'Accepting...' : 'Accept'}
                    </button>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleDecision(b.id, 'reject')}
                      className="px-3.5 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 disabled:opacity-60 text-white text-xs font-semibold flex items-center gap-1"
                    >
                      <X className="w-3.5 h-3.5" />
                      {isBusy && busyBooking?.action === 'reject' ? 'Rejecting...' : 'Reject'}
                    </button>
                  </div>
                )}

                {mode === 'accepted' && b.status === 'accepted' && (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleStartSession(b.id)}
                    className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 text-white text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Play className="w-3.5 h-3.5" />
                    {isBusy && busyBooking?.action === 'start' ? 'Starting...' : 'Confirm & Start Session'}
                  </button>
                )}

                {mode === 'accepted' && b.status === 'charging' && (
                  <Link
                    to="/host/sessions/active"
                    className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Zap className="w-3.5 h-3.5" /> View Active Session
                  </Link>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
