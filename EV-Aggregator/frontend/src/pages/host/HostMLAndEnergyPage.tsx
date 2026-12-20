import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Cpu, RefreshCw, Sun, Leaf, Info } from 'lucide-react';
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { energyApi, mlApi } from '../../services/endpoints';
import { LoadingSkeleton } from '../../components/UIPrimitives';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';

export const HostMLAndEnergyPage: React.FC<{
  mode: 'ml' | 'energy' | 'solar';
}> = ({ mode }) => {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [city, setCity] = useState('Davanagere');
  const [chargerType, setChargerType] = useState<'AC' | 'DC'>('AC');
  const [period, setPeriod] = useState<'daily' | 'weekly' | 'monthly'>('daily');
  const [retraining, setRetraining] = useState(false);

  const { data: forecast, isLoading: loadingML } = useQuery({
    queryKey: ['ml-forecast', city, chargerType],
    queryFn: () => mlApi.forecast({ city, charger_type: chargerType }),
    enabled: mode === 'ml',
  });

  const { data: energyData, isLoading: loadingEnergy } = useQuery({
    queryKey: ['host-energy', period],
    queryFn: () => energyApi.host(period),
    enabled: mode !== 'ml',
  });

  if (mode === 'ml') {
    if (loadingML) return <LoadingSkeleton count={3} />;
    const ev = forecast?.evaluation || {};

    return (
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Cpu className="w-6 h-6 text-emerald-500" /> ML Charging Demand Prediction
            </h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Time-split evaluated Random Forest forecasting compared against an hourly-mean baseline.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-white dark:bg-[#072217] text-xs font-semibold"
            >
              {['Davanagere', 'Bengaluru', 'Mysuru', 'Hubballi', 'Shivamogga'].map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <select
              value={chargerType}
              onChange={(e) => setChargerType(e.target.value as any)}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-white dark:bg-[#072217] text-xs font-semibold"
            >
              <option value="AC">AC Chargers</option>
              <option value="DC">DC Fast</option>
            </select>
            <button
              type="button"
              disabled={retraining}
              onClick={async () => {
                setRetraining(true);
                try {
                  await mlApi.retrain();
                  showToast('Demand model retrained!', 'success');
                  queryClient.invalidateQueries({ queryKey: ['ml-forecast'] });
                } catch (err) {
                  showToast(extractErrorMessage(err), 'error');
                } finally {
                  setRetraining(false);
                }
              }}
              className="px-3.5 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${retraining ? 'animate-spin' : ''}`} /> Retrain Model
            </button>
          </div>
        </div>

        <div className="rounded-xl bg-amber-500/10 border border-amber-500/30 px-4 py-3 text-xs text-amber-800 dark:text-amber-200 flex items-center gap-2">
          <Info className="w-4 h-4 shrink-0" />
          <div className="space-y-1">
            <strong>
              {forecast?.is_synthetic_dataset
                ? 'Demo forecast · generated data'
                : 'Forecast · historical bookings'}
            </strong>
            <p>
              {forecast?.disclaimer} ({forecast?.engine})
            </p>
            {ev.train_rows && ev.test_rows && (
              <p>
                Trained on {ev.train_rows} earlier rows and evaluated on {ev.test_rows} later rows. Lower
                error is better.
              </p>
            )}
            {forecast?.is_synthetic_dataset && (
              <p>These errors describe the simulation. Real-world accuracy has not been measured.</p>
            )}
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
            <div className="text-xs text-slate-500">Model MAE / Baseline MAE</div>
            <div className="text-lg font-bold text-emerald-600 dark:text-emerald-400 mt-1">
              {ev.model_mae} / {ev.baseline_mae}
            </div>
          </div>
          <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
            <div className="text-xs text-slate-500">Model RMSE / Baseline RMSE</div>
            <div className="text-lg font-bold text-slate-900 dark:text-white mt-1">
              {ev.model_rmse} / {ev.baseline_rmse}
            </div>
          </div>
          <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
            <div className="text-xs text-slate-500">Peak Demand Hours</div>
            <div className="text-sm font-bold text-amber-600 dark:text-amber-300 mt-1">
              {(forecast?.peak_demand_hours || []).join(', ')}
            </div>
          </div>
          <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
            <div className="text-xs text-slate-500">Low Demand Hours</div>
            <div className="text-sm font-bold text-slate-700 dark:text-slate-300 mt-1">
              {(forecast?.low_demand_hours || []).join(', ')}
            </div>
          </div>
        </div>

        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
          <h2 className="font-bold text-slate-900 dark:text-white mb-4">
            24-Hour Predicted Demand &amp; Utilization (%)
          </h2>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={forecast?.hourly_forecast || []}>
                <XAxis dataKey="hour_label" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line
                  type="monotone"
                  dataKey="predicted_sessions"
                  stroke="#10b981"
                  strokeWidth={2.5}
                  name="Predicted Sessions"
                />
                <Line
                  type="monotone"
                  dataKey="estimated_energy_kwh"
                  stroke="#f59e0b"
                  strokeWidth={2}
                  name="Est. Energy (kWh)"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    );
  }

  if (loadingEnergy) return <LoadingSkeleton count={3} />;
  const summary = energyData?.summary || {};
  const meth = energyData?.methodology || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            {mode === 'solar' ? (
              <Sun className="w-6 h-6 text-amber-400" />
            ) : (
              <Leaf className="w-6 h-6 text-emerald-500" />
            )}
            {mode === 'solar' ? 'Solar Energy Management' : 'Host Energy & Carbon Analytics'}
          </h1>
          <p className="text-sm text-slate-500">{meth.note}</p>
        </div>
        <select
          value={period}
          onChange={(e) => setPeriod(e.target.value as any)}
          className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-white dark:bg-[#072217] text-xs font-semibold"
        >
          <option value="daily">Daily</option>
          <option value="weekly">Weekly</option>
          <option value="monthly">Monthly</option>
        </select>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
          <div className="text-xs text-slate-500">Total Energy Supplied</div>
          <div className="text-xl font-bold mt-1">{summary.total_energy_kwh ?? 0} kWh</div>
        </div>
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
          <div className="text-xs text-slate-500">Solar Share</div>
          <div className="text-xl font-bold text-amber-500 mt-1">
            {summary.solar_share_pct ?? 0}% ({summary.solar_energy_kwh ?? 0} kWh)
          </div>
        </div>
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
          <div className="text-xs text-slate-500">CO₂ Emissions Saved</div>
          <div className="text-xl font-bold text-emerald-500 mt-1">{summary.carbon_saved_kg ?? 0} kg</div>
        </div>
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
          <div className="text-xs text-slate-500">Peak vs Off-Peak</div>
          <div className="text-sm font-bold mt-1">
            {summary.peak_energy_kwh ?? 0} / {summary.off_peak_energy_kwh ?? 0} kWh
          </div>
        </div>
      </div>

      <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
        <h2 className="font-bold text-slate-900 dark:text-white mb-4">Solar vs Grid Energy Mix</h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={energyData?.timeseries || []}>
              <XAxis dataKey="label" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="solar_kwh" stackId="a" fill="#f59e0b" name="Solar kWh" />
              <Bar dataKey="grid_kwh" stackId="a" fill="#10b981" name="Grid kWh" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-2xl bg-emerald-500/10 border border-emerald-500/20 p-4 text-xs text-slate-700 dark:text-emerald-100 space-y-1">
        <div>
          Estimated energy split for simulated sessions. Solar supply is capped by the configured array
          capacity between 09:00 and 17:00 IST. Actual sunlight, battery storage and shared loads can change
          the result.
        </div>
        <div>
          <strong>Emission Methodology:</strong> Grid = {meth.grid_co2_kg_per_kwh} kg CO₂/kWh, Solar ={' '}
          {meth.solar_co2_kg_per_kwh} kg CO₂/kWh, Petrol Baseline = {meth.petrol_co2_kg_per_km} kg CO₂/km.
        </div>
        <div>
          <strong>Smart Scheduling Tip:</strong> {meth.smart_scheduling_tip}
        </div>
      </div>
    </div>
  );
};
