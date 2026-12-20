import React, { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Car, Plus, Trash2, CheckCircle2 } from 'lucide-react';
import { vehicleApi } from '../../services/endpoints';
import { Vehicle } from '../../types';
import { BatteryGauge, EmptyState, LoadingSkeleton } from '../../components/UIPrimitives';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';

export const VehiclesPage: React.FC = () => {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    nickname: '',
    vehicle_category: 'car',
    manufacturer: 'Tata',
    model: 'Nexon EV',
    registration_number: '',
    battery_capacity_kwh: 40.5,
    current_battery_pct: 35,
    target_battery_pct: 80,
    max_charging_power_kw: 50,
    supported_connectors: 'Type 2,CCS2',
    estimated_range_km: 350,
    energy_consumption_kwh_per_km: 0.125,
    is_primary: true,
  });

  const { data: vehicles, isLoading } = useQuery<Vehicle[]>({
    queryKey: ['vehicles'],
    queryFn: vehicleApi.list,
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await vehicleApi.create(form);
      showToast('EV added to your garage!', 'success');
      setShowForm(false);
      queryClient.invalidateQueries({ queryKey: ['vehicles'] });
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const handleSetPrimary = async (id: number) => {
    await vehicleApi.update(id, { is_primary: true });
    queryClient.invalidateQueries({ queryKey: ['vehicles'] });
    showToast('Primary EV updated', 'success');
  };

  const handleDelete = async (id: number) => {
    await vehicleApi.remove(id);
    queryClient.invalidateQueries({ queryKey: ['vehicles'] });
    showToast('Vehicle removed', 'info');
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Car className="w-6 h-6 text-emerald-500" /> My Electric Vehicles
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Supports electric scooters, motorcycles, cars, three-wheelers, and commercial EVs.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((s) => !s)}
          className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold flex items-center gap-1.5"
        >
          <Plus className="w-4 h-4" /> Add EV
        </button>
      </div>

      {showForm && (
        <form
          onSubmit={handleCreate}
          className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 grid grid-cols-1 sm:grid-cols-3 gap-4"
        >
          <select
            value={form.vehicle_category}
            onChange={(e) => setForm({ ...form, vehicle_category: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          >
            <option value="car">Electric Car</option>
            <option value="scooter">Electric Scooter</option>
            <option value="motorcycle">Electric Motorcycle</option>
            <option value="three_wheeler">Three-Wheeler</option>
            <option value="commercial">Commercial EV</option>
          </select>
          <input
            type="text"
            required
            placeholder="Manufacturer (e.g. Tata, Ather)"
            value={form.manufacturer}
            onChange={(e) => setForm({ ...form, manufacturer: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <input
            type="text"
            required
            placeholder="Model (e.g. Nexon EV Max)"
            value={form.model}
            onChange={(e) => setForm({ ...form, model: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <input
            type="text"
            placeholder="Connectors (e.g. Type 2,CCS2)"
            value={form.supported_connectors}
            onChange={(e) => setForm({ ...form, supported_connectors: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <input
            type="number"
            step="0.1"
            placeholder="Battery Capacity (kWh)"
            value={form.battery_capacity_kwh}
            onChange={(e) => setForm({ ...form, battery_capacity_kwh: Number(e.target.value) })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <input
            type="number"
            step="0.1"
            placeholder="Max Charge Power (kW)"
            value={form.max_charging_power_kw}
            onChange={(e) => setForm({ ...form, max_charging_power_kw: Number(e.target.value) })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <input
            type="number"
            placeholder="Current %"
            value={form.current_battery_pct}
            onChange={(e) => setForm({ ...form, current_battery_pct: Number(e.target.value) })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <input
            type="number"
            placeholder="Target %"
            value={form.target_battery_pct}
            onChange={(e) => setForm({ ...form, target_battery_pct: Number(e.target.value) })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <input
            type="number"
            placeholder="Range (km)"
            value={form.estimated_range_km}
            onChange={(e) => setForm({ ...form, estimated_range_km: Number(e.target.value) })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <div className="sm:col-span-3 flex justify-end gap-2">
            <button type="button" onClick={() => setShowForm(false)} className="px-4 py-2 rounded-xl border text-sm">
              Cancel
            </button>
            <button type="submit" className="px-5 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold">
              Save Vehicle
            </button>
          </div>
        </form>
      )}

      {isLoading ? (
        <LoadingSkeleton count={2} />
      ) : !vehicles || vehicles.length === 0 ? (
        <EmptyState title="No EVs Added" description="Add your electric vehicle to get personalized charging estimates." />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {vehicles.map((v) => (
            <div
              key={v.id}
              className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-4"
            >
              <div className="flex items-start justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                      {v.manufacturer} {v.model}
                    </h3>
                    {v.is_primary && (
                      <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-500/15 text-emerald-700 dark:text-emerald-300">
                        Primary
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-500 capitalize">
                    {v.vehicle_category} • {v.battery_capacity_kwh} kWh • Max {v.max_charging_power_kw} kW
                  </p>
                </div>
                <button type="button" onClick={() => handleDelete(v.id)} className="text-rose-500 p-1.5 hover:bg-rose-500/10 rounded-lg">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>

              <div className="flex items-center justify-between">
                <BatteryGauge pct={Number(v.current_battery_pct)} />
                <div className="text-right text-xs">
                  <div className="text-slate-500">Est. Remaining Range</div>
                  <div className="text-base font-bold text-emerald-600 dark:text-emerald-400">
                    {v.estimated_remaining_range_km} km
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-slate-100 dark:border-emerald-900/60 text-xs">
                <span className="text-slate-500">Connectors: {v.supported_connectors}</span>
                {!v.is_primary && (
                  <button
                    type="button"
                    onClick={() => handleSetPrimary(v.id)}
                    className="text-emerald-600 dark:text-emerald-400 font-semibold flex items-center gap-1"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Set Primary
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
