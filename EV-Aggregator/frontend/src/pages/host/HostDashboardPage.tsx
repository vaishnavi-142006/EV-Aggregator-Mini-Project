import React from 'react';
import { useAuth } from '../../context/AuthContext';
import { HostStationList } from '../../components/HostStations';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  PlugZap,
  IndianRupee,
  CalendarPlus,
  Zap,
  ShieldCheck,
  TrendingUp,
  Cpu,
  Star,
} from 'lucide-react';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { dashboardApi } from '../../services/endpoints';
import { EmptyState, LoadingSkeleton, StatusBadge } from '../../components/UIPrimitives';

export const HostDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const { data, isLoading, isError, refetch } = useQuery<any>({
    queryKey: ['host-dashboard', user?.id],
    refetchOnWindowFocus: true,
    queryFn: dashboardApi.host,
  });

  if (isLoading) return (
    <div className="space-y-6"><HostStationList /><LoadingSkeleton count={3} /></div>
  );
  if (isError) {
    return (
      <div className="space-y-6">
        <HostStationList />
        <EmptyState
        title="Unable to load host statistics"
        description="The backend took too long or returned an error. Click retry to fetch fresh data."
        action={
          <button
            type="button"
            onClick={() => refetch()}
            className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold"
          >
            Retry Dashboard
          </button>
        }
        />
      </div>
    );
  }

  const host = data?.host || {};
  const stats = data?.stats || {};
  const timeseries = data?.earnings_timeseries || [];
  const demand = data?.demand_preview;
  const pricingRecs = data?.smart_pricing_recommendations || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
              {host.business_name || 'Charging Host Dashboard'}
            </h1>
            <StatusBadge status={host.verification_status || 'not_submitted'} />
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {host.city} • Rating {Number(host.average_rating || 0).toFixed(1)} ({host.total_reviews || 0} reviews)
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/host/chargers/new"
            className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold"
          >
            + Add Charger
          </Link>
          <Link
            to="/host/bookings/requests"
            className="px-4 py-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 text-sm font-semibold"
          >
            Requests ({stats.pending_booking_requests ?? 0})
          </Link>
        </div>
      </div>

      {host.verification_status !== 'approved' && (
        <div className="rounded-2xl bg-amber-500/10 border border-amber-500/30 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="text-sm text-amber-800 dark:text-amber-200 flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 shrink-0" />
            <span>
              <strong>Verification Required:</strong> Only administrator-approved hosts can receive charging bookings. Current status: <strong>{host.verification_status}</strong>.
            </span>
          </div>
          <Link
            to="/host/verification"
            className="px-4 py-2 rounded-xl bg-amber-500 text-slate-950 text-xs font-bold shrink-0"
          >
            Complete Verification
          </Link>
        </div>
      )}

      <HostStationList verification={host.verification_status} />

      {/* KPIs */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { label: 'Total Chargers', value: `${stats.available_chargers ?? 0}/${stats.total_chargers ?? 0} Avail`, icon: <PlugZap className="w-5 h-5 text-emerald-400" /> },
          { label: 'Pending / Accepted', value: `${stats.pending_booking_requests ?? 0} / ${stats.accepted_bookings ?? 0}`, icon: <CalendarPlus className="w-5 h-5 text-emerald-400" /> },
          { label: "Today's Earnings", value: `₹${stats.today_earnings_inr ?? 0}`, icon: <IndianRupee className="w-5 h-5 text-emerald-400" /> },
          { label: 'Lifetime Net Profit', value: `₹${stats.lifetime_earnings_inr ?? 0}`, icon: <TrendingUp className="w-5 h-5 text-emerald-400" /> },
          { label: 'Monthly Earnings', value: `₹${stats.monthly_earnings_inr ?? 0}`, icon: <IndianRupee className="w-5 h-5 text-emerald-400" /> },
          { label: 'Energy Supplied', value: `${stats.total_energy_kwh ?? 0} kWh`, icon: <Zap className="w-5 h-5 text-emerald-400" /> },
          { label: 'Utilization Rate', value: `${stats.charger_utilization_pct ?? 0}%`, icon: <Cpu className="w-5 h-5 text-emerald-400" /> },
          { label: 'Customer Rating', value: `${Number(host.average_rating || 0).toFixed(1)} ★`, icon: <Star className="w-5 h-5 text-amber-400" /> },
        ].map((k) => (
          <div
            key={k.label}
            className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4"
          >
            <div className="w-9 h-9 rounded-xl bg-emerald-500/10 flex items-center justify-center mb-2">{k.icon}</div>
            <div className="text-lg font-bold text-slate-900 dark:text-white">{k.value}</div>
            <div className="text-xs text-slate-500 dark:text-slate-400">{k.label}</div>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-bold text-slate-900 dark:text-white">Revenue &amp; Net Profit Trend</h2>
            <Link to="/host/earnings" className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline">
              Full Report
            </Link>
          </div>
          <div className="h-56">
            {timeseries.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={timeseries}>
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area type="monotone" dataKey="gross_revenue_inr" stroke="#10b981" fill="#10b981" fillOpacity={0.2} name="Gross ₹" />
                  <Area type="monotone" dataKey="net_profit_inr" stroke="#34d399" fill="#34d399" fillOpacity={0.3} name="Net Profit ₹" />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-slate-500">
                Completed paid sessions will populate your revenue trend chart.
              </div>
            )}
          </div>
        </div>

        <div className="lg:col-span-6 rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="font-bold text-slate-900 dark:text-white">AI Demand Forecast ({demand?.city})</h2>
              <p className="text-[11px] text-slate-500">
                Peak hours: {(demand?.peak_demand_hours || []).join(', ')}
                {demand?.is_synthetic_dataset ? ' • Synthetic Demo Model' : ''}
              </p>
            </div>
            <Link to="/host/demand-prediction" className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline">
              Explore ML
            </Link>
          </div>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={demand?.hourly_forecast || []}>
                <XAxis dataKey="hour_label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area type="monotone" dataKey="predicted_sessions" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.2} name="Predicted Sessions" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Smart Pricing Preview */}
      {pricingRecs.length > 0 && (
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-bold text-slate-900 dark:text-white">Smart Pricing Recommendations</h2>
            <Link to="/host/pricing" className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline">
              Configure Dynamic Pricing
            </Link>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {pricingRecs.map((rec: any) => (
              <div key={rec.station_id} className="rounded-xl border border-slate-200 dark:border-emerald-900/60 p-4">
                <div className="font-semibold text-sm text-slate-900 dark:text-white">{rec.station_name}</div>
                <div className="text-xs text-slate-500 mt-1">
                  Current: ₹{rec.current_price_per_kwh}/kWh → Suggested:{' '}
                  <strong className="text-emerald-600 dark:text-emerald-400">₹{rec.suggested_price_per_kwh}/kWh</strong>
                </div>
                <p className="text-[11px] text-slate-500 mt-1.5">{rec.reasons?.[0]}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
