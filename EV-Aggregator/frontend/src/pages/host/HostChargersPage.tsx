import { Travel } from '../../components/Travel';
import { home, Place } from '../../components/MapView';
import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { LoadFailure, refreshListings, useMyStations } from '../../components/HostStations';
import { useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, Power, Clock } from 'lucide-react';
import { stationApi } from '../../services/endpoints';
import { ChargingStation } from '../../types';
import { ConfirmDialog, EmptyState, LoadingSkeleton, StatusBadge } from '../../components/UIPrimitives';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';

const DAY_LABELS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

export const HostChargersPage: React.FC<{
  mode: 'list' | 'new' | 'schedule';
}> = ({ mode }) => {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [saved, setSaved] = useState<ChargingStation>();
  const [deleteTarget, setDeleteTarget] = useState<ChargingStation | null>(null);
  const [selectedScheduleStation, setSelectedScheduleStation] = useState<number | ''>('');
  const [scheduleRules, setScheduleRules] = useState(
    DAY_LABELS.map((_, idx) => ({
      day_of_week: idx,
      start_time: '06:00',
      end_time: '23:00',
      is_available: true,
    })),
  );

  const [pin, setPin] = useState<Place>();
  const [editing, setEditing] = useState<ChargingStation>();
  const [ports, setPorts] = useState<
    {
      id?: number;
      connector_type: string;
      current_type: string;
      port_count: number;
      max_power_kw: number;
      status: string;
    }[]
  >([]);
  const [confirmed, setConfirmed] = useState(false);
  const [version, setVersion] = useState(0);
  const [form, setForm] = useState({
    name: '',
    property_type: 'home',
    charger_category: 'fast_ac',
    current_type: 'AC',
    power_rating_kw: 7.4,
    electricity_cost_per_kwh: 7.5,
    price_per_kwh: 13.0,
    address: '',
    approx_area: '',
    city: user?.city || 'Davanagere',
    state: user?.state || 'Karnataka',

    open_time: '06:00',
    close_time: '23:00',
    max_booking_minutes: 240,
    parking_info: 'Covered residential bay',
    has_solar: true,
    solar_capacity_kw: 5.0,
    supported_vehicles: 'car,scooter,motorcycle',
    amenities: 'Covered Parking,WiFi,CCTV',
    connector_type: 'Type 2',
    port_count: 1,
  });

  const { data: stations, isLoading, error, refetch } = useMyStations();

  React.useEffect(() => {
    const first = stations?.[0];
    if (mode === 'schedule' && !selectedScheduleStation && first) {
      setSelectedScheduleStation(first.id);
      if (first.availability_rules?.length === 7)
        setScheduleRules([...first.availability_rules].sort((a, b) => a.day_of_week - b.day_of_week));
    }
  }, [mode, stations, selectedScheduleStation]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (saving) return;
    setSaved(undefined);
    setSaveError('');
    if (!pin || !confirmed) {
      setSaveError('Choose a pin on the map and confirm the entrance before saving.');
      return;
    }
    if (form.price_per_kwh < form.electricity_cost_per_kwh) {
      setSaveError('The selling price must be at least the electricity cost per kWh.');
      return;
    }
    setSaving(true);
    try {
      let result: ChargingStation;
      if (editing) {
        result = await stationApi.update(editing.id, {
          connectors: ports,
          solar_capacity_kw: form.has_solar ? form.solar_capacity_kw : 0,
          name: form.name,
          address: form.address,
          city: form.city,
          approx_area: form.approx_area,
          state: form.state,
          latitude: pin.lat,
          longitude: pin.lon,
          price_per_kwh: form.price_per_kwh,
          electricity_cost_per_kwh: form.electricity_cost_per_kwh,
          has_solar: form.has_solar,
        });
      } else {
        result = await stationApi.create({
          latitude: pin.lat,
          longitude: pin.lon,
          ...form,
          solar_capacity_kw: form.has_solar ? form.solar_capacity_kw : 0,
          connectors: [
            {
              connector_type: form.connector_type,
              current_type: form.current_type,
              max_power_kw: form.power_rating_kw,
              port_count: form.port_count,
              status: 'available',
            },
          ],
        });
      }
      if (!result?.id || (user?.host_id != null && result.host_id !== user.host_id)) {
        throw new Error('Could not confirm the station for this account. Check My Chargers before retrying.');
      }
      refreshListings(queryClient, true);
      // Read back the committed station using the signed-in host, including after a cold start.
      await refetch();
      setSaved(result);
      setPin(undefined);
      setConfirmed(false);
      setEditing(undefined);
      setVersion((v) => v + 1);
      setForm({ ...form, name: '', address: '', approx_area: '' });
      if (mode === 'new') navigate('/host/chargers', { replace: true });
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      setSaveError(extractErrorMessage(err));
      void refetch();
    } finally {
      setSaving(false);
    }
  };

  const toggleStatus = async (s: ChargingStation) => {
    try {
      const nextStatus = s.availability_status === 'available' ? 'offline' : 'available';
      await stationApi.update(s.id, { availability_status: nextStatus });
      showToast(`Station marked ${nextStatus}`, 'info');
      refreshListings(queryClient);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    try {
      await stationApi.remove(deleteTarget.id);
      if (saved?.id === deleteTarget.id) setSaved(undefined);
      showToast('Charging station removed', 'info');
      refreshListings(queryClient);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      setDeleteTarget(null);
    }
  };

  const saveSchedule = async () => {
    const sid = Number(selectedScheduleStation || stations?.[0]?.id);
    if (!sid) return;
    try {
      await stationApi.saveSchedule(sid, scheduleRules);
      showToast('Weekly availability schedule updated!', 'success');
      refreshListings(queryClient);
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    }
  };

  if (mode === 'schedule' && error) return <LoadFailure error={error} retry={refetch} />;
  if (mode === 'schedule' && isLoading) return <LoadingSkeleton />;
  if (mode === 'schedule') {
    const activeStation = (stations || []).find(
      (s) => s.id === Number(selectedScheduleStation || stations?.[0]?.id),
    );
    return (
      <div className="max-w-3xl mx-auto space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Clock className="w-6 h-6 text-emerald-500" /> Charger Availability Schedule
          </h1>
          <p className="text-sm text-slate-500">
            Configure operating hours by day of week for each station.
          </p>
        </div>

        {!stations?.length ? (
          <EmptyState
            title="No chargers registered"
            description="Register a charger first to set its schedule."
          />
        ) : (
          <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-4">
            <select
              value={selectedScheduleStation || stations[0].id}
              onChange={(e) => {
                const sid = Number(e.target.value);
                setSelectedScheduleStation(sid);
                const st = stations.find((x) => x.id === sid);
                if (st?.availability_rules?.length === 7) {
                  setScheduleRules(
                    [...st.availability_rules].sort((a, b) => a.day_of_week - b.day_of_week),
                  );
                }
              }}
              className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
            >
              {stations.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.city})
                </option>
              ))}
            </select>

            <div className="space-y-2.5">
              {scheduleRules.map((r, i) => (
                <div key={r.day_of_week} className="grid grid-cols-12 gap-2 items-center text-sm">
                  <div className="col-span-4 font-medium">{DAY_LABELS[r.day_of_week]}</div>
                  <input
                    type="time"
                    value={r.start_time}
                    onChange={(e) => {
                      const next = [...scheduleRules];
                      next[i] = { ...r, start_time: e.target.value };
                      setScheduleRules(next);
                    }}
                    className="col-span-3 px-2 py-1.5 rounded-lg border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60"
                  />
                  <input
                    type="time"
                    value={r.end_time}
                    onChange={(e) => {
                      const next = [...scheduleRules];
                      next[i] = { ...r, end_time: e.target.value };
                      setScheduleRules(next);
                    }}
                    className="col-span-3 px-2 py-1.5 rounded-lg border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60"
                  />
                  <label className="col-span-2 flex items-center justify-end gap-1.5 text-xs">
                    <input
                      type="checkbox"
                      checked={r.is_available}
                      onChange={(e) => {
                        const next = [...scheduleRules];
                        next[i] = { ...r, is_available: e.target.checked };
                        setScheduleRules(next);
                      }}
                      className="accent-emerald-500"
                    />
                    Open
                  </label>
                </div>
              ))}
            </div>

            <button
              type="button"
              onClick={saveSchedule}
              className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold"
            >
              Save Schedule for {activeStation?.name}
            </button>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          {mode === 'new' ? 'Register a New Charging Station' : 'My Charging Stations'}
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Configure facility details, connector specs, tariff, solar capacity, and GPS coordinates.
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
        <span>Host #{user?.host_id} · {user?.full_name}</span>
        {mode === 'list' && !editing && <Link className="font-semibold underline" to="/host/chargers/new">+ Add Charger</Link>}
      </div>
      {saved && !editing && mode === 'list' && (
        <div role="status" className="rounded-xl border border-emerald-500/40 p-4 text-sm">
          <strong>{saved.name} · Station #{saved.id} · Host #{saved.host_id}</strong>
          <p>{!error && stations?.some((s) => s.id === saved.id)
            ? 'Saved and confirmed in My Chargers.'
            : 'The server accepted this station, but the list could not confirm it. Refresh before adding another.'}</p>
        </div>
      )}
      {(mode === 'new' || editing) && (
        <form
          onSubmit={handleCreate}
          className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4"
        >
          <input
            required
            minLength={3} maxLength={150}
            placeholder="Station Name"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <select
            disabled={!!editing}
            value={form.property_type}
            onChange={(e) => setForm({ ...form, property_type: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          >
            <option value="home">Home</option>
            <option value="shop">Shop</option>
            <option value="commercial">Commercial</option>
            <option value="public">Public</option>
          </select>
          <select
            disabled={!!editing}
            value={form.current_type}
            onChange={(e) =>
              setForm({
                ...form,
                current_type: e.target.value,
                charger_category: e.target.value === 'DC' ? 'fast_dc' : 'fast_ac',
              })
            }
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          >
            <option value="AC">AC</option>
            <option value="DC">DC Fast</option>
          </select>
          <select
            disabled={!!editing}
            value={form.connector_type}
            onChange={(e) => setForm({ ...form, connector_type: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          >
            <option value="Type 2">Type 2</option>
            <option value="CCS2">CCS2</option>
            <option value="Bharat AC-001">Bharat AC-001</option>
            <option value="3-Pin 16A">3-Pin 16A</option>
          </select>
          <label className="grid gap-1 text-sm">Power (kW)
            <input
              type="number"
              step="0.1"
              disabled={!!editing}
              required min="0.1" max="500"
              placeholder="Power (kW)"
              value={form.power_rating_kw}
              onChange={(e) => setForm({ ...form, power_rating_kw: Number(e.target.value) })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
            />
          </label>
          <label className="grid gap-1 text-sm">Selling price (INR/kWh)
            <input
              type="number"
              step="0.01"
              required min="0.01" max="200"
              placeholder="Selling Price (INR/kWh)"
              value={form.price_per_kwh}
              onChange={(e) => setForm({ ...form, price_per_kwh: Number(e.target.value) })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
            />
          </label>
          <label className="grid gap-1 text-sm">Electricity cost (INR/kWh)
            <input
              type="number"
              step="0.01"
              required min="0" max="100"
              placeholder="Electricity Cost (INR/kWh)"
              value={form.electricity_cost_per_kwh}
              onChange={(e) => setForm({ ...form, electricity_cost_per_kwh: Number(e.target.value) })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
            />
          </label>
          <input
            required
            aria-label="State"
            placeholder="State"
            value={form.state}
            onChange={(e) => setForm({ ...form, state: e.target.value })}
            className="rounded-xl bg-emerald-500/10 p-3"
          />
          {form.has_solar && (
            <label className="text-sm">
              Solar capacity (kW){' '}
              <input
                required
                min="0.1"
                max="500"
                step="0.1"
                type="number"
                className="rounded-lg bg-emerald-500/10 p-2 w-24"
                value={form.solar_capacity_kw}
                onChange={(e) => setForm({ ...form, solar_capacity_kw: +e.target.value })}
              />
            </label>
          )}
          {!editing ? (
            <label className="text-sm">
              Ports{' '}
              <input
                type="number"
                required
                min="1"
                max="20"
                className="rounded-lg bg-emerald-500/10 p-2 w-20"
                value={form.port_count}
                onChange={(e) => setForm({ ...form, port_count: +e.target.value })}
              />
            </label>
          ) : (
            <fieldset className="col-span-full space-y-2">
              <legend className="font-semibold">Connectors</legend>
              {ports.map((c, i) => {
                function change(values: Partial<typeof c>) {
                  setPorts(ports.map((item, j) => (i === j ? { ...item, ...values } : item)));
                }
                return (
                  <div key={i} className="flex flex-wrap items-center gap-3 text-sm">
                    <input
                      required
                      minLength={2}
                      placeholder="Connector"
                      aria-label="Connector type"
                      className="p-2 rounded-md bg-emerald-500/10 w-28"
                      value={c.connector_type}
                      onChange={(e) => change({ connector_type: e.target.value })}
                    />
                    <label>
                      Ports{' '}
                      <input
                        required
                        type="number"
                        min={1}
                        max={20}
                        className="p-2 bg-emerald-500/10 w-16"
                        value={c.port_count}
                        onChange={(e) => change({ port_count: +e.target.value })}
                      />
                    </label>
                    <label>
                      kW{' '}
                      <input
                        required
                        type="number"
                        min={0.1}
                        max={form.power_rating_kw}
                        step="any"
                        className="p-2 bg-emerald-500/10 w-20"
                        value={c.max_power_kw}
                        onChange={(e) => change({ max_power_kw: +e.target.value })}
                      />
                    </label>
                    <select
                      aria-label="Connector status"
                      className="p-2 bg-emerald-50 dark:bg-emerald-950 rounded-lg"
                      value={c.status}
                      onChange={(e) => change({ status: e.target.value })}
                    >
                      {['available', 'busy', 'maintenance', 'offline'].map((v) => (
                        <option key={v}>{v}</option>
                      ))}
                    </select>
                    {!c.id && (
                      <button type="button" onClick={() => setPorts(ports.filter((_, j) => j !== i))}>
                        Remove
                      </button>
                    )}
                  </div>
                );
              })}
              <button
                className="text-emerald-500"
                type="button"
                disabled={ports.length >= 20}
                onClick={() =>
                  setPorts([
                    ...ports,
                    {
                      current_type: form.current_type,
                      max_power_kw: form.power_rating_kw,
                      connector_type: form.connector_type,
                      port_count: 1,
                      status: 'available',
                    },
                  ])
                }
              >
                + Add connector
              </button>
            </fieldset>
          )}
          <input
            required
            minLength={2} maxLength={150}
            placeholder="Approx Area / Locality"
            value={form.approx_area}
            onChange={(e) => setForm({ ...form, approx_area: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <input
            required
            placeholder="City"
            value={form.city}
            onChange={(e) => setForm({ ...form, city: e.target.value })}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <input
            required
            minLength={5} maxLength={500}
            placeholder="Full Address (protected until booking approval)"
            value={form.address}
            onChange={(e) => setForm({ ...form, address: e.target.value })}
            className="sm:col-span-2 lg:col-span-3 px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <div className="sm:col-span-2 lg:col-span-3 space-y-3">
            <Travel
              key={version}
              host
              initial={pin}
              center={pin || home}
              onCenter={setPin}
              stations={[]}
              onHost={(p) => {
                setConfirmed(false);
                setPin(p);
                if (p)
                  setForm((f) => ({
                    ...f,
                    city: p.city || f.city,
                    state: p.state || f.state,
                    approx_area: p.area || f.approx_area,
                    address: p.precision ? p.label.slice(0, 500) : f.address,
                  }));
              }}
            />
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                required
                checked={confirmed}
                disabled={!pin}
                onChange={(e) => setConfirmed(e.target.checked)}
              />
              I confirm this pin and address mark the charger entrance.
            </label>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.has_solar}
              onChange={(e) => setForm({ ...form, has_solar: e.target.checked })}
              className="accent-emerald-500"
            />
            Solar Energy Backed
          </label>
          {saveError && (
            <div role="alert" className="col-span-full rounded-xl bg-rose-500/10 p-4 text-sm text-rose-800 dark:text-rose-200">
              <strong>Station save could not be confirmed.</strong> {saveError}
              <p>Check the list below before submitting again.</p>
            </div>
          )}
          <div className="sm:col-span-2 lg:col-span-3 flex justify-end">
            <button
              disabled={saving}
              type="submit"
              className="px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold flex items-center gap-1.5"
            >
              <Plus className="w-4 h-4" /> {saving ? 'Saving…' : editing ? 'Save charger' : 'Register Charging Station'}
            </button>
          </div>
        </form>
      )}

      {error ? (
        <LoadFailure error={error} retry={refetch} />
      ) : isLoading ? (
        <LoadingSkeleton count={3} />
      ) : saved && mode === 'list' && !stations?.length ? (
        <button type="button" className="underline" onClick={() => refetch()}>Refresh My Chargers</button>
      ) : !stations || stations.length === 0 ? (
        <EmptyState
          title="No chargers registered yet"
          description="No saved charging station is linked to this host account. Host verification and station registration are separate steps."
          action={mode === 'list' && <Link className="underline font-semibold" to="/host/chargers/new">Register your first station</Link>}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {stations.map((s) => (
            <div
              key={s.id}
              className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-bold text-slate-900 dark:text-white">{s.name}</h3>
                  <span className="text-xs">Station #{s.id} · Host #{s.host_id}{!s.is_active && ' · Disabled by admin'}</span>
                  <p className="text-xs text-slate-500">
                    {s.address} • {s.city}
                  </p>
                </div>
                <StatusBadge status={s.availability_status} />
              </div>
              <div className="text-xs text-slate-600 dark:text-slate-300">
                {s.power_rating_kw} kW ({s.current_type}) • Selling: ₹{s.price_per_kwh}/kWh • Elec Cost:
                ₹{s.electricity_cost_per_kwh}/kWh
              </div>
              <div className="flex items-center gap-2 pt-2 border-t border-slate-100 dark:border-emerald-900/60">
                <button
                  type="button"
                  className="text-sm text-emerald-600"
                  onClick={() => {
                    setEditing(s);
                    setConfirmed(false);
                    setVersion((v) => v + 1);
                    setPin({ lat: s.latitude, lon: s.longitude, label: s.address });
                    setPorts(s.connectors.map((c) => ({ ...c, max_power_kw: Number(c.max_power_kw) })));
                    setForm({
                      ...form,
                      solar_capacity_kw: Number(s.solar_capacity_kw || 0),
                      name: s.name,
                      address: s.address,
                      approx_area: s.approx_area,
                      city: s.city,
                      state: s.state,
                      current_type: s.current_type,
                      property_type: s.property_type,
                      connector_type: s.connectors[0]?.connector_type || '',
                      price_per_kwh: Number(s.price_per_kwh),
                      electricity_cost_per_kwh: Number(s.electricity_cost_per_kwh),
                      power_rating_kw: Number(s.power_rating_kw),
                      has_solar: s.has_solar,
                    });
                    window.scrollTo({ top: 0, behavior: 'smooth' });
                  }}
                >
                  Edit
                </button>
                <button
                  type="button"
                  onClick={() => toggleStatus(s)}
                  className="px-3 py-1.5 rounded-xl border border-emerald-500/40 text-xs font-semibold text-emerald-700 dark:text-emerald-300 flex items-center gap-1"
                >
                  <Power className="w-3.5 h-3.5" />
                  {s.availability_status === 'available' ? 'Set Offline' : 'Set Available'}
                </button>
                <button
                  type="button"
                  onClick={() => setDeleteTarget(s)}
                  className="ml-auto px-3 py-1.5 rounded-xl border border-rose-500/40 text-rose-600 dark:text-rose-300 text-xs font-semibold flex items-center gap-1"
                >
                  <Trash2 className="w-3.5 h-3.5" /> Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Charging Station?"
        message={`Delete "${deleteTarget?.name}"? Stations with active or accepted bookings cannot be deleted.`}
        confirmLabel="Delete Station"
        danger
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
};
