import React, { useState } from 'react';
import { Calculator, Zap, Leaf } from 'lucide-react';
import { calculatorApi } from '../../services/endpoints';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';

export const CostCalculatorPage: React.FC = () => {
  const { showToast } = useToast();
  const [form, setForm] = useState({
    battery_capacity_kwh: 40.5,
    current_battery_pct: 20,
    target_battery_pct: 80,
    vehicle_max_power_kw: 50,
    charger_power_kw: 22,
    price_per_kwh: 14,
    energy_consumption_kwh_per_km: 0.13,
  });
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const handleCalculate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await calculatorApi.estimate(form);
      setResult(res);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <Calculator className="w-6 h-6 text-emerald-500" /> Charging Cost &amp; Time Calculator
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Authoritative backend formula with configurable efficiency, off-peak savings, and live station comparisons (INR).
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form
          onSubmit={handleCalculate}
          className="lg:col-span-5 rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-3.5"
        >
          {[
            { key: 'battery_capacity_kwh', label: 'Battery Capacity (kWh)', step: '0.1' },
            { key: 'current_battery_pct', label: 'Current Battery (%)', step: '1' },
            { key: 'target_battery_pct', label: 'Target Battery (%)', step: '1' },
            { key: 'vehicle_max_power_kw', label: 'Vehicle Max Charging Power (kW)', step: '0.1' },
            { key: 'charger_power_kw', label: 'Charger Output Power (kW)', step: '0.1' },
            { key: 'price_per_kwh', label: 'Tariff Rate (INR / kWh)', step: '0.5' },
            { key: 'energy_consumption_kwh_per_km', label: 'Vehicle Consumption (kWh / km)', step: '0.01' },
          ].map((f) => (
            <div key={f.key}>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">{f.label}</label>
              <input
                type="number"
                step={f.step}
                value={(form as any)[f.key]}
                onChange={(e) => setForm({ ...form, [f.key]: Number(e.target.value) })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
            </div>
          ))}
          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm"
          >
            {loading ? 'Calculating...' : 'Calculate Estimate'}
          </button>
        </form>

        <div className="lg:col-span-7 space-y-5">
          {result ? (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
                <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
                  <div className="text-xs text-slate-500">Required / Billable</div>
                  <div className="text-lg font-bold text-slate-900 dark:text-white mt-1">
                    {result.required_energy_kwh} / {result.billable_energy_kwh} kWh
                  </div>
                </div>
                <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
                  <div className="text-xs text-slate-500">Est. Time</div>
                  <div className="text-lg font-bold text-slate-900 dark:text-white mt-1">
                    {result.estimated_minutes} min
                  </div>
                  <div className="text-[11px] text-slate-500">Rec. slot: {result.recommended_duration_minutes} min</div>
                </div>
                <div className="rounded-2xl bg-emerald-500/10 border border-emerald-500/30 p-4">
                  <div className="text-xs text-emerald-700 dark:text-emerald-300">Estimated Total Cost</div>
                  <div className="text-2xl font-bold text-emerald-700 dark:text-emerald-300 mt-1">
                    ₹{result.estimated_cost_inr}
                  </div>
                </div>
                <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
                  <div className="text-xs text-slate-500">Off-Peak Cost</div>
                  <div className="text-lg font-bold text-emerald-600 dark:text-emerald-400 mt-1">
                    ₹{result.off_peak_estimated_cost_inr}
                  </div>
                  <div className="text-[11px] text-slate-500">Save ₹{result.potential_off_peak_savings_inr}</div>
                </div>
                <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
                  <div className="text-xs text-slate-500">Effective Power</div>
                  <div className="text-lg font-bold text-slate-900 dark:text-white mt-1 flex items-center gap-1">
                    <Zap className="w-4 h-4 text-emerald-500" /> {result.effective_power_kw} kW
                  </div>
                </div>
                <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4">
                  <div className="text-xs text-slate-500">Range Added</div>
                  <div className="text-lg font-bold text-emerald-600 dark:text-emerald-400 mt-1">
                    +{result.estimated_range_added_km} km
                  </div>
                </div>
              </div>

              <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
                <h3 className="font-bold text-slate-900 dark:text-white mb-3">
                  Comparison Across Available Stations
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-emerald-900/60">
                      <tr>
                        <th className="py-2 pr-3">Station</th>
                        <th className="py-2 pr-3">Power</th>
                        <th className="py-2 pr-3">Tariff</th>
                        <th className="py-2 pr-3">Time</th>
                        <th className="py-2">Est. Cost</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-emerald-900/50">
                      {(result.comparisons || []).map((c: any) => (
                        <tr key={c.station_id}>
                          <td className="py-2 pr-3 font-medium">
                            {c.station_name} {c.has_solar && <Leaf className="w-3.5 h-3.5 inline text-emerald-500" />}
                          </td>
                          <td className="py-2 pr-3">{c.power_rating_kw} kW</td>
                          <td className="py-2 pr-3">₹{c.price_per_kwh}/kWh</td>
                          <td className="py-2 pr-3">{c.estimated_minutes} min</td>
                          <td className="py-2 font-bold text-emerald-600 dark:text-emerald-400">₹{c.estimated_cost_inr}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-300 dark:border-emerald-800 p-10 text-center text-sm text-slate-500">
              Enter your EV parameters and click <strong>Calculate Estimate</strong> to compare costs across stations.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
