import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CreditCard, FileDown, RefreshCw, Info } from 'lucide-react';
import { bookingApi, paymentApi } from '../../services/endpoints';
import { Booking, PaymentRecord } from '../../types';
import { EmptyState, LoadingSkeleton, StatusBadge } from '../../components/UIPrimitives';
import { useToast } from '../../context/ToastContext';
import { api, extractErrorMessage } from '../../services/api';

export const PaymentsAndReceiptsPage: React.FC<{
  mode: 'pay' | 'transactions' | 'receipts';
}> = ({ mode }) => {
  const [searchParams] = useSearchParams();
  const { showToast } = useToast();
  const queryClient = useQueryClient();

  const [selectedBookingId, setSelectedBookingId] = useState<string>(
    searchParams.get('bookingId') || '',
  );
  const { data: system } = useQuery({
    queryKey: ['system'],
    queryFn: () => api.get('/status').then((r) => r.data),
  });
  const [method, setMethod] = useState('upi');
  const [simulateFail, setSimulateFail] = useState(false);
  const [processing, setProcessing] = useState(false);

  const { data: bookings } = useQuery<Booking[]>({
    queryKey: ['my-bookings-pay'],
    queryFn: () => bookingApi.mine(),
  });
  const { data: payments, isLoading } = useQuery<PaymentRecord[]>({
    queryKey: ['my-payments'],
    queryFn: paymentApi.mine,
  });

  React.useEffect(() => {
    if (system?.razorpay_test_mode) setMethod('razorpay_test');
  }, [system]);
  const payableBookings = (bookings || []).filter((b) => b.status === 'completed');

  const handlePay = async (bookingIdOverride?: number) => {
    const bid = bookingIdOverride || Number(selectedBookingId || payableBookings[0]?.id);
    if (!bid) {
      showToast('No completed unpaid booking selected.', 'error');
      return;
    }
    setProcessing(true);
    try {
      let res = await paymentApi.pay({
        booking_id: bid,
        payment_method: method,
        simulate_failure: method !== 'razorpay_test' && simulateFail,
        idempotency_key: 'checkout-' + bid + '-' + Date.now(),
      });
      if (res.status === 'pending') res = await checkout(res);
      if (res.status === 'pending') throw new Error('Awaiting capture. Check transaction history.');
      if (res.status === 'failed') {
        setSimulateFail(false);
        showToast('Simulated payment declined. Click Retry to complete.', 'error');
      } else {
        showToast(
          `Payment ${res.transaction_id} confirmed! Invoice ${res.invoice_number} ready.`,
          'success',
        );
      }
      queryClient.invalidateQueries({ queryKey: ['my-payments'] });
      queryClient.invalidateQueries({ queryKey: ['my-bookings-pay'] });
    } catch (err) {
      showToast(extractErrorMessage(err), 'error');
    } finally {
      queryClient.invalidateQueries({ queryKey: ['my-payments'] });
      queryClient.invalidateQueries({ queryKey: ['my-bookings-pay'] });
      queryClient.invalidateQueries({ queryKey: ['my-bookings'] });
      setProcessing(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          {mode === 'receipts'
            ? 'Downloadable PDF Invoices & Receipts'
            : mode === 'transactions'
              ? 'Transaction History'
              : 'Payments & Checkout'}
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Billing amounts are calculated authoritatively on the backend. Simulated demo mode prevents
          real financial charges.
        </p>
      </div>

      {mode === 'pay' && (
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-4">
          <div className="rounded-xl bg-emerald-500/10 border border-emerald-500/20 px-4 py-2.5 text-xs text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
            <Info className="w-4 h-4 shrink-0" />
            <span>
              {system?.razorpay_test_mode
                ? 'Razorpay test checkout. Use sandbox payment details only.'
                : system?.simulation_payments
                  ? 'Simulated payment. No real money changes hands.'
                  : 'Checkout disabled. Check your test gateway configuration.'}
            </span>
          </div>

          {payableBookings.length === 0 ? (
            <p className="text-sm text-slate-500">All completed charging sessions are already paid.</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Completed Booking to Pay
                </label>
                <select
                  value={selectedBookingId || payableBookings[0]?.id}
                  onChange={(e) => setSelectedBookingId(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
                >
                  {payableBookings.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.booking_reference} — {b.station_name} (₹
                      {b.final_cost_inr ?? b.estimated_cost_inr})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Payment Method
                </label>
                <select
                  value={method}
                  onChange={(e) => setMethod(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 text-sm text-slate-900 dark:text-white"
                >
                  {system?.razorpay_test_mode && (
                    <option value="razorpay_test">Razorpay · Test Checkout</option>
                  )}
                  {system?.simulation_payments && (
                    <>
                      <option value="upi">UPI (Simulated)</option>
                      <option value="debit_card">Debit Card (Simulated)</option>
                      <option value="credit_card">Credit Card (Simulated)</option>
                      <option value="net_banking">Net Banking (Simulated)</option>
                      <option value="wallet">EV Wallet (Simulated)</option>
                    </>
                  )}
                </select>
              </div>

              <div className="flex flex-col gap-2">
                <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
                  <input
                    type="checkbox"
                    disabled={method === 'razorpay_test'}
                    checked={simulateFail}
                    onChange={(e) => setSimulateFail(e.target.checked)}
                    className="accent-rose-500"
                  />
                  Simulate Gateway Failure (Test Retry)
                </label>
                <button
                  type="button"
                  disabled={processing || !(system?.simulation_payments || system?.razorpay_test_mode)}
                  onClick={() => handlePay()}
                  className="py-2.5 px-4 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold flex items-center justify-center gap-2"
                >
                  <CreditCard className="w-4 h-4" />
                  {processing ? 'Processing...' : 'Complete Payment'}
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {isLoading ? (
        <LoadingSkeleton count={3} />
      ) : !payments || payments.length === 0 ? (
        <EmptyState
          title="No payment records yet"
          description="Completed charging payments and PDF invoices will appear here."
        />
      ) : (
        <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 dark:bg-emerald-950/60 text-xs text-slate-500 border-b border-slate-200 dark:border-emerald-900/60">
                <tr>
                  <th className="py-3 px-4">Transaction / Invoice</th>
                  <th className="py-3 px-4">Station</th>
                  <th className="py-3 px-4">Method</th>
                  <th className="py-3 px-4">Energy</th>
                  <th className="py-3 px-4">Amount</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-emerald-900/50">
                {payments.map((p) => (
                  <tr key={p.id}>
                    <td className="py-3 px-4">
                      <div className="font-mono text-xs font-bold text-slate-900 dark:text-white">
                        {p.transaction_id}
                      </div>
                      <div className="text-[11px] text-slate-500">{p.invoice_number}</div>
                    </td>
                    <td className="py-3 px-4">{p.station_name}</td>
                    <td className="py-3 px-4 capitalize">{p.payment_method.replace('_', ' ')}</td>
                    <td className="py-3 px-4">{p.energy_kwh} kWh</td>
                    <td className="py-3 px-4 font-bold">₹{p.gross_amount_inr}</td>
                    <td className="py-3 px-4">
                      <StatusBadge status={p.status} />
                    </td>
                    <td className="py-3 px-4 text-right space-x-2">
                      {p.status === 'failed' && (
                        <button
                          type="button"
                          onClick={() => {
                            setSimulateFail(false);
                            handlePay(p.booking_id);
                          }}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-amber-500 text-slate-950 text-xs font-semibold"
                        >
                          <RefreshCw className="w-3.5 h-3.5" /> Retry
                        </button>
                      )}
                      {p.status === 'completed' && (
                        <a
                          href={paymentApi.receiptUrl(p.id)}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-emerald-500/40 text-emerald-700 dark:text-emerald-300 text-xs font-semibold hover:bg-emerald-500/10"
                        >
                          <FileDown className="w-3.5 h-3.5" /> PDF Receipt
                        </a>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};

async function checkout(order: PaymentRecord & { checkout_key?: string }) {
  if (!order.checkout_key?.startsWith('rzp_test_') || !order.gateway_order_id)
    throw new Error('Test checkout is not configured');
  if (!(window as any).Razorpay) {
    await new Promise<void>((resolve, reject) => {
      const script = document.createElement('script');
      script.src = 'https://checkout.razorpay.com/v1/checkout.js';
      script.onload = () => resolve();
      script.onerror = () => reject(new Error('Checkout could not load. Retry when online.'));
      document.head.append(script);
    });
  }
  return new Promise<PaymentRecord>((resolve, reject) => {
    let submitted = false;
    const client = new (window as any).Razorpay({
      key: order.checkout_key,
      order_id: order.gateway_order_id,
      currency: 'INR',
      name: 'EV Aggregator · Test',
      amount: Math.round(Number(order.gross_amount_inr) * 100),
      handler: async (result: Record<string, string>) => {
        submitted = true;
        try {
          const r = await api.post('/payments/razorpay/verify', { ...result, payment_id: order.id });
          resolve(r.data.data);
        } catch (e) {
          reject(e);
        }
      },
      modal: {
        ondismiss: () => {
          if (!submitted) reject(new Error('Checkout closed. You can resume the pending order.'));
        },
      },
    });
    client.open();
  });
}
