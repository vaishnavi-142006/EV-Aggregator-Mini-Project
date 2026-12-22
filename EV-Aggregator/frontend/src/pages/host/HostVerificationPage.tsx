import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ShieldCheck, Upload, AlertCircle } from 'lucide-react';
import { hostApi } from '../../services/endpoints';
import { LoadingSkeleton, StatusBadge } from '../../components/UIPrimitives';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage } from '../../services/api';

export const HostVerificationPage: React.FC = () => {
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const { data: hostProfile } = useQuery({
    queryKey: ['host-profile'],
    queryFn: hostApi.profile,
    refetchInterval: 15000,
  });
  const { data: history, isLoading } = useQuery({
    queryKey: ['host-verifications'],
    queryFn: hostApi.verifications,
    refetchInterval: 15000,
  });

  const [form, setForm] = useState({
    applicant_name: '',
    contact_phone: '',
    property_type: 'home',
    facility_description: '',
    parking_details: '',
    ownership_declaration: '',
    safety_dedicated_circuit_ok: false,
    safety_earth_leakage_ok: false,
    safety_weather_cable_ok: false,
    safety_earthing_ok: false,
    safety_mcb_ok: false,
    safety_weatherproof_ok: false,
    safety_fire_extinguisher_ok: false,
    consent_accepted: false,
    is_demo_verification: true,
  });
  const [submitting, setSubmitting] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const requiredFiles = [
    { kind: 'identity_demo_doc', title: 'Fictional identity document', accept: '.jpg,.jpeg,.png,.webp,.pdf' },
    { kind: 'charger_photo', title: 'Charger photo', accept: '.jpg,.jpeg,.png,.webp' },
  ];

  const refresh = async () => {
    await Promise.all(
      ['host-verifications', 'host-profile', 'host-dashboard'].map((key) =>
        queryClient.invalidateQueries({ queryKey: [key] }),
      ),
    );
  };

  const upload = async (id: number, kind: string, file: File) => {
    const fd = new FormData();
    fd.append('document_type', kind);
    fd.append('is_demo_synthetic', 'true');
    fd.append('file', file);
    await hostApi.uploadDocument(id, fd);
  };

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    setSubmitting(true);
    setUploadError('');
    let created = false;
    try {
      const files = requiredFiles.map(({ kind }) => fd.get(kind));
      if (files.some((f) => !(f instanceof File) || !f.size || f.size > 5 * 1024 * 1024))
        throw new Error('Choose both files, up to 5 MB each.');
      const application = await hostApi.submitVerification(form);
      created = true;
      for (const [i, file] of files.entries()) {
        await upload(application.id, requiredFiles[i].kind, file as File);
      }
      showToast('Application and both files submitted for review.', 'success');
    } catch (err) {
      const message =
        (created ? 'Application saved. Add missing files below. ' : '') + extractErrorMessage(err);
      setUploadError(message);
      showToast(message, 'error');
    } finally {
      await refresh();
      setSubmitting(false);
    }
  }

  async function attach(e: React.FormEvent<HTMLFormElement>, id: number) {
    e.preventDefault();
    const target = e.currentTarget;
    const fd = new FormData(target);
    const file = fd.get('file');
    if (!(file instanceof File) || !file.size || file.size > 5 * 1024 * 1024)
      return showToast('Choose a file up to 5 MB.', 'error');
    setSubmitting(true);
    try {
      await upload(id, String(fd.get('kind')), file);
      target.reset();
      setUploadError('');
      showToast('File added. The administrator can now review it.', 'success');
    } catch (err) {
      setUploadError(extractErrorMessage(err));
      showToast(extractErrorMessage(err), 'error');
    } finally {
      await refresh();
      setSubmitting(false);
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-emerald-500" /> Host Verification &amp; Safety Checklist
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Approval unlocks bookings in this academic project. It does not certify electrical safety.
          </p>
        </div>
        {hostProfile && <StatusBadge status={hostProfile.verification_status} />}
      </div>

      {hostProfile?.verification_status === 'approved' && (
        <div className="rounded-xl border border-emerald-500/40 p-4 text-sm space-y-2">
          <strong>Host #{hostProfile.id} approved</strong>
          <p>Check your station list. A charger needs its own location, connector and price before drivers can find it.</p>
          <Link className="font-semibold underline" to="/host/chargers">Check My Chargers</Link>
        </div>
      )}

      <div className="rounded-xl bg-amber-500/10 border border-amber-500/30 px-4 py-3 text-xs text-amber-800 dark:text-amber-200 flex items-center gap-2">
        <AlertCircle className="w-4 h-4 shrink-0" />
        <span>
          <strong>Academic Demo Verification:</strong> Use a fictional applicant and a sample charger image.
          For the identity document, create a PDF with the fictional name and the words “Demo only”. Never
          upload real ID cards or personal records.
        </span>
      </div>

      {hostProfile && !['pending', 'approved', 'suspended'].includes(hostProfile.verification_status) && (
        <form
          onSubmit={handleSubmit}
          className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-4"
        >
          <h2 className="font-bold text-slate-900 dark:text-white">
            {hostProfile?.verification_status === 'rejected'
              ? 'Correct & Resubmit Verification'
              : 'Submit Verification Application'}
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <input
              required
              minLength={2}
              maxLength={120}
              placeholder="Applicant Full Name"
              value={form.applicant_name}
              onChange={(e) => setForm({ ...form, applicant_name: e.target.value })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
            />
            <input
              required
              minLength={8}
              maxLength={20}
              placeholder="Contact Phone"
              value={form.contact_phone}
              onChange={(e) => setForm({ ...form, contact_phone: e.target.value })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
            />
            <select
              value={form.property_type}
              onChange={(e) => setForm({ ...form, property_type: e.target.value })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
            >
              <option value="home">Home Driveway</option>
              <option value="shop">Shop Front</option>
              <option value="commercial">Commercial Hub</option>
              <option value="public">Public Parking</option>
            </select>
            <input
              required
              minLength={3}
              maxLength={255}
              placeholder="Parking Details (e.g. 2 covered EV bays)"
              value={form.parking_details}
              onChange={(e) => setForm({ ...form, parking_details: e.target.value })}
              className="px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
            />
          </div>
          <textarea
            required
            rows={3}
            minLength={10}
            maxLength={2000}
            placeholder="Describe charger model, power rating, and access instructions..."
            value={form.facility_description}
            onChange={(e) => setForm({ ...form, facility_description: e.target.value })}
            className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />
          <input
            required
            minLength={5}
            maxLength={255}
            placeholder="Ownership / Authorization Declaration"
            value={form.ownership_declaration}
            onChange={(e) => setForm({ ...form, ownership_declaration: e.target.value })}
            className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm"
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
            {[
              { k: 'safety_dedicated_circuit_ok', label: 'Dedicated charging circuit' },
              { k: 'safety_earthing_ok', label: 'Earthing checked' },
              { k: 'safety_earth_leakage_ok', label: 'Earth-leakage protection (RCD / RCCB)' },
              { k: 'safety_weather_cable_ok', label: 'Weather-rated charging cable' },
              { k: 'safety_mcb_ok', label: 'Overcurrent protection (MCB)' },
              { k: 'safety_weatherproof_ok', label: 'Weatherproof Enclosure (IP54+)' },
              { k: 'safety_fire_extinguisher_ok', label: 'Fire extinguisher accessible (optional)' },
            ].map((chk) => (
              <label
                key={chk.k}
                className="flex items-center gap-2 p-2.5 rounded-xl bg-slate-50 dark:bg-emerald-950/50 border border-slate-200 dark:border-emerald-900"
              >
                <input
                  type="checkbox"
                  required={chk.k !== 'safety_fire_extinguisher_ok'}
                  checked={(form as any)[chk.k]}
                  onChange={(e) => setForm({ ...form, [chk.k]: e.target.checked })}
                  className="accent-emerald-500"
                />
                {chk.label}
              </label>
            ))}
          </div>

          <fieldset className="grid gap-4 sm:grid-cols-2">
            <legend className="text-sm font-bold mb-2">Required files · up to 5 MB each</legend>
            {requiredFiles.map((f) => (
              <label key={f.kind} className="text-sm space-y-2 min-w-0">
                <span>{f.title}</span>
                <input
                  type="file"
                  name={f.kind}
                  required
                  accept={f.accept}
                  className="block w-full text-xs"
                />
                <span className="block text-xs text-slate-500">
                  {f.kind === 'charger_photo' ? 'JPG, PNG or WEBP' : 'PDF, JPG, PNG or WEBP'}
                </span>
              </label>
            ))}
          </fieldset>

          <label className="flex items-center gap-2 text-xs">
            <input
              type="checkbox"
              required
              checked={form.consent_accepted}
              onChange={(e) => setForm({ ...form, consent_accepted: e.target.checked })}
              className="accent-emerald-500"
            />
            I confirm the details above are accurate for this academic demonstration.
          </label>

          <button
            type="submit"
            disabled={submitting}
            className="px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold"
          >
            {submitting ? 'Submitting...' : 'Submit Verification Application'}
          </button>
        </form>
      )}

      <div className="space-y-4">
        {uploadError && (
          <p className="text-sm text-rose-500" role="alert">
            {uploadError}
          </p>
        )}
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Verification History</h2>
        {isLoading ? (
          <LoadingSkeleton count={2} />
        ) : (
          (history || []).map((v: any) => (
            <div
              key={v.id}
              className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-5 space-y-2"
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-slate-900 dark:text-white">
                  Application #{v.id} • {v.property_type}
                </span>
                <StatusBadge status={v.status} />
              </div>
              <p className="text-xs text-slate-500">{v.facility_description}</p>
              {v.admin_remarks && (
                <div className="text-xs p-2.5 rounded-xl bg-slate-50 dark:bg-emerald-950/60 border border-slate-200 dark:border-emerald-900">
                  <strong>Admin Remarks:</strong> {v.admin_remarks}
                </div>
              )}
              <div className="flex flex-wrap items-center gap-2 pt-1">
                {(v.documents || []).map((d: any) => (
                  <span
                    key={d.id}
                    className="px-2.5 py-1 rounded-lg bg-emerald-500/10 text-xs text-emerald-700 dark:text-emerald-300"
                  >
                    {d.original_filename} ({d.document_type})
                  </span>
                ))}
              </div>
              {v.status === 'pending' && (
                <form onSubmit={(e) => attach(e, v.id)} className="space-y-3">
                  <p className="text-xs">
                    {requiredFiles
                      .map((f) =>
                        (v.documents || []).some((d: any) => d.document_type === f.kind)
                          ? f.title + ' received'
                          : f.title + ' needed',
                      )
                      .join(' · ')}
                  </p>
                  <div className="flex flex-wrap items-center gap-3 text-xs">
                    <select
                      name="kind"
                      aria-label="Evidence type"
                      className="p-2 rounded-lg dark:bg-emerald-950"
                      defaultValue={
                        requiredFiles.find(
                          (f) => !(v.documents || []).some((d: any) => d.document_type === f.kind),
                        )?.kind
                      }
                    >
                      {requiredFiles.map((f) => (
                        <option key={f.kind} value={f.kind}>
                          {f.title}
                        </option>
                      ))}
                      <option value="safety_doc">Safety checklist</option>
                      <option value="ownership_demo_doc">Sample ownership proof</option>
                    </select>
                    <input
                      type="file"
                      name="file"
                      aria-label="Additional evidence"
                      accept=".jpg,.jpeg,.png,.webp,.pdf"
                      required
                      className="max-w-full"
                    />
                    <button
                      disabled={submitting}
                      type="submit"
                      className="inline-flex gap-2 p-2 rounded-lg border border-emerald-500/40"
                    >
                      <Upload size={15} />
                      Add file
                    </button>
                  </div>
                </form>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};
