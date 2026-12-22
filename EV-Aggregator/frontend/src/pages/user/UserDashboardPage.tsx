import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Zap,
  Car,
  IndianRupee,
  Leaf,
  CalendarCheck,
  Sparkles,
  MapPin,
  ArrowRight,
  Calculator,
} from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { DriverStations } from '../../components/DriverStations';
import { dashboardApi, energyApi } from '../../services/endpoints';
import { useAuth } from '../../context/AuthContext';
import { BatteryGauge, EmptyState, LoadingSkeleton, StatusBadge } from '../../components/UIPrimitives';
import { StationCard } from '../../components/StationCard';

export const UserDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const navigate = useNavigate();

  const { data, isLoading, isError, refetch } = useQuery<any>({
    queryKey: ['user-dashboard', user?.id],
    refetchOnWindowFocus: true,
    queryFn: dashboardApi.user,
  });

  const { data: energyData } = useQuery<any>({
    queryKey: ['user-energy-daily'],
    queryFn: () => energyApi.user('daily'),
  });

  if (isLoading) return <LoadingSkeleton count={5} />;
  if (isError) {
    return (
      <div className="space-y-6">
      <DriverStations />
      <EmptyState
        title="Unable to load EV User Dashboard"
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

  const pv = data?.primary_vehicle;
  const stats = data?.stats || {};
  const activeSess = data?.active_session;
  const upcoming = data?.upcoming_bookings || [];
  const nearby = data?.nearby_stations || [];
  const recs = data?.recommended_stations || [];
  const txs = data?.recent_transactions || [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Welcome, {user?.full_name}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Your EV charging, vehicle battery readiness, and clean energy summary.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/user/chargers"
            className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold transition"
          >
            Find Chargers
          </Link>
          <Link
            to="/user/recommendations"
            className="px-4 py-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 text-sm font-semibold flex items-center gap-1.5"
          >
            <Sparkles className="w-4 h-4" /> Smart Recommendations
          </Link>
          <Link
            to="/user/calculator"
            className="px-4 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 text-slate-700 dark:text-slate-200 text-sm font-medium flex items-center gap-1.5"
          >
            <Calculator className="w-4 h-4" /> Cost Calculator
          </Link>
        </div>
      </div>

      {/* Active Charging Session Alert */}
      {activeSess && (
        <div className="rounded-2xl bg-gradient-to-r from-emerald-900 to-emerald-800 text-white p-5 border border-emerald-400/30 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="text-xs uppercase tracking-wider text-emerald-300 font-semibold flex items-center gap-1.5">
              <Zap className="w-4 h-4 animate-pulse" /> Active Charging Session (Simulated)
            </div>
            <div className="text-lg font-bold">
              {activeSess.station_name} • {activeSess.current_battery_pct}% / {activeSess.target_battery_pct}%
            </div>
            <div className="text-xs text-emerald-100/80">
              {activeSess.billable_energy_kwh} kWh delivered • Current Cost: ₹{activeSess.total_cost_inr}
            </div>
          </div>
          <Link
            to={`/user/sessions/${activeSess.id}`}
            className="px-4 py-2.5 rounded-xl bg-white text-emerald-950 font-semibold text-sm hover:bg-emerald-100 transition"
          >
            Monitor Live Session
          </Link>
        </div>
      )}

      {/* Primary Vehicle + KPI Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5 rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 flex flex-col justify-between">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400 flex items-center gap-1.5">
              <Car className="w-4 h-4" /> Primary Registered EV
            </span>
            <Link to="/user/vehicles" className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline">
              Manage Vehicles
            </Link>
          </div>
          {pv ? (
            <div className="space-y-4">
              <div>
                <h2 className="text-lg font-bold text-slate-900 dark:text-white">{pv.label}</h2>
                <p className="text-xs text-slate-500 dark:text-slate-400 capitalize">
                  {pv.category} • {pv.battery_capacity_kwh} kWh • Connectors: {pv.supported_connectors}
                </p>
              </div>
              <div className="flex items-center justify-between gap-4">
                <BatteryGauge pct={pv.current_battery_pct} />
                <div className="text-right">
                  <div className="text-xs text-slate-500 dark:text-slate-400">Est. Remaining Range</div>
                  <div className="text-xl font-bold text-emerald-600 dark:text-emerald-400">
                    {pv.estimated_remaining_range_km} km
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <EmptyState
              title="No EV Registered"
              description="Add your electric vehicle to unlock compatibility filters and personalized cost estimates."
              action={
                <Link to="/user/vehicles" className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold">
                  Add Vehicle
                </Link>
              }
            />
          )}
        </div>

        <div className="lg:col-span-7 grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            { label: 'Charging Sessions', value: stats.total_sessions ?? 0, icon: <Zap className="w-5 h-5 text-emerald-400" /> },
            { label: 'Energy Consumed', value: `${stats.total_energy_kwh ?? 0} kWh`, icon: <CalendarCheck className="w-5 h-5 text-emerald-400" /> },
            { label: 'Total Spent', value: `₹${stats.total_spent_inr ?? 0}`, icon: <IndianRupee className="w-5 h-5 text-emerald-400" /> },
            { label: 'CO₂ Saved', value: `${stats.carbon_saved_kg ?? 0} kg`, icon: <Leaf className="w-5 h-5 text-emerald-400" /> },
          ].map((kpi) => (
            <div
              key={kpi.label}
              className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4 flex flex-col justify-between"
            >
              <div className="w-9 h-9 rounded-xl bg-emerald-500/10 flex items-center justify-center mb-3">
                {kpi.icon}
              </div>
              <div>
                <div className="text-xl font-bold text-slate-900 dark:text-white">{kpi.value}</div>
                <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{kpi.label}</div>
              </div>
            </div>
          ))}
        </div>
      </div>

      <DriverStations />

      {/* Upcoming Bookings + Energy Chart */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-bold text-slate-900 dark:text-white">Upcoming Bookings</h2>
            <Link to="/user/bookings" className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline flex items-center gap-1">
              All Bookings <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          {upcoming.length === 0 ? (
            <EmptyState
              title="No upcoming bookings"
              description="Reserve a verified charger slot to get started."
              action={
                <Link to="/user/chargers" className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold">
                  Browse Chargers
                </Link>
              }
            />
          ) : (
            <div className="space-y-3">
              {upcoming.map((b: any) => (
                <div
                  key={b.id}
                  className="rounded-xl border border-slate-200 dark:border-emerald-900/60 p-3.5 flex items-center justify-between gap-3"
                >
                  <div>
                    <div className="font-semibold text-sm text-slate-900 dark:text-white">{b.station_name}</div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">
                      {b.booking_reference} • {new Date(b.start_time).toLocaleString()} • ₹{b.estimated_cost_inr}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={b.status} />
                    {b.status === 'accepted' && (
                      <button
                        type="button"
                        onClick={() => navigate('/user/bookings')}
                        className="px-2.5 py-1 rounded-lg bg-emerald-600 text-white text-xs font-semibold"
                      >
                        Start
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-6 rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-bold text-slate-900 dark:text-white">Energy &amp; Carbon Savings History</h2>
            <span className="text-xs text-slate-500 dark:text-slate-400">kWh / Session Day</span>
          </div>
          <div className="h-56">
            {energyData?.timeseries?.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={energyData.timeseries}>
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="solar_kwh" stackId="a" fill="#f59e0b" name="Solar kWh" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="grid_kwh" stackId="a" fill="#10b981" name="Grid kWh" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-sm text-slate-500">
                Complete a charging session to visualize your energy mix.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recommended Stations */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-emerald-500" /> Top Recommended Chargers for You
          </h2>
          <Link to="/user/recommendations" className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 hover:underline">
            See Scoring Breakdown
          </Link>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {(recs.length ? recs.map((r: any) => r.station) : nearby).slice(0, 3).map((st: any) => (
            <StationCard
              key={st.id}
              station={st}
              showFavorite={false}
              onBook={(s) => navigate(`/user/book/${s.id}`)}
            />
          ))}
        </div>
      </div>

      {/* Recent Transactions */}
      <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-bold text-slate-900 dark:text-white">Recent Transactions</h2>
          <Link to="/user/transactions" className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline">
            View All
          </Link>
        </div>
        {txs.length === 0 ? (
          <p className="text-sm text-slate-500">No payment transactions yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-emerald-900/60">
                <tr>
                  <th className="py-2 pr-3">Transaction</th>
                  <th className="py-2 pr-3">Station</th>
                  <th className="py-2 pr-3">Energy</th>
                  <th className="py-2 pr-3">Amount</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-emerald-900/50">
                {txs.map((t: any) => (
                  <tr key={t.id}>
                    <td className="py-2.5 pr-3 font-mono text-xs">{t.transaction_id}</td>
                    <td className="py-2.5 pr-3">{t.station_name}</td>
                    <td className="py-2.5 pr-3">{t.energy_kwh} kWh</td>
                    <td className="py-2.5 pr-3 font-semibold">₹{t.gross_amount_inr}</td>
                    <td className="py-2.5"><StatusBadge status={t.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
