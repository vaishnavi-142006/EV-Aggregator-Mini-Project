import { StationBadge } from './StationBadge';
import React from 'react';
import { MapPin, Zap, Sun, Heart, Navigation, Clock, Star } from 'lucide-react';
import { ChargingStation } from '../types';
import { StatusBadge } from './UIPrimitives';

interface StationCardProps {
  station: ChargingStation;
  onDirections?: (s: ChargingStation) => void;
  onBook?: (station: ChargingStation) => void;
  onToggleFavorite?: (stationId: number) => void;
  showFavorite?: boolean;
}

export const StationCard: React.FC<StationCardProps> = ({
  station,
  onBook,
  onDirections,
  onToggleFavorite,
  showFavorite = true,
}) => {
  const directionsUrl = '/stations?station=' + station.id;

  return (
    <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 shadow-sm hover:shadow-lg hover:border-emerald-500/50 transition-all flex flex-col justify-between">
      <div>
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h3 className="text-base font-bold text-slate-900 dark:text-white leading-snug">
                {station.name}
              </h3>
              <StationBadge station={station} />
              {station.has_solar && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30">
                  <Sun className="w-3.5 h-3.5" /> Solar
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 flex items-center gap-1">
              <MapPin className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
              <span>
                {station.approx_area}, {station.city}
                {station.distance_km !== null && station.distance_km !== undefined
                  ? ` • ${station.distance_km} km`
                  : ''}
              </span>
            </p>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <StatusBadge status={station.availability_status} />
            {showFavorite && onToggleFavorite && (
              <button
                type="button"
                onClick={() => onToggleFavorite(station.id)}
                aria-label="Toggle favorite"
                className="p-1.5 rounded-xl border border-slate-200 dark:border-emerald-800/70 hover:bg-rose-500/10"
              >
                <Heart
                  className={`w-4 h-4 ${
                    station.is_favorite ? 'fill-rose-500 text-rose-500' : 'text-slate-400'
                  }`}
                />
              </button>
            )}
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2 my-4 p-3 rounded-xl bg-slate-50 dark:bg-emerald-950/60 border border-slate-200/70 dark:border-emerald-900/60 text-center">
          <div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">Tariff</div>
            <div className="text-sm font-bold text-emerald-700 dark:text-emerald-300">
              ₹{Number(station.price_per_kwh).toFixed(2)}/kWh
            </div>
          </div>
          <div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">Power</div>
            <div className="text-sm font-bold text-slate-900 dark:text-white flex items-center justify-center gap-1">
              <Zap className="w-3.5 h-3.5 text-emerald-500" />
              {station.power_rating_kw} kW ({station.current_type})
            </div>
          </div>
          <div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">Rating</div>
            <div className="text-sm font-bold text-slate-900 dark:text-white flex items-center justify-center gap-1">
              <Star className="w-3.5 h-3.5 fill-amber-400 text-amber-400" />
              {Number(station.average_rating).toFixed(1)} ({station.review_count})
            </div>
          </div>
        </div>

        <div className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
          <div className="flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5 text-emerald-500" />
            <span>
              Hours: {station.open_time} – {station.close_time} • {station.property_type.toUpperCase()}
            </span>
          </div>
          <div className="flex flex-wrap gap-1 pt-1">
            {station.connectors.map((c) => (
              <span
                key={c.id}
                className="px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-800 dark:text-emerald-300 border border-emerald-500/20 text-[11px] font-medium"
              >
                {c.connector_type} ({c.max_power_kw} kW × {c.port_count})
              </span>
            ))}
          </div>
          {station.amenities && (
            <p className="text-[11px] text-slate-500 dark:text-slate-400 pt-1">
              Amenities: {station.amenities}
            </p>
          )}
          {station.address_masked && (
            <p className="text-[11px] text-amber-600 dark:text-amber-300/90">
              Exact residential address revealed after booking acceptance.
            </p>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2 mt-4 pt-3 border-t border-slate-100 dark:border-emerald-900/60">
        {onBook && (
          <button
            type="button"
            onClick={() => onBook(station)}
            disabled={station.availability_status === 'offline'}
            className="flex-1 py-2 px-3 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-semibold transition"
          >
            Book Charging Slot
          </button>
        )}
        <a
          href={directionsUrl}
          onClick={
            onDirections
              ? (e) => {
                  e.preventDefault();
                  onDirections(station);
                }
              : undefined
          }
          rel="noreferrer"
          className="inline-flex items-center gap-1 py-2 px-3 rounded-xl border border-slate-200 dark:border-emerald-800 text-slate-700 dark:text-emerald-200 hover:bg-slate-100 dark:hover:bg-emerald-900/50 text-xs font-medium"
        >
          <Navigation className="w-3.5 h-3.5" /> Directions
        </a>
      </div>
    </div>
  );
};
