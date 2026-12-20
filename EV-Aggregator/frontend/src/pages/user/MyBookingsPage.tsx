import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Play, XCircle, CreditCard, MapPin } from 'lucide-react';
import { bookingApi, sessionApi } from '../../services/endpoints';
import { Booking } from '../../types';
import { ConfirmDialog, EmptyState, LoadingSkeleton, StatusBadge } from '../../components/UIPrimitives';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';

export const MyBookingsPage: React.FC<{ historyOnly?: boolean }> = ({ historyOnly = false }) => {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [cancelTarget, setCancelTarget] = useState<Booking | null>(null);
  const [busyBookingId, setBusyBookingId] = useState<number | null>(null);

  const { data: bookings, isLoading, isError, refetch } = useQuery<Booking[]>({
    queryKey: ['my-bookings', statusFilter],
    queryFn: () => bookingApi.mine(statusFilter || undefined),
    staleTime: 0,
    refetchOnMount: 'always',
  });

  const filtered = (bookings || []).filter((b) =>
    historyOnly ? ['completed', 'paid', 'refunded', 'cancelled', 'rejected', 'expired'].includes(b.status) : true
  );

  const handleStartCharging = async (bookingId: number) => {
    if (busyBookingId) return;
    setBusyBookingId(bookingId);
    try {
      const sess = await sessionApi.start(bookingId);
      showToast('Simulated charging session started!', 'success');
      queryClient.invalidateQueries({ queryKey: ['my-bookings'] });
      queryClient.invalidateQueries({ queryKey: ['user-dashboard'] });
      navigate(`/user/sessions/${sess.id}`);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setBusyBookingId(null);
    }
  };

  const handleCancelConfirm = async () => {
    if (!cancelTarget || busyBookingId) return;
    setBusyBookingId(cancelTarget.id);
    try {
      await bookingApi.cancel(cancelTarget.id, 'Cancelled by user');
      showToast('Booking cancelled and slot released', 'info');
      queryClient.invalidateQueries({ queryKey: ['my-bookings'] });
      queryClient.invalidateQueries({ queryKey: ['user-dashboard'] });
      queryClient.invalidateQueries({ queryKey: ['station-slots'] });
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setBusyBookingId(null);
      setCancelTarget(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            {historyOnly ? 'Charging & Booking History' : 'My Bookings'}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Track reservations, start accepted charging sessions, or proceed to payment.
          </p>
        </div>
        {!historyOnly && (
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-white dark:bg-[#072217] text-sm text-slate-900 dark:text-white"
          >
            <option value="">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="accepted">Accepted</option>
            <option value="charging">Charging</option>
            <option value="completed">Completed</option>
            <option value="paid">Paid</option>
            <option value="cancelled">Cancelled</option>
          </select>
        )}
      </div>

      {isLoading ? (
        <LoadingSkeleton count={4} />
      ) : isError ? (
        <EmptyState
          title="Unable to load your bookings"
          description="Could not fetch bookings from the backend. Please try again."
          action={
            <button
              type="button"
              onClick={() => refetch()}
              className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold"
            >
              Retry
            </button>
          }
        />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No bookings found"
          description="Discover nearby chargers and reserve your first charging slot."
          action={
            <button
              type="button"
              onClick={() => navigate('/user/chargers')}
              className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold"
            >
              Find Chargers
            </button>
          }
        />
      ) : (
        <div className="space-y-4">
          {filtered.map((b) => (
            <div
              key={b.id}
              className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
            >
              <div className="space-y-1.5">
                <div className="flex items-center gap-2.5 flex-wrap">
                  <span className="font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400">
                    {b.booking_reference}
                  </span>
                  <StatusBadge status={b.status} />
                  <span className="text-xs text-slate-500">
                    {b.vehicle_label} • {b.connector_type}
                  </span>
                </div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">{b.station_name}</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1">
                  <MapPin className="w-3.5 h-3.5 text-emerald-500" /> {b.station_address}
                </p>
                <p className="text-xs text-slate-600 dark:text-slate-300">
                  Window: {new Date(b.start_time).toLocaleString()} ({b.duration_minutes} min) • Agreed Rate: ₹{b.agreed_price_per_kwh}/kWh • Est. ₹{b.estimated_cost_inr}
                </p>
                {b.host_remarks && (
                  <p className="text-xs text-emerald-700 dark:text-emerald-300">Host note: {b.host_remarks}</p>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {b.status === 'accepted' && <button type="button" className="rounded-xl bg-emerald-700 px-3 py-2 text-sm text-white" onClick={()=>navigate('/user/map?station='+b.station_id)}>Directions</button>}
                {b.status === 'accepted' && (
                  <button
                    type="button"
                    disabled={busyBookingId === b.id}
                    onClick={() => handleStartCharging(b.id)}
                    className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-60 text-white text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Play className="w-3.5 h-3.5" />
                    {busyBookingId === b.id ? 'Starting...' : 'Start Charging'}
                  </button>
                )}
                {b.status === 'charging' && b.session_id && (
                  <button
                    type="button"
                    onClick={() => navigate(`/user/sessions/${b.session_id}`)}
                    className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 text-xs font-semibold"
                  >
                    Live Session
                  </button>
                )}
                {b.status === 'completed' && (
                  <button
                    type="button"
                    onClick={() => navigate(`/user/payments?bookingId=${b.id}`)}
                    className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1.5"
                  >
                    <CreditCard className="w-3.5 h-3.5" /> Pay Now
                  </button>
                )}
                {['pending', 'accepted'].includes(b.status) && (
                  <button
                    type="button"
                    disabled={busyBookingId === b.id}
                    onClick={() => setCancelTarget(b)}
                    className="px-3.5 py-2 rounded-xl border border-rose-500/40 text-rose-600 dark:text-rose-300 hover:bg-rose-500/10 disabled:opacity-60 text-xs font-semibold flex items-center gap-1"
                  >
                    <XCircle className="w-3.5 h-3.5" /> Cancel
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Cancel Charging Booking?"
        message={`Cancel booking ${cancelTarget?.booking_reference}? The reserved slot will be released immediately.`}
        confirmLabel="Yes, Cancel Booking"
        danger
        onConfirm={handleCancelConfirm}
        onCancel={() => setCancelTarget(null)}
      />
    </div>
  );
};
