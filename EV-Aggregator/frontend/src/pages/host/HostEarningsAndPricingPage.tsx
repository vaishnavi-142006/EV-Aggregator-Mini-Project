import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { IndianRupee, FileDown, TrendingUp, CheckCircle2 } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { earningsApi, paymentApi, pricingApi } from '../../services/endpoints';
import { PaymentRecord } from '../../types';
import { LoadingSkeleton, StatusBadge } from '../../components/UIPrimitives';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';

export const HostEarningsAndPricingPage: React.FC<{
  mode: 'earnings' | 'transactions' | 'pricing';
}> = ({ mode }) => {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [period, setPeriod] = useState<'daily' | 'weekly' | 'monthly' | 'yearly'>('monthly');
  const [customPrices, setCustomPrices] = useState<Record<number, number>>({});

  const { data: earnings, isLoading: loadingEarnings } = useQuery({
    queryKey: ['host-earnings', period],
    queryFn: () => earningsApi.summary(period),
    enabled: mode === 'earnings',
  });

  const { data: payments, isLoading: loadingPayments } = useQuery<PaymentRecord[]>({
    queryKey: ['host-payments'],
    queryFn: paymentApi.hostList,
    enabled: mode === 'transactions',
  });

  const { data: pricingOverview, isLoading: loadingPricing } = useQuery({
    queryKey: ['host-pricing'],
    queryFn: pricingApi.hostOverview,
    enabled: mode === 'pricing',
  });

  if (mode === 'pricing') {
    if (loadingPricing) return <LoadingSkeleton count={3} />;
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <TrendingUp className="w-6 h-6 text-emerald-500" /> Smart Dynamic Pricing
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Configure profit margins, peak multipliers, and solar/off-peak discounts. Updating prices
            affects future bookings only.
          </p>
        </div>

        {(pricingOverview || []).map((item: any) => {
          const rec = item.recommendation;
          const set = item.setting;
          const targetPrice = customPrices[rec.station_id] ?? rec.suggested_price_per_kwh;

          return (
            <div
              key={rec.station_id}
              className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-4"
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                    {rec.station_name}
                  </h2>
                  <p className="text-xs text-slate-500">
                    Current Tariff: ₹{rec.current_price_per_kwh}/kWh • Elec Cost: ₹
                    {rec.electricity_cost_per_kwh}/kWh • Window: {rec.time_window}
                  </p>
                </div>
                <div className="px-4 py-2 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-right">
                  <div className="text-[11px] text-emerald-700 dark:text-emerald-300">
                    Recommended Tariff
                  </div>
                  <div className="text-xl font-bold text-emerald-700 dark:text-emerald-300">
                    ₹{rec.suggested_price_per_kwh}/kWh
                  </div>
                </div>
              </div>

              <div className="space-y-1 text-xs text-slate-600 dark:text-slate-300 bg-slate-50 dark:bg-emerald-950/60 p-3.5 rounded-xl">
                {rec.reasons.map((r: string) => (
                  <div key={r}>• {r}</div>
                ))}
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-xl border border-slate-200 dark:border-emerald-900">
                  <div className="text-slate-500">Min / Max Bounds</div>
                  <div className="font-bold mt-0.5">
                    ₹{set.min_price_per_kwh} – ₹{set.max_price_per_kwh}
                  </div>
                </div>
                <div className="p-3 rounded-xl border border-slate-200 dark:border-emerald-900">
                  <div className="text-slate-500">Target Margin</div>
                  <div className="font-bold mt-0.5">{set.desired_profit_margin_pct}%</div>
                </div>
                <div className="p-3 rounded-xl border border-slate-200 dark:border-emerald-900">
                  <div className="text-slate-500">Peak Multiplier</div>
                  <div className="font-bold mt-0.5">{set.peak_multiplier}x</div>
                </div>
                <div className="p-3 rounded-xl border border-slate-200 dark:border-emerald-900">
                  <div className="text-slate-500">Off-Peak / Solar Disc.</div>
                  <div className="font-bold mt-0.5">
                    {set.off_peak_discount_pct}% / {set.solar_discount_pct}%
                  </div>
                </div>
              </div>

              <details>
                <summary className="text-sm cursor-pointer font-semibold">
                  Edit price limits and discounts
                </summary>
                <form
                  className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3"
                  key={JSON.stringify(set)}
                  onSubmit={async (e) => {
                    e.preventDefault();
                    const values: Record<string, number> = {};
                    new FormData(e.currentTarget).forEach((value, k) => {
                      values[k] = Number(value);
                    });
                    try {
                      await pricingApi.updateSettings(rec.station_id, values);
                      queryClient.invalidateQueries({ queryKey: ['host-pricing'] });
                      showToast('Limits saved', 'success');
                    } catch (err) {
                      showToast(extractErrorMessage(err), 'error');
                    }
                  }}
                >
                  {Object.entries({
                    base_price_per_kwh: 'Base ₹/kWh',
                    min_price_per_kwh: 'Minimum ₹/kWh',
                    max_price_per_kwh: 'Maximum ₹/kWh',
                    desired_profit_margin_pct: 'Target margin %',
                    peak_multiplier: 'Peak multiplier',
                    off_peak_discount_pct: 'Off-peak discount %',
                    solar_discount_pct: 'Solar discount %',
                  }).map(([key, label]) => (
                    <label key={key} className="text-xs">
                      {label}
                      <input
                        required
                        type="number"
                        min={0}
                        step="0.01"
                        name={key}
                        defaultValue={set[key]}
                        className="p-2 rounded-lg w-full bg-emerald-500/10"
                      />
                    </label>
                  ))}
                  <button type="submit" className="rounded-lg bg-emerald-700 text-sm p-2 text-white">
                    Save settings
                  </button>
                </form>
              </details>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={set.auto_pricing_enabled}
                  onChange={async (e) => {
                    try {
                      await pricingApi.updateSettings(rec.station_id, {
                        auto_pricing_enabled: e.target.checked,
                      });
                      queryClient.invalidateQueries({ queryKey: ['host-pricing'] });
                      showToast('Pricing preference updated', 'success');
                    } catch (err) {
                      showToast(extractErrorMessage(err), 'error');
                    }
                  }}
                />
                Apply suggested prices automatically each minute (IST)
              </label>
              <div className="flex flex-wrap items-center gap-3 pt-2">
                <input
                  type="number"
                  step="0.5"
                  value={targetPrice}
                  onChange={(e) =>
                    setCustomPrices({ ...customPrices, [rec.station_id]: Number(e.target.value) })
                  }
                  className="w-32 px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm font-semibold"
                />
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await pricingApi.applyPrice(rec.station_id, {
                        new_price_per_kwh: targetPrice,
                        reason: rec.reasons[0] || 'Host applied smart price',
                      });
                      showToast('Future booking tariff updated!', 'success');
                      queryClient.invalidateQueries({ queryKey: ['host-pricing'] });
                    } catch (err) {
                      showToast(extractErrorMessage(err), 'error');
                    }
                  }}
                  className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1.5"
                >
                  <CheckCircle2 className="w-4 h-4" /> Apply Tariff
                </button>
              </div>
            </div>
          );
        })}
      </div>
    );
  }

  if (mode === 'transactions') {
    if (loadingPayments) return <LoadingSkeleton count={3} />;
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Host Payment Transactions</h1>
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-emerald-950/60 text-xs text-slate-500 border-b border-slate-200 dark:border-emerald-900">
              <tr>
                <th className="py-3 px-4">Transaction</th>
                <th className="py-3 px-4">Customer</th>
                <th className="py-3 px-4">Station</th>
                <th className="py-3 px-4">Gross</th>
                <th className="py-3 px-4">Host Net</th>
                <th className="py-3 px-4">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-emerald-900/50">
              {(payments || []).map((p) => (
                <tr key={p.id}>
                  <td className="py-3 px-4 font-mono text-xs">{p.transaction_id}</td>
                  <td className="py-3 px-4">{p.customer_name}</td>
                  <td className="py-3 px-4">{p.station_name}</td>
                  <td className="py-3 px-4">₹{p.gross_amount_inr}</td>
                  <td className="py-3 px-4 font-bold text-emerald-600 dark:text-emerald-400">
                    ₹{p.host_net_amount_inr}
                  </td>
                  <td className="py-3 px-4">
                    <StatusBadge status={p.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (loadingEarnings) return <LoadingSkeleton count={4} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <IndianRupee className="w-6 h-6 text-emerald-500" /> Host Earnings &amp; Revenue Analytics
          </h1>
          <p className="text-sm text-slate-500">
            Calculated strictly from completed, non-refunded payments.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={period}
            onChange={(e) => setPeriod(e.target.value as any)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-white dark:bg-[#072217] text-xs font-semibold"
          >
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
            <option value="yearly">Yearly</option>
          </select>
          <a
            href={earningsApi.csvUrl()}
            target="_blank"
            rel="noreferrer"
            className="px-3 py-2 rounded-xl border border-emerald-500/40 text-xs font-semibold flex items-center gap-1 text-emerald-700 dark:text-emerald-300"
          >
            <FileDown className="w-3.5 h-3.5" /> CSV
          </a>
          <a
            href={earningsApi.pdfUrl()}
            target="_blank"
            rel="noreferrer"
            className="px-3 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold flex items-center gap-1"
          >
            <FileDown className="w-3.5 h-3.5" /> PDF Report
          </a>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-4">
        {[
          { label: "Today's Net", value: `₹${earnings?.today_earnings_inr ?? 0}` },
          { label: 'Weekly Net', value: `₹${earnings?.weekly_earnings_inr ?? 0}` },
          { label: 'Monthly Net', value: `₹${earnings?.monthly_earnings_inr ?? 0}` },
          { label: 'Gross Revenue', value: `₹${earnings?.gross_revenue_inr ?? 0}` },
          { label: 'Net Profit (Lifetime)', value: `₹${earnings?.net_profit_inr ?? 0}` },
        ].map((c) => (
          <div
            key={c.label}
            className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4"
          >
            <div className="text-xs text-slate-500">{c.label}</div>
            <div className="text-lg font-bold text-slate-900 dark:text-white mt-1">{c.value}</div>
          </div>
        ))}
      </div>

      <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
        <h2 className="font-bold text-slate-900 dark:text-white mb-4">
          Revenue &amp; Net Profit ({period})
        </h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={earnings?.timeseries || []}>
              <XAxis dataKey="label" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="gross_revenue_inr" fill="#059669" name="Gross ₹" radius={[4, 4, 0, 0]} />
              <Bar dataKey="net_profit_inr" fill="#34d399" name="Net Profit ₹" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
        <h2 className="font-bold text-slate-900 dark:text-white mb-3">Revenue Breakdown by Station</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-slate-500 border-b border-slate-200 dark:border-emerald-900">
              <tr>
                <th className="py-2 pr-3">Station</th>
                <th className="py-2 pr-3">Sessions</th>
                <th className="py-2 pr-3">Energy</th>
                <th className="py-2 pr-3">Utilization</th>
                <th className="py-2 pr-3">Gross</th>
                <th className="py-2">Net Profit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-emerald-900/50">
              {(earnings?.station_breakdown || []).map((st: any) => (
                <tr key={st.station_id}>
                  <td className="py-2.5 pr-3 font-medium">{st.station_name}</td>
                  <td className="py-2.5 pr-3">{st.sessions_count}</td>
                  <td className="py-2.5 pr-3">{st.energy_kwh} kWh</td>
                  <td className="py-2.5 pr-3">{st.utilization_pct}%</td>
                  <td className="py-2.5 pr-3">₹{st.gross_revenue_inr}</td>
                  <td className="py-2.5 font-bold text-emerald-600 dark:text-emerald-400">
                    ₹{st.net_profit_inr}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
