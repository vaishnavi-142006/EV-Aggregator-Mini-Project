import { ShieldCheck, FlaskConical, Circle } from 'lucide-react';
import type { ChargingStation } from '../types';

export function StationBadge({
  station,
}: {
  station: Pick<ChargingStation, 'host_verified' | 'is_demo_sample'>;
}) {
  const style = 'inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border ';
  if (station.is_demo_sample)
    return (
      <span className={style + 'bg-amber-500/15 text-amber-800 dark:text-amber-200 border-amber-500/30'}>
        <FlaskConical size={13} />
        Demo Station
      </span>
    );
  if (station.host_verified)
    return (
      <span
        className={style + 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30'}
      >
        <ShieldCheck size={13} />
        Verified Host
      </span>
    );
  return (
    <span className={style + 'text-slate-500 dark:text-slate-300 border-slate-500/30'}>
      <Circle size={12} />
      Unverified Host
    </span>
  );
}
