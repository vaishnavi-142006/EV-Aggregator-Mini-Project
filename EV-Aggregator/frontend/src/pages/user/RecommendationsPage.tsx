import { StationBadge } from '../../components/StationBadge';
import { lastCenter } from '../../components/Travel';
import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Sparkles, Award, MapPin, IndianRupee, Zap, Leaf, Star } from 'lucide-react';
import { recommendationApi, vehicleApi } from '../../services/endpoints';
import { Vehicle } from '../../types';
import { EmptyState, LoadingSkeleton } from '../../components/UIPrimitives';

export const RecommendationsPage: React.FC = () => {
  const navigate = useNavigate();
  const [vehicleId, setVehicleId] = useState<string>('');
  const [preferSolar, setPreferSolar] = useState(false);

  const { data: vehicles } = useQuery<Vehicle[]>({
    queryKey: ['vehicles'],
    queryFn: vehicleApi.list,
  });

  const { data, isLoading } = useQuery({
    queryKey: ['recommendations', vehicleId, preferSolar, lastCenter],
    queryFn: () =>
      recommendationApi.get({
        vehicle_id: vehicleId || undefined,
        prefer_solar: preferSolar,
        lat: lastCenter.lat,
        lon: lastCenter.lon,
      }),
  });

  const categories = data?.categories || {};
  const list = data?.recommendations || [];

  const categoryCards = [
    { key: 'best_overall', label: 'Best Overall', icon: <Award className="w-4 h-4 text-emerald-400" /> },
    { key: 'nearest', label: 'Nearest Charger', icon: <MapPin className="w-4 h-4 text-sky-400" /> },
    {
      key: 'cheapest',
      label: 'Cheapest Charger',
      icon: <IndianRupee className="w-4 h-4 text-amber-400" />,
    },
    { key: 'fastest', label: 'Fastest Charger', icon: <Zap className="w-4 h-4 text-purple-400" /> },
    {
      key: 'eco_friendly',
      label: 'Eco-Friendly (Solar)',
      icon: <Leaf className="w-4 h-4 text-emerald-400" />,
    },
    { key: 'best_rated', label: 'Best Rated', icon: <Star className="w-4 h-4 text-amber-400" /> },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Sparkles className="w-6 h-6 text-emerald-500" /> Smart Charger Recommendations
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Near {lastCenter.label}. Explainable weighted scoring (Distance 25%, Price 20%, Availability 20%,
            Speed 15%, Rating 10%, Solar 10%) over compatible stations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={vehicleId}
            onChange={(e) => setVehicleId(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-white dark:bg-[#072217] text-sm text-slate-900 dark:text-white"
          >
            <option value="">Primary EV</option>
            {(vehicles || []).map((v) => (
              <option key={v.id} value={v.id}>
                {v.manufacturer} {v.model}
              </option>
            ))}
          </select>
          <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 dark:text-slate-200 cursor-pointer">
            <input
              type="checkbox"
              checked={preferSolar}
              onChange={(e) => setPreferSolar(e.target.checked)}
              className="accent-emerald-500"
            />
            Prioritize Solar Energy
          </label>
        </div>
      </div>

      {isLoading ? (
        <LoadingSkeleton count={4} />
      ) : list.length === 0 ? (
        <EmptyState
          title="No compatible stations found"
          description="Verify your vehicle's supported connectors or add a vehicle under My Vehicles."
        />
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {categoryCards.map((c) => {
              const item = categories[c.key];
              if (!item) return null;
              return (
                <div
                  key={c.key}
                  className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4 flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between text-xs font-semibold text-emerald-600 dark:text-emerald-300 mb-1.5">
                      <span className="flex items-center gap-1.5">
                        {c.icon} {c.label}
                      </span>
                      <span>Score {item.score}/100</span>
                    </div>
                    <h3 className="font-bold text-slate-900 dark:text-white">
                      {item.station.name} <StationBadge station={item.station} />
                    </h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {item.station.city} • {item.station.distance_km} km • ₹{item.station.price_per_kwh}
                      /kWh
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => navigate(`/user/book/${item.station.id}`)}
                    className="mt-3 w-full py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
                  >
                    Book
                    {item.estimated_minutes != null &&
                      ' (' + item.estimated_minutes + ' min • ₹' + item.estimated_cost_inr + ')'}
                  </button>
                </div>
              );
            })}
          </div>

          <div className="space-y-4">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">
              Full Ranked Compatibility List
            </h2>
            {list.map((item: any, idx: number) => (
              <div
                key={item.station.id}
                className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
              >
                <div className="space-y-2 flex-1">
                  <div className="flex items-center gap-3 flex-wrap">
                    <span className="w-7 h-7 rounded-full bg-emerald-600 text-white text-xs font-bold flex items-center justify-center">
                      #{idx + 1}
                    </span>
                    <h3 className="text-base font-bold text-slate-900 dark:text-white">
                      {item.station.name} <StationBadge station={item.station} />
                    </h3>
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/15 text-emerald-700 dark:text-emerald-300">
                      Score: {item.score}/100
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 dark:text-slate-400">
                    {item.station.approx_area}, {item.station.city} • {item.station.distance_km} km • ₹
                    {item.station.price_per_kwh}/kWh • {item.station.power_rating_kw} kW
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {item.reasons.map((r: string) => (
                      <span
                        key={r}
                        className="px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-emerald-950/80 text-xs text-slate-700 dark:text-emerald-200"
                      >
                        {r}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <div className="text-right">
                    <div className="text-xs text-slate-500">Est. Charge</div>
                    <div className="text-sm font-bold text-slate-900 dark:text-white">
                      {item.estimated_minutes == null
                        ? 'Set a vehicle and target for an estimate'
                        : item.estimated_minutes + ' min • ₹' + item.estimated_cost_inr}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => navigate(`/user/book/${item.station.id}`)}
                    className="px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold"
                  >
                    Book Now
                  </button>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
};
