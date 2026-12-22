import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { refreshListings } from '../../components/HostStations';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ShieldCheck,
  Users,
  PlugZap,
  IndianRupee,
  Check,
  X,
  Ban,
  RotateCcw,
  EyeOff,
  Cpu,
} from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { adminApi, mlApi } from '../../services/endpoints';
import { EmptyState, LoadingSkeleton, StatusBadge } from '../../components/UIPrimitives';
import { useToast } from '../../context/ToastContext';
import { api, extractErrorMessage } from '../../services/api';

export const AdminDashboardPage: React.FC = () => {
  const { data, isLoading, isError, refetch } = useQuery<any>({
    queryKey: ['admin-dashboard'],
    queryFn: adminApi.dashboard,
    refetchOnWindowFocus: true,
    refetchInterval: 30000,
  });
  const [search, setSearch] = useState('');
  if (isLoading) return <LoadingSkeleton count={4} />;
  if (isError) {
    return (
      <EmptyState
        title="Unable to load Admin Dashboard"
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
    );
  }
  const s = data?.stats || {};
  const hosts: Array<{
    host_id: number; name: string; verification_status: string; account_active: boolean;
    stations: Array<{ id: number; name: string; is_active: boolean; status: string }>;
  }> = data?.host_listings || [];
  const needle = search.toLowerCase().trim();
  const matching = hosts.filter((h) => [h.name, '#' + h.host_id, ...h.stations.map((st) => st.name)]
    .some((text) => text.toLowerCase().includes(needle)));

  const kpis = [
    {
      label: 'Total EV Users',
      value: s.total_ev_users ?? 0,
      icon: <Users className="w-5 h-5 text-emerald-400" />,
    },
    {
      label: 'Hosts (Verified / Total)',
      value: `${s.verified_hosts ?? 0} / ${s.total_hosts ?? 0}`,
      icon: <ShieldCheck className="w-5 h-5 text-emerald-400" />,
    },
    {
      label: 'Pending Verifications',
      value: s.pending_verifications ?? 0,
      icon: <ShieldCheck className="w-5 h-5 text-amber-400" />,
    },
    {
      label: 'Stations (Active / Total)',
      value: `${s.active_stations ?? 0} / ${s.total_stations ?? 0}`,
      icon: <PlugZap className="w-5 h-5 text-emerald-400" />,
    },
    {
      label: 'Bookings (Completed / Total)',
      value: `${s.completed_bookings ?? 0} / ${s.total_bookings ?? 0}`,
      icon: <PlugZap className="w-5 h-5 text-emerald-400" />,
    },
    {
      label: 'Energy Delivered',
      value: `${s.total_energy_kwh ?? 0} kWh`,
      icon: <Cpu className="w-5 h-5 text-emerald-400" />,
    },
    {
      label: 'Transaction Volume',
      value: `₹${s.total_transaction_value_inr ?? 0}`,
      icon: <IndianRupee className="w-5 h-5 text-emerald-400" />,
    },
    {
      label: 'Platform Commission',
      value: `₹${s.platform_commission_inr ?? 0}`,
      icon: <IndianRupee className="w-5 h-5 text-emerald-400" />,
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Administrator Control Center</h1>
        <p className="text-sm text-slate-500">
          Live platform metrics, host verifications, transactions, and governance.
        </p>
      </div>

      <section aria-label="Hosts and stations" className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-3">
        <div className="flex flex-wrap justify-between items-center gap-3">
          <h2 className="font-bold">Hosts and stations</h2>
          <button className="text-sm font-semibold underline" onClick={() => refetch()}>Refresh</button>
        </div>
        <input aria-label="Find a host or station" className="w-full rounded-xl p-3 text-sm bg-slate-50 dark:bg-emerald-950/60 border border-slate-200 dark:border-emerald-800"
          value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search by host, host ID or station" />
        <div className="max-h-72 overflow-y-auto divide-y divide-slate-200 dark:divide-emerald-900/60">
          {!Array.isArray(data?.host_listings) ? <p>Host listing data is unavailable. Check the API deployment.</p>
            : !matching.length && <p className="text-sm">No matching hosts.</p>}
          {matching.map((h) => (
            <div key={h.host_id} className="py-3 text-sm grid sm:grid-cols-2 gap-2 break-words">
              <div>
                <strong>{h.name} · Host #{h.host_id}</strong>
                <span className="ml-2 text-xs">{h.stations.length} {h.stations.length === 1 ? 'station' : 'stations'}</span>
                <div className="mt-1">Verification <StatusBadge status={h.verification_status} /></div>
                {!h.account_active && <p>Account inactive or suspended</p>}
              </div>
              <div>
                {!h.stations.length && <p>No station registered</p>}
                {h.stations.map((st) => (
                  <p key={st.id}>{st.name} #{st.id} · {!st.is_active ? 'Disabled' :
                    !h.account_active || h.verification_status !== 'approved' ? 'Hidden from drivers' : st.status}</p>
                ))}
              </div>
            </div>
          ))}
        </div>
        <div className="flex flex-wrap gap-4 text-sm text-emerald-700 dark:text-emerald-400 font-semibold">
          <Link to="/admin/verifications">Review applications</Link>
          <Link to="/admin/stations">Manage stations</Link>
        </div>
      </section>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {kpis.map((k) => (
          <div
            key={k.label}
            className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4"
          >
            <div className="w-9 h-9 rounded-xl bg-emerald-500/10 flex items-center justify-center mb-2">
              {k.icon}
            </div>
            <div className="text-lg font-bold text-slate-900 dark:text-white">{k.value}</div>
            <div className="text-xs text-slate-500">{k.label}</div>
          </div>
        ))}
      </div>

      <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5">
        <h2 className="font-bold text-slate-900 dark:text-white mb-4">
          Monthly Transaction Growth &amp; Commission (INR)
        </h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data?.monthly_growth || []}>
              <XAxis dataKey="month" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="transaction_value_inr" fill="#10b981" name="Gross Volume ₹" />
              <Bar dataKey="commission_inr" fill="#f59e0b" name="Commission ₹" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};

export const AdminSectionPage: React.FC<{
  section:
    | 'users'
    | 'verifications'
    | 'stations'
    | 'bookings'
    | 'payments'
    | 'reviews'
    | 'support'
    | 'analytics'
    | 'audit'
    | 'settings';
}> = ({ section }) => {
  const { showToast } = useToast();
  const queryClient = useQueryClient();
  const [reviewed, setReviewed] = useState<Record<number, boolean>>({});
  const [opened, setOpened] = useState<Record<number, boolean>>({});
  const [remarks, setRemarks] = useState<Record<number, string>>({});
  const [settingKey, setSettingKey] = useState('platform_commission_pct');
  const [settingVal, setSettingVal] = useState('10');

  const { data: users } = useQuery({
    queryKey: ['admin-users'],
    queryFn: () => adminApi.users(),
    enabled: section === 'users',
  });
  const { data: verifications } = useQuery({
    queryKey: ['admin-vers'],
    queryFn: () => adminApi.verifications(),
    enabled: section === 'verifications',
    refetchInterval: 15000,
  });
  const { data: stations } = useQuery({
    queryKey: ['admin-stations'],
    queryFn: adminApi.stations,
    enabled: section === 'stations',
  });
  const { data: bookings } = useQuery({
    queryKey: ['admin-bookings'],
    queryFn: adminApi.bookings,
    refetchInterval: 15000,
    enabled: section === 'bookings',
  });
  const { data: payments } = useQuery({
    queryKey: ['admin-payments'],
    queryFn: adminApi.payments,
    enabled: section === 'payments',
  });
  const { data: reviews } = useQuery({
    queryKey: ['admin-reviews'],
    queryFn: adminApi.reviews,
    enabled: section === 'reviews',
  });
  const { data: tickets } = useQuery({
    queryKey: ['admin-tickets'],
    queryFn: adminApi.tickets,
    enabled: section === 'support',
  });
  const { data: logs } = useQuery({
    queryKey: ['admin-logs'],
    queryFn: adminApi.auditLogs,
    enabled: section === 'audit',
  });
  const { data: settings } = useQuery({
    queryKey: ['admin-settings'],
    queryFn: adminApi.settings,
    enabled: section === 'settings',
  });
  const { data: forecast } = useQuery({
    queryKey: ['admin-ml'],
    queryFn: () => mlApi.forecast({ city: 'Davanagere', charger_type: 'AC' }),
    enabled: section === 'analytics',
  });

  if (section === 'verifications') {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Host Verification Applications</h1>
        <div className="space-y-4">
          {(verifications || []).map((v: any) => (
            <div
              key={v.id}
              className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-3"
            >
              <div className="flex items-center justify-between flex-wrap gap-2">
                <div>
                  <h3 className="font-bold text-slate-900 dark:text-white">
                    {v.applicant_name} ({v.property_type})
                  </h3>
                  <p className="text-xs text-slate-500">
                    Phone: {v.contact_phone} • Parking: {v.parking_details}
                  </p>
                </div>
                <StatusBadge status={v.status} />
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300">{v.facility_description}</p>
              {v.documents?.map((doc: any) => (
                <button
                  key={doc.id}
                  className="block text-sm underline text-emerald-500 break-all"
                  type="button"
                  onClick={async () => {
                    try {
                      const file = await api.get('/hosts/verification/documents/' + doc.id + '/download', {
                        responseType: 'blob',
                      });
                      const link = document.createElement('a');
                      link.href = URL.createObjectURL(file.data);
                      link.download = doc.original_filename;
                      link.click();
                      setOpened((prev) => ({ ...prev, [doc.id]: true }));
                      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
                    } catch {
                      showToast('Document unavailable', 'error');
                    }
                  }}
                >
                  Download #{doc.id} · {doc.document_type.replace(/_/g, ' ')} · {doc.original_filename}
                </button>
              ))}
              <p className="text-xs">Ownership declaration • {v.ownership_declaration}</p>
              {v.status === 'pending' && (
                <>
                  <p className="text-xs font-semibold">
                    {v.safety_confirmed
                      ? 'Confirmed by applicant • Dedicated circuit, earthing, overcurrent and earth-leakage protection, weather-rated cable and enclosure.'
                      : 'Incomplete or older checklist. Reject with instructions to resubmit the new form.'}
                  </p>
                  <p className="text-xs text-slate-500">
                    Download and review the latest files before approval. Use fictional evidence only.
                  </p>
                  {[
                    ['identity_demo_doc', 'The fictional identity matches the application'],
                    ['charger_photo', 'The image shows the listed charger'],
                  ].map(([kind, label]) => {
                    const id = v.evidence?.[kind];
                    return (
                      <label key={kind} className="flex gap-2 text-sm items-center">
                        <input
                          type="checkbox"
                          className="accent-emerald-600"
                          disabled={!id || !opened[id]}
                          checked={!!reviewed[id]}
                          onChange={(e) => setReviewed({ ...reviewed, [id]: e.target.checked })}
                        />
                        {label} {id ? '(file #' + id + ')' : '— file missing'}
                      </label>
                    );
                  })}
                  <div className="flex flex-wrap items-center gap-2 pt-2">
                    <input
                      type="text"
                      placeholder="Administrator remarks..."
                      value={remarks[v.id] || ''}
                      onChange={(e) => setRemarks({ ...remarks, [v.id]: e.target.value })}
                      className="flex-1 min-w-[200px] px-3 py-1.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-xs"
                    />
                    <button
                      type="button"
                      onClick={async () => {
                        try {
                          await adminApi.decideVerification(
                            v.id,
                            'approved',
                            remarks[v.id] || 'Approved after checking both sample files',
                            {
                              identity_document_id: v.evidence.identity_demo_doc,
                              charger_photo_id: v.evidence.charger_photo,
                            },
                          );
                          showToast('Host approved!', 'success');
                          refreshListings(queryClient);
                        } catch (err) {
                          showToast(extractErrorMessage(err), 'error');
                        }
                      }}
                      disabled={
                        !v.safety_confirmed ||
                        !reviewed[v.evidence?.identity_demo_doc] ||
                        !reviewed[v.evidence?.charger_photo]
                      }
                      className="disabled:opacity-40 disabled:cursor-not-allowed px-3.5 py-2 rounded-xl bg-emerald-600 text-white text-xs font-semibold flex items-center gap-1"
                    >
                      <Check className="w-3.5 h-3.5" /> Approve
                    </button>
                    <button
                      type="button"
                      onClick={async () => {
                        try {
                          await adminApi.decideVerification(
                            v.id,
                            'rejected',
                            remarks[v.id] || 'Requires correction',
                          );
                          showToast('Application rejected', 'info');
                          refreshListings(queryClient);
                        } catch (err) {
                          showToast(extractErrorMessage(err), 'error');
                        }
                      }}
                      className="px-3.5 py-2 rounded-xl bg-rose-600 text-white text-xs font-semibold flex items-center gap-1"
                    >
                      <X className="w-3.5 h-3.5" /> Reject
                    </button>
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (section === 'users') {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Registered Users &amp; Hosts</h1>
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-emerald-950/60 text-xs text-slate-500">
              <tr>
                <th className="py-3 px-4">Name / Email</th>
                <th className="py-3 px-4">Role</th>
                <th className="py-3 px-4">City</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-emerald-900/50">
              {(users || []).map((u: any) => (
                <tr key={u.id}>
                  <td className="py-3 px-4">
                    <div className="font-semibold">{u.full_name}</div>
                    <div className="text-xs text-slate-500">{u.email}</div>
                  </td>
                  <td className="py-3 px-4 capitalize">{u.role.replace('_', ' ')}</td>
                  <td className="py-3 px-4">{u.city || '—'}</td>
                  <td className="py-3 px-4">
                    <StatusBadge status={u.is_suspended ? 'suspended' : u.is_active ? 'active' : 'inactive'} />
                    {u.role === 'charging_host' && (
                      <div className="mt-1 text-xs">
                        Host #{u.host_id} · Verification <StatusBadge status={u.host_status || 'not_submitted'} />
                      </div>
                    )}
                  </td>
                  <td className="py-3 px-4 text-right">
                    {u.role !== 'admin' && (
                      <button
                        type="button"
                        onClick={async () => {
                          await adminApi.suspendUser(u.id, !u.is_suspended, 'Admin action');
                          refreshListings(queryClient);
                          showToast('User status updated', 'info');
                        }}
                        className="px-3 py-1.5 rounded-lg border border-slate-200 dark:border-emerald-800 text-xs font-semibold inline-flex items-center gap-1"
                      >
                        <Ban className="w-3.5 h-3.5" /> {u.is_suspended ? 'Reactivate' : 'Suspend'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (section === 'stations') {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Registered Charging Stations</h1>
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-emerald-950/60 text-xs text-slate-500">
              <tr>
                <th className="py-3 px-4">Station</th>
                <th className="py-3 px-4">City</th>
                <th className="py-3 px-4">Power / Tariff</th>
                <th className="py-3 px-4">Listing</th>
                <th className="py-3 px-4">Charger status</th>
                <th className="py-3 px-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-emerald-900/50">
              {(stations || []).map((s: any) => (
                <tr key={s.id}>
                  <td className="py-3 px-4 font-semibold">{s.name}</td>
                  <td className="py-3 px-4">{s.city}</td>
                  <td className="py-3 px-4">
                    {s.power_rating_kw} kW • ₹{s.price_per_kwh}/kWh
                  </td>
                  <td className="py-3 px-4">
                    <span className="font-semibold">{s.is_active ? 'Enabled' : 'Disabled'}</span>
                    <div className="text-xs">{s.is_demo_sample ? 'Demo station' : s.host_verified ? 'Verified host' : 'Check host verification'}</div>
                  </td>
                  <td className="py-3 px-4">
                    <StatusBadge status={s.availability_status} />
                  </td>
                  <td className="py-3 px-4 text-right">
                    <button
                      type="button"
                      onClick={async () => {
                        await adminApi.toggleStation(s.id);
                        refreshListings(queryClient);
                        showToast('Station toggled', 'info');
                      }}
                      className="px-3 py-1.5 rounded-lg border border-emerald-500/40 text-xs font-semibold"
                    >
                      {s.is_active ? 'Disable' : 'Enable'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (section === 'payments') {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          Payments &amp; Simulated Refunds
        </h1>
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-emerald-950/60 text-xs text-slate-500">
              <tr>
                <th className="py-3 px-4">Transaction</th>
                <th className="py-3 px-4">Customer</th>
                <th className="py-3 px-4">Amount</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Refund</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-emerald-900/50">
              {(payments || []).map((p: any) => (
                <tr key={p.id}>
                  <td className="py-3 px-4 font-mono text-xs">{p.transaction_id}</td>
                  <td className="py-3 px-4">{p.customer_name}</td>
                  <td className="py-3 px-4 font-bold">₹{p.gross_amount_inr}</td>
                  <td className="py-3 px-4">
                    <StatusBadge status={p.status} />
                  </td>
                  <td className="py-3 px-4 text-right">
                    {p.status === 'completed' && (
                      <button
                        type="button"
                        onClick={async () => {
                          await adminApi.refund(p.id, 'Admin requested full refund');
                          queryClient.invalidateQueries({ queryKey: ['admin-payments'] });
                          showToast('Refund requested. Check the payment status.', 'info');
                        }}
                        className="px-3 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-semibold inline-flex items-center gap-1"
                      >
                        <RotateCcw className="w-3.5 h-3.5" /> Refund
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (section === 'reviews') {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Reviews Moderation</h1>
        <div className="space-y-3">
          {(reviews || []).map((r: any) => (
            <div
              key={r.id}
              className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-4 flex items-center justify-between gap-4"
            >
              <div>
                <div className="text-sm font-bold">
                  {r.rating} ★ • {r.review_direction}{' '}
                  {r.is_reported && (
                    <span className="text-rose-500 text-xs">(Reported: {r.report_reason})</span>
                  )}
                </div>
                <p className="text-xs text-slate-500 mt-1">{r.comment}</p>
              </div>
              <button
                type="button"
                onClick={async () => {
                  await adminApi.moderateReview(r.id, !r.is_hidden, 'Admin moderation');
                  queryClient.invalidateQueries({ queryKey: ['admin-reviews'] });
                  showToast('Review visibility updated', 'info');
                }}
                className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-emerald-800 text-xs font-semibold flex items-center gap-1"
              >
                <EyeOff className="w-3.5 h-3.5" /> {r.is_hidden ? 'Unhide' : 'Hide'}
              </button>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (section === 'bookings') {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Bookings and charging sessions</h1>
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-emerald-950/60 text-xs text-slate-500">
              <tr>
                <th className="py-3 px-4">Reference</th>
                <th className="py-3 px-4">Station ID</th>
                <th className="py-3 px-4">Window</th>
                <th className="py-3 px-4">Est. Cost</th>
                <th className="py-3 px-4">Session</th>
                <th className="py-3 px-4">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-emerald-900/50">
              {(bookings || []).map((b: any) => (
                <tr key={b.id}>
                  <td className="py-3 px-4 font-mono text-xs">{b.booking_reference}</td>
                  <td className="py-3 px-4">#{b.station_id}</td>
                  <td className="py-3 px-4 text-xs">{new Date(b.start_time).toLocaleString()}</td>
                  <td className="py-3 px-4">₹{b.estimated_cost_inr}</td>
                  <td className="py-3 px-4">
                    {b.session
                      ? (b.session.simulated ? 'Simulated · ' : '') +
                        b.session.status +
                        ' · ' +
                        b.session.kwh +
                        ' kWh · ₹' +
                        b.session.cost
                      : '—'}
                  </td>
                  <td className="py-3 px-4">
                    <StatusBadge status={b.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (section === 'support') {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Support Tickets</h1>
        <div className="space-y-3">
          {(tickets || []).map((t: any) => (
            <div
              key={t.id}
              className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-2"
            >
              <div className="flex justify-between">
                <span className="font-bold text-sm">
                  {t.subject} ({t.category})
                </span>
                <StatusBadge status={t.status} />
              </div>
              <p className="text-xs text-slate-500">{t.description}</p>
              <button
                type="button"
                onClick={async () => {
                  await adminApi.updateTicket(t.id, 'resolved', 'Resolved by platform administrator');
                  queryClient.invalidateQueries({ queryKey: ['admin-tickets'] });
                  showToast('Ticket resolved', 'success');
                }}
                className="px-3 py-1.5 rounded-xl bg-emerald-600 text-white text-xs font-semibold"
              >
                Mark Resolved
              </button>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (section === 'analytics') {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          Platform AI &amp; Demand Analytics
        </h1>
        <p className="text-xs text-slate-500">
          {forecast?.disclaimer} • Model MAE: {forecast?.evaluation?.model_mae}
        </p>
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={forecast?.hourly_forecast || []}>
              <XAxis dataKey="hour_label" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="predicted_sessions" fill="#10b981" name="Predicted Sessions" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    );
  }

  if (section === 'audit') {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          Security &amp; Action Audit Logs
        </h1>
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 dark:bg-emerald-950/60 text-slate-500">
              <tr>
                <th className="py-2.5 px-4">Timestamp</th>
                <th className="py-2.5 px-4">Action</th>
                <th className="py-2.5 px-4">Entity</th>
                <th className="py-2.5 px-4">Actor ID</th>
                <th className="py-2.5 px-4">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-emerald-900/50 font-mono">
              {(logs || []).map((l: any) => (
                <tr key={l.id}>
                  <td className="py-2 px-4">{new Date(l.created_at).toLocaleString()}</td>
                  <td className="py-2 px-4 font-bold text-emerald-600 dark:text-emerald-400">{l.action}</td>
                  <td className="py-2 px-4">
                    {l.entity_type} #{l.entity_id}
                  </td>
                  <td className="py-2 px-4">{l.actor_user_id ?? '—'}</td>
                  <td className="py-2 px-4 truncate max-w-xs">{l.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Platform Settings</h1>
      <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <label className="text-sm font-semibold">Platform commission (%) on new checkouts</label>
          <input
            value={settingVal}
            onChange={(e) => setSettingVal(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <button
            type="button"
            onClick={async () => {
              try {
                await adminApi.saveSetting({ setting_key: settingKey, setting_value: settingVal });
              } catch (e) {
                showToast(extractErrorMessage(e), 'error');
                return;
              }
              queryClient.invalidateQueries({ queryKey: ['admin-settings'] });
              showToast('Platform setting saved', 'success');
            }}
            className="px-4 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold"
          >
            Save Setting
          </button>
        </div>
        <div className="divide-y divide-slate-100 dark:divide-emerald-900/50 text-xs pt-2">
          {(settings || []).map((s: any) => (
            <div key={s.key} className="py-2 flex justify-between">
              <span className="font-mono font-semibold">{s.key}</span>
              <span>{s.value}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
