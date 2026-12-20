import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Zap, StopCircle, FastForward, CreditCard, Info } from 'lucide-react';
import { sessionApi } from '../../services/endpoints';
import { ChargingSession } from '../../types';
import { BatteryGauge, EmptyState, LoadingSkeleton, StatusBadge } from '../../components/UIPrimitives';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage, api } from '../../services/api';

function formatSeconds(sec: number): string {
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
}

export const ActiveSessionPage: React.FC = () => {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [liveSession, setLiveSession] = useState<ChargingSession | null>(null);

  const { data: sessions, isLoading } = useQuery<ChargingSession[]>({
    queryKey: ['my-sessions'],
    queryFn: sessionApi.mine,
  });

  const { data: demo } = useQuery({
    queryKey: ['demo-mode'],
    queryFn: async () => !!(await api.get('/status')).data.demo_mode,
  });
  const targetId = sessionId
    ? Number(sessionId)
    : sessions?.find((s) => s.status === 'active')?.id || sessions?.[0]?.id;

  useEffect(() => {
    if (!targetId) return;
    let active = true;
    const fetchOnce = () => {
      sessionApi
        .get(targetId)
        .then((s) => {
          if (active) setLiveSession(s);
        })
        .catch(() => {});
    };
    fetchOnce();

    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    let ws: WebSocket;
    let retry: number;
    const connect = () => {
      if (!active) return;
      ws = new WebSocket(proto + '//' + window.location.host + '/ws/sessions/' + targetId);
      ws.onmessage = (evt) => {
        try {
          const msg = JSON.parse(evt.data);
          if (active && msg.type === 'session_update' && msg.data) setLiveSession(msg.data);
        } catch {
          /* ignore unrelated messages */
        }
      };
      ws.onclose = () => {
        if (active) retry = window.setTimeout(connect, 8000);
      };
    };
    connect();
    const timer = window.setInterval(fetchOnce, 4000);
    return () => {
      active = false;
      clearInterval(timer);
      clearTimeout(retry);
      ws.close();
    };
  }, [targetId]);

  const handleFastForward = async (minutes: number) => {
    if (!liveSession) return;
    try {
      const updated = await sessionApi.fastForward(liveSession.id, minutes);
      setLiveSession(updated);
      showToast(`Simulated +${minutes} minutes of charging.`, 'info');
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const handleStop = async () => {
    if (!liveSession) return;
    try {
      const updated = await sessionApi.stop(liveSession.id);
      setLiveSession(updated);
      showToast('Charging session completed!', 'success');
      queryClient.invalidateQueries({ queryKey: ['my-sessions'] });
      queryClient.invalidateQueries({ queryKey: ['my-bookings'] });
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  if (isLoading) return <LoadingSkeleton count={3} />;
  if (!liveSession) {
    return (
      <EmptyState
        title="No Charging Sessions Found"
        description="Accept a booking and click Start Charging from My Bookings to begin a simulated charging session."
        action={
          <button
            type="button"
            onClick={() => navigate('/user/bookings')}
            className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold"
          >
            Go to My Bookings
          </button>
        }
      />
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="rounded-xl bg-amber-500/10 border border-amber-500/30 px-4 py-3 text-xs text-amber-800 dark:text-amber-200 flex items-center gap-2">
        <Info className="w-4 h-4 shrink-0" />
        <span>
          <strong>Academic Charging Simulation Engine:</strong> Session telemetry is simulated by the
          backend (`hardware_source: {liveSession.hardware_source}`) and persisted in the database across
          refreshes.
        </span>
      </div>

      <div className="rounded-3xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 sm:p-8 shadow-lg space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400">
                {liveSession.session_code}
              </span>
              <StatusBadge status={liveSession.status} />
            </div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white mt-1">
              {liveSession.station_name}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Vehicle: {liveSession.vehicle_label} ({liveSession.battery_capacity_kwh} kWh) • Booking:{' '}
              {liveSession.booking_reference}
            </p>
          </div>
          <BatteryGauge
            pct={Number(liveSession.current_battery_pct)}
            charging={liveSession.status === 'active'}
          />
        </div>

        {/* Progress Bar */}
        <div className="space-y-2">
          <div className="flex justify-between text-xs font-medium text-slate-600 dark:text-slate-300">
            <span>Initial: {liveSession.initial_battery_pct}%</span>
            <span>
              Current: {liveSession.current_battery_pct}% ({liveSession.progress_pct}% of goal)
            </span>
            <span>Target: {liveSession.target_battery_pct}%</span>
          </div>
          <div className="w-full h-4 rounded-full bg-slate-200 dark:bg-emerald-950 overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-emerald-600 to-emerald-400 transition-all duration-500"
              style={{ width: `${liveSession.progress_pct}%` }}
            />
          </div>
        </div>

        {/* Telemetry Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div className="rounded-2xl bg-slate-50 dark:bg-emerald-950/60 p-4 border border-slate-200/70 dark:border-emerald-900/60">
            <div className="text-xs text-slate-500">Charging Power</div>
            <div className="text-xl font-bold text-slate-900 dark:text-white mt-1 flex items-center gap-1">
              <Zap className="w-4 h-4 text-emerald-500" /> {liveSession.effective_power_kw} kW
            </div>
          </div>
          <div className="rounded-2xl bg-slate-50 dark:bg-emerald-950/60 p-4 border border-slate-200/70 dark:border-emerald-900/60">
            <div className="text-xs text-slate-500">Billable Energy</div>
            <div className="text-xl font-bold text-slate-900 dark:text-white mt-1">
              {liveSession.billable_energy_kwh} kWh
            </div>
          </div>
          <div className="rounded-2xl bg-slate-50 dark:bg-emerald-950/60 p-4 border border-slate-200/70 dark:border-emerald-900/60">
            <div className="text-xs text-slate-500">Elapsed / Remaining</div>
            <div className="text-base font-bold text-slate-900 dark:text-white mt-1 font-mono">
              {formatSeconds(liveSession.elapsed_seconds)}
            </div>
            <div className="text-[11px] text-slate-500">
              Rem: ~{Math.ceil(liveSession.remaining_estimated_seconds / 60)} min
            </div>
          </div>
          <div className="rounded-2xl bg-emerald-500/10 p-4 border border-emerald-500/30">
            <div className="text-xs text-emerald-700 dark:text-emerald-300">Live Billing Cost</div>
            <div className="text-xl font-bold text-emerald-700 dark:text-emerald-300 mt-1">
              ₹{liveSession.total_cost_inr}
            </div>
            <div className="text-[11px] text-emerald-600/80 dark:text-emerald-300/80">
              CO₂ saved: {liveSession.carbon_saved_kg} kg
            </div>
          </div>
        </div>

        {/* Actions */}
        <div className="flex flex-wrap items-center gap-3 pt-2">
          {liveSession.status === 'active' && (
            <>
              {demo && (
                <>
                  <button
                    type="button"
                    onClick={() => handleFastForward(15)}
                    className="px-4 py-2.5 rounded-xl border border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 text-xs font-semibold flex items-center gap-1.5"
                  >
                    <FastForward className="w-4 h-4" /> Demo: +15 min
                  </button>
                  <button
                    type="button"
                    onClick={() => handleFastForward(45)}
                    className="px-4 py-2.5 rounded-xl border border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 text-xs font-semibold flex items-center gap-1.5"
                  >
                    <FastForward className="w-4 h-4" /> Demo: +45 min
                  </button>
                </>
              )}
              <button
                type="button"
                onClick={handleStop}
                className="ml-auto px-5 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-sm font-semibold flex items-center gap-2"
              >
                <StopCircle className="w-4 h-4" /> Stop Charging
              </button>
            </>
          )}

          {liveSession.status === 'completed' && liveSession.payment_status !== 'completed' && (
            <button
              type="button"
              onClick={() => navigate(`/user/payments?bookingId=${liveSession.booking_id}`)}
              className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold flex items-center gap-2"
            >
              <CreditCard className="w-4 h-4" /> Proceed to Payment (₹{liveSession.total_cost_inr})
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
