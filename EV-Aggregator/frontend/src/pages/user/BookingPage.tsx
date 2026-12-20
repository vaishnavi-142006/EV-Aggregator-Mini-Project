import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Calendar, Clock, Zap, IndianRupee, CheckCircle2 } from 'lucide-react';
import { bookingApi, calculatorApi, stationApi, vehicleApi } from '../../services/endpoints';
import { ChargingStation, Vehicle } from '../../types';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';
import { EmptyState, LoadingSkeleton } from '../../components/UIPrimitives';

export const BookingPage: React.FC = () => {
  const { stationId: paramStationId } = useParams();
  const navigate = useNavigate();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const { data: stations } = useQuery<ChargingStation[]>({
    queryKey: ['stations-for-booking'],
    queryFn: () => stationApi.discover({}),
  });
  const { data: vehicles } = useQuery<Vehicle[]>({
    queryKey: ['vehicles'],
    queryFn: vehicleApi.list,
  });

  const [selectedStationId, setSelectedStationId] = useState<number | ''>(
    paramStationId ? Number(paramStationId) : '',
  );
  const [selectedConnectorId, setSelectedConnectorId] = useState<number | ''>('');
  const [selectedVehicleId, setSelectedVehicleId] = useState<number | ''>('');
  const [slotDate, setSlotDate] = useState(() => new Date(Date.now() + 19800000).toISOString().slice(0, 10));
  const [selectedStartTime, setSelectedStartTime] = useState<string>('');
  const [durationMinutes, setDurationMinutes] = useState(60);
  const [initialPct, setInitialPct] = useState(25);
  const [targetPct, setTargetPct] = useState(80);
  const [estimate, setEstimate] = useState<any>(null);
  const [submitting, setSubmitting] = useState(false);
  const [bookingError, setBookingError] = useState('');

  const station = (stations || []).find((s) => s.id === Number(selectedStationId));
  const vehicle = (vehicles || []).find((v) => v.id === Number(selectedVehicleId));

  useEffect(() => {
    if (!selectedStationId && stations?.length) {
      setSelectedStationId(stations[0].id);
    }
  }, [stations, selectedStationId]);

  useEffect(() => {
    if (!selectedVehicleId && vehicles?.length) {
      const primary = vehicles.find((v) => v.is_primary) || vehicles[0];
      setSelectedVehicleId(primary.id);
      setInitialPct(Number(primary.current_battery_pct));
      setTargetPct(Number(primary.target_battery_pct));
    }
  }, [vehicles, selectedVehicleId]);

  useEffect(() => {
    if (station?.connectors?.length) {
      const vConns = vehicle
        ? vehicle.supported_connectors.split(',').map((c) => c.trim().toLowerCase())
        : [];
      const compatible = station.connectors.find((c) => vConns.includes(c.connector_type.toLowerCase()));
      setSelectedConnectorId((compatible || station.connectors[0]).id);
    }
    setSelectedStartTime('');
    setBookingError('');
  }, [station, vehicle]);

  const { data: slots, isLoading: loadingSlots } = useQuery({
    queryKey: ['station-slots', selectedStationId, slotDate, selectedConnectorId, durationMinutes],
    enabled: Boolean(selectedStationId && slotDate),
    staleTime: 0,
    refetchInterval: 15000,
    refetchOnMount: 'always',
    queryFn: () =>
      bookingApi.slots(
        Number(selectedStationId),
        slotDate,
        selectedConnectorId ? Number(selectedConnectorId) : undefined,
        durationMinutes,
      ),
  });

  useEffect(() => {
    if (!station || !vehicle || targetPct <= initialPct) {
      setEstimate(null);
      return;
    }
    const conn = station.connectors.find((c) => c.id === Number(selectedConnectorId));
    calculatorApi
      .estimate({
        battery_capacity_kwh: vehicle.battery_capacity_kwh,
        current_battery_pct: initialPct,
        target_battery_pct: targetPct,
        vehicle_max_power_kw: vehicle.max_charging_power_kw,
        charger_power_kw: conn ? conn.max_power_kw : station.power_rating_kw,
        price_per_kwh: station.price_per_kwh,
        energy_consumption_kwh_per_km: vehicle.energy_consumption_kwh_per_km,
      })
      .then(setEstimate)
      .catch(() => {});
  }, [station, vehicle, selectedConnectorId, initialPct, targetPct]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBookingError('');
    if (!selectedStationId || !selectedConnectorId || !selectedVehicleId || !selectedStartTime) {
      const msg = 'Please select a station, connector, vehicle, and available time slot.';
      setBookingError(msg);
      showToast(msg, 'error');
      return;
    }
    setSubmitting(true);
    try {
      const created = await bookingApi.create({
        station_id: Number(selectedStationId),
        connector_id: Number(selectedConnectorId),
        vehicle_id: Number(selectedVehicleId),
        start_time: selectedStartTime,
        duration_minutes: durationMinutes,
        initial_battery_pct: initialPct,
        target_battery_pct: targetPct,
      });
      showToast(`Booking ${created.booking_reference} submitted!`, 'success');
      queryClient.invalidateQueries({ queryKey: ['my-bookings'] });
      queryClient.invalidateQueries({ queryKey: ['station-slots'] });
      navigate('/user/bookings');
    } catch (err) {
      const msg = extractErrorMessage(err);
      setBookingError(msg);
      showToast(msg, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  if (!vehicles) return <LoadingSkeleton count={3} />;
  if (vehicles.length === 0) {
    return (
      <EmptyState
        title="Register an EV before booking"
        description="You need at least one vehicle in My Vehicles so we can verify connector compatibility and calculate costs."
        action={
          <button
            type="button"
            onClick={() => navigate('/user/vehicles')}
            className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold"
          >
            Add EV Now
          </button>
        }
      />
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Book a Charging Slot</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Real-time port locking prevents double bookings. Your tariff is locked at booking creation.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
              Charging Station
            </label>
            <select
              value={selectedStationId}
              onChange={(e) => setSelectedStationId(Number(e.target.value))}
              className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
            >
              {(stations || []).map((s) => (
                <option key={s.id} value={s.id}>
                  {s.is_demo_sample ? '[Demo] ' : ''}
                  {s.name} ({s.city}) — ₹{s.price_per_kwh}/kWh
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                Vehicle
              </label>
              <select
                value={selectedVehicleId}
                onChange={(e) => setSelectedVehicleId(Number(e.target.value))}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              >
                {vehicles.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.manufacturer} {v.model} ({v.supported_connectors})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                Connector
              </label>
              <select
                value={selectedConnectorId}
                onChange={(e) => setSelectedConnectorId(Number(e.target.value))}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              >
                {(station?.connectors || []).map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.connector_type} ({c.max_power_kw} kW, {c.port_count} ports)
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                Date
              </label>
              <input
                type="date"
                value={slotDate}
                min={new Date(Date.now() + 19800000).toISOString().slice(0, 10)}
                onChange={(e) => setSlotDate(e.target.value)}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                Duration
              </label>
              <select
                value={durationMinutes}
                onChange={(e) => {
                  setSelectedStartTime('');
                  setDurationMinutes(Number(e.target.value));
                }}
                className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              >
                <option value={30}>30 minutes</option>
                <option value={60}>1 hour</option>
                <option value={90}>1.5 hours</option>
                <option value={120}>2 hours</option>
                <option value={180}>3 hours</option>
                <option value={240}>4 hours</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                Current Battery (%)
              </label>
              <input
                type="number"
                min={0}
                max={99}
                value={initialPct}
                onChange={(e) => setInitialPct(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                Target Battery (%)
              </label>
              <input
                type="number"
                min={1}
                max={100}
                value={targetPct}
                onChange={(e) => setTargetPct(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-2">
              Available Time Slots (Local Time)
            </label>
            {loadingSlots ? (
              <LoadingSkeleton count={1} height="h-20" />
            ) : (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 max-h-56 overflow-y-auto pr-1">
                {(slots || []).map((slot: any) => (
                  <button
                    key={slot.start_time}
                    type="button"
                    disabled={!slot.is_available}
                    onClick={() => {
                      setSelectedStartTime(slot.start_time);
                      setBookingError('');
                    }}
                    className={`p-2 rounded-xl border text-xs font-medium text-left transition ${
                      selectedStartTime === slot.start_time
                        ? 'bg-emerald-600 border-emerald-500 text-white'
                        : slot.is_available
                          ? 'border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/50 text-slate-700 dark:text-emerald-100 hover:border-emerald-500'
                          : 'opacity-40 cursor-not-allowed border-slate-200 dark:border-emerald-900'
                    }`}
                  >
                    <div>{slot.label}</div>
                    <div className="text-[10px] opacity-80">
                      {slot.available_ports}/{slot.total_ports} free
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Cost Summary Card */}
        <div className="lg:col-span-5 space-y-4">
          <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-4">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <IndianRupee className="w-5 h-5 text-emerald-500" /> Estimated Charging Summary
            </h2>
            {estimate ? (
              <div className="space-y-2.5 text-sm">
                <div className="flex justify-between">
                  <span className="text-slate-500 dark:text-slate-400">Required Battery Energy</span>
                  <span className="font-semibold text-slate-900 dark:text-white">
                    {estimate.required_energy_kwh} kWh
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 dark:text-slate-400">
                    Billable Energy (eff. {Number(estimate.charging_efficiency) * 100}%)
                  </span>
                  <span className="font-semibold text-slate-900 dark:text-white">
                    {estimate.billable_energy_kwh} kWh
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 dark:text-slate-400">Effective Charging Speed</span>
                  <span className="font-semibold text-slate-900 dark:text-white">
                    {estimate.effective_power_kw} kW
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 dark:text-slate-400">Est. Charging Duration</span>
                  <span className="font-semibold text-slate-900 dark:text-white">
                    {estimate.estimated_minutes} mins
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500 dark:text-slate-400">Est. Range Added</span>
                  <span className="font-semibold text-emerald-600 dark:text-emerald-400">
                    +{estimate.estimated_range_added_km} km
                  </span>
                </div>
                <div className="pt-3 border-t border-slate-200 dark:border-emerald-900/60 flex justify-between text-base font-bold">
                  <span className="text-slate-900 dark:text-white">Estimated Cost</span>
                  <span className="text-emerald-600 dark:text-emerald-400">
                    ₹{estimate.estimated_cost_inr}
                  </span>
                </div>
              </div>
            ) : (
              <p className="text-sm text-slate-500">
                Adjust battery target above current % to preview costs.
              </p>
            )}

            {bookingError && (
              <div className="rounded-xl bg-rose-500/10 border border-rose-500/30 px-3.5 py-2.5 text-xs text-rose-600 dark:text-rose-300">
                {bookingError}
              </div>
            )}

            <button
              type="submit"
              disabled={submitting || !selectedStartTime}
              className="w-full py-3 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-semibold text-sm transition flex items-center justify-center gap-2"
            >
              <CheckCircle2 className="w-4 h-4" />
              {submitting ? 'Submitting Booking...' : 'Submit Booking Request'}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
};
