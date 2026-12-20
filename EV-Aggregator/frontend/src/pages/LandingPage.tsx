import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { motion } from 'framer-motion';
import {
  Zap,
  ShieldCheck,
  MapPin,
  Cpu,
  Leaf,
  TrendingUp,
  Search,
  ChevronDown,
  ArrowRight,
  Bot,
  CreditCard,
  Clock,
  CheckCircle2,
  Mail,
} from 'lucide-react';
import { stationApi } from '../services/endpoints';
import { ChargingStation } from '../types';
import { StationCard } from '../components/StationCard';
import { LoadingSkeleton } from '../components/UIPrimitives';
import { useToast } from '../context/ToastContext';

const FAQS = [
  {
    q: 'How does EV Aggregator protect residential host privacy?',
    a: 'Public maps and discovery lists show only the host’s approximate neighborhood and coarsened coordinates. Exact residential addresses are unlocked only after a booking is accepted by the host.',
  },
  {
    q: 'Are charging sessions and payments real in this academic build?',
    a: 'Charging sessions run on a clearly labelled Demo Simulation Engine (with an OCPP-ready hardware abstraction layer), and payments operate in simulated INR demo mode (or Razorpay Test Mode when configured).',
  },
  {
    q: 'How are charging cost and duration calculated?',
    a: 'Required Energy = Battery Capacity × (Target % − Current %) / 100. Billable energy accounts for configurable charging efficiency (default 90%), and effective power is the minimum of charger power and vehicle limit.',
  },
  {
    q: 'Can any host start accepting bookings immediately?',
    a: 'No. Hosts must complete the Host Verification checklist and receive Administrator approval before EV users can reserve slots at their charging stations.',
  },
];

export const LandingPage: React.FC = () => {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [searchTerm, setSearchTerm] = useState('');
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const [contactForm, setContactForm] = useState({ name: '', email: '', message: '' });

  const { data: stats } = useQuery({
    queryKey: ['public-stats'],
    queryFn: stationApi.publicStats,
  });

  const { data: previewStations, isLoading: loadingStations } = useQuery<ChargingStation[]>({
    queryKey: ['landing-stations', searchTerm],
    queryFn: () => stationApi.discover({ query: searchTerm || undefined, sort_by: 'nearest' }),
  });

  const handleContact = (e: React.FormEvent) => {
    e.preventDefault();
    if (!contactForm.name.trim() || !contactForm.email.trim() || !contactForm.message.trim()) {
      showToast('Please complete all contact fields.', 'error');
      return;
    }
    showToast('Thank you! Your inquiry has been noted for the EV Aggregator project team.', 'success');
    setContactForm({ name: '', email: '', message: '' });
  };

  return (
    <div className="overflow-x-hidden">
      {/* Hero Section */}
      <section className="relative py-16 sm:py-24 px-4 sm:px-6 bg-gradient-to-b from-[#041d14] via-[#05291c] to-slate-50 dark:to-[#04140e] text-white">
        <div className="max-w-7xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45 }}
            className="lg:col-span-7 space-y-6"
          >
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-emerald-500/15 border border-emerald-400/30 text-emerald-300 text-xs font-semibold">
              <Leaf className="w-3.5 h-3.5" /> Peer-to-Peer EV Charging &amp; Smart Energy Platform
            </div>

            <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight leading-tight">
              Charge Smarter Anywhere. <span className="text-emerald-400">Share Power Everywhere.</span>
            </h1>

            <p className="text-base sm:text-lg text-emerald-100/80 max-w-2xl leading-relaxed">
              EV Aggregator connects electric vehicle drivers with verified home, shop, and commercial
              charging hosts—backed by real-time slot locking, AI recommendations, ML demand forecasting, and
              transparent INR billing.
            </p>

            {/* Quick Station Search */}
            <div className="bg-white/10 backdrop-blur-md border border-emerald-400/20 rounded-2xl p-2 flex flex-col sm:flex-row gap-2 max-w-xl">
              <div className="flex items-center gap-2 flex-1 px-3">
                <Search className="w-4 h-4 text-emerald-300 shrink-0" />
                <input
                  type="text"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Search Davanagere, Bengaluru, Mysuru, Vidyanagar..."
                  className="w-full bg-transparent text-sm text-white placeholder-emerald-200/60 focus:outline-none py-2"
                />
              </div>
              <button
                type="button"
                onClick={() =>
                  navigate(`/stations${searchTerm ? `?q=${encodeURIComponent(searchTerm)}` : ''}`)
                }
                className="px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-sm transition flex items-center justify-center gap-1.5"
              >
                Find a Charger <ArrowRight className="w-4 h-4" />
              </button>
            </div>

            <div className="flex flex-wrap gap-3 pt-1">
              <Link
                to="/stations"
                className="px-5 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm transition shadow-lg shadow-emerald-950/50"
              >
                Explore Charging Map
              </Link>
              <Link
                to="/host-register"
                className="px-5 py-3 rounded-xl border border-emerald-400/40 bg-emerald-950/50 hover:bg-emerald-900/60 text-emerald-200 font-semibold text-sm transition"
              >
                Become a Charging Host
              </Link>
            </div>
          </motion.div>

          {/* Hero Visual Card (Live Platform Metrics from the API) */}
          <motion.div
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.5 }}
            className="lg:col-span-5"
          >
            <div className="rounded-3xl bg-[#07261a]/90 border border-emerald-500/30 p-6 shadow-2xl space-y-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-emerald-300">
                  Live Database Network Metrics
                </span>
                <span className="inline-flex items-center gap-1 text-xs text-emerald-400">
                  <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" /> Live API
                </span>
              </div>

              {/* Clean EV Illustration SVG */}
              <div className="rounded-2xl bg-gradient-to-br from-emerald-950 to-[#04140e] border border-emerald-800/60 p-5 flex items-center justify-between">
                <div>
                  <div className="text-xs text-emerald-300/80">Default Demo Region</div>
                  <div className="text-lg font-bold text-white mt-0.5">Davanagere &amp; Karnataka</div>
                  <div className="text-xs text-emerald-200/70 mt-1">AC Wallboxes &amp; DC Fast Hubs</div>
                </div>
                <div className="w-16 h-16 rounded-2xl bg-emerald-500/20 border border-emerald-400/30 flex items-center justify-center">
                  <Zap className="w-9 h-9 text-emerald-400" />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl bg-emerald-950/70 border border-emerald-800/50 p-3.5">
                  <div className="text-xs text-emerald-200/70">Active Chargers</div>
                  <div className="text-2xl font-bold text-white mt-1">{stats?.total_stations ?? '—'}</div>
                </div>
                <div className="rounded-xl bg-emerald-950/70 border border-emerald-800/50 p-3.5">
                  <div className="text-xs text-emerald-200/70">
                    {stats?.demo_mode ? 'Demo hosts' : 'Verified Hosts'}
                  </div>
                  <div className="text-2xl font-bold text-emerald-400 mt-1">
                    {stats?.verified_hosts ?? '—'}
                  </div>
                </div>
                <div className="rounded-xl bg-emerald-950/70 border border-emerald-800/50 p-3.5">
                  <div className="text-xs text-emerald-200/70">Completed Sessions</div>
                  <div className="text-2xl font-bold text-white mt-1">{stats?.completed_sessions ?? '—'}</div>
                </div>
                <div className="rounded-xl bg-emerald-950/70 border border-emerald-800/50 p-3.5">
                  <div className="text-xs text-emerald-200/70">Energy Delivered</div>
                  <div className="text-2xl font-bold text-emerald-300 mt-1">
                    {stats ? `${stats.total_energy_kwh} kWh` : '—'}
                  </div>
                </div>
              </div>
            </div>
          </motion.div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="py-16 px-4 sm:px-6 max-w-7xl mx-auto">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <h2 className="text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
            How EV Aggregator Works
          </h2>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-2">
            From intelligent discovery to automated billing in four seamless steps.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {[
            {
              icon: <MapPin className="w-6 h-6" />,
              title: '1. Discover & Compare',
              desc: 'Filter stations by connector, kW speed, INR/kWh tariff, solar power, and distance.',
            },
            {
              icon: <Clock className="w-6 h-6" />,
              title: '2. Reserve Time Slot',
              desc: 'Lock an available slot with conflict protection and await verified host acceptance.',
            },
            {
              icon: <Zap className="w-6 h-6" />,
              title: '3. Monitor Live Charge',
              desc: 'Track real-time battery %, kWh delivered, and elapsed cost via WebSockets.',
            },
            {
              icon: <CreditCard className="w-6 h-6" />,
              title: '4. Pay & Download Receipt',
              desc: 'Settle bills securely in INR, download PDF invoices, and submit verified reviews.',
            },
          ].map((step) => (
            <div
              key={step.title}
              className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 shadow-sm"
            >
              <div className="w-11 h-11 rounded-xl bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 flex items-center justify-center mb-4">
                {step.icon}
              </div>
              <h3 className="font-bold text-slate-900 dark:text-white">{step.title}</h3>
              <p className="text-sm text-slate-600 dark:text-slate-400 mt-1.5 leading-relaxed">{step.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Benefits & AI / Smart Energy */}
      <section
        id="features"
        className="py-16 px-4 sm:px-6 bg-slate-100/70 dark:bg-[#051b13] border-y border-slate-200 dark:border-emerald-900/60"
      >
        <div className="max-w-7xl mx-auto grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-3">
            <div className="inline-flex items-center gap-2 text-emerald-600 dark:text-emerald-400 font-semibold text-sm">
              <CheckCircle2 className="w-4 h-4" /> For EV Drivers
            </div>
            <h3 className="text-xl font-bold text-slate-900 dark:text-white">Eliminate Range Anxiety</h3>
            <ul className="space-y-2 text-sm text-slate-600 dark:text-slate-300">
              <li>• Multi-vehicle compatibility (2W, 3W, Cars, Commercial)</li>
              <li>• Explainable weighted recommendations (Nearest, Cheapest, Eco)</li>
              <li>• Transparent cost &amp; charging duration estimator</li>
              <li>• Protected residential privacy until booking approval</li>
            </ul>
          </div>

          <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-3">
            <div className="inline-flex items-center gap-2 text-emerald-600 dark:text-emerald-400 font-semibold text-sm">
              <TrendingUp className="w-4 h-4" /> For Charging Hosts
            </div>
            <h3 className="text-xl font-bold text-slate-900 dark:text-white">Monetize Idle Chargers</h3>
            <ul className="space-y-2 text-sm text-slate-600 dark:text-slate-300">
              <li>• Turn home, shop, or commercial EVSEs into steady income</li>
              <li>• Smart dynamic pricing with peak/off-peak &amp; solar rules</li>
              <li>• Daily, weekly, monthly &amp; yearly profit analytics + CSV/PDF</li>
              <li>• Verified Host badge after admin safety review</li>
            </ul>
          </div>

          <div className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 space-y-3">
            <div className="inline-flex items-center gap-2 text-emerald-600 dark:text-emerald-400 font-semibold text-sm">
              <Cpu className="w-4 h-4" /> AI, ML &amp; Smart Energy
            </div>
            <h3 className="text-xl font-bold text-slate-900 dark:text-white">
              Intelligent Grid Optimization
            </h3>
            <ul className="space-y-2 text-sm text-slate-600 dark:text-slate-300">
              <li>• Random Forest 24-hour demand forecasting (MAE &amp; RMSE tracked)</li>
              <li>• ChromaDB RAG EV Assistant in English, ಕನ್ನಡ &amp; हिंदी</li>
              <li>• Solar vs grid energy &amp; carbon emission savings analytics</li>
              <li>• OCPP-ready architecture for future hardware chargers</li>
            </ul>
          </div>
        </div>
      </section>

      {/* Station Preview from Live DB */}
      <section className="py-16 px-4 sm:px-6 max-w-7xl mx-auto">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-8">
          <div>
            <h2 className="text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
              Live Charging Station Preview
            </h2>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
              Demo stations are fictional. Check the station badge before booking.
            </p>
          </div>
          <Link
            to="/stations"
            className="text-sm font-semibold text-emerald-600 dark:text-emerald-400 hover:underline flex items-center gap-1"
          >
            View all stations <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        {loadingStations ? (
          <LoadingSkeleton count={3} height="h-44" />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {(previewStations || []).slice(0, 6).map((s) => (
              <StationCard
                key={s.id}
                station={s}
                showFavorite={false}
                onBook={() => navigate(`/login?next=/user/book/${s.id}`)}
              />
            ))}
          </div>
        )}
      </section>

      {/* FAQ + Contact */}
      <section
        id="faq"
        className="py-16 px-4 sm:px-6 bg-slate-100/70 dark:bg-[#051b13] border-t border-slate-200 dark:border-emerald-900/60"
      >
        <div className="max-w-7xl mx-auto grid grid-cols-1 lg:grid-cols-2 gap-10">
          <div>
            <h2 className="text-2xl font-bold text-slate-900 dark:text-white mb-6">
              Frequently Asked Questions
            </h2>
            <div className="space-y-3">
              {FAQS.map((item, idx) => (
                <div
                  key={item.q}
                  className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 overflow-hidden"
                >
                  <button
                    type="button"
                    onClick={() => setOpenFaq(openFaq === idx ? null : idx)}
                    className="w-full px-5 py-4 text-left flex items-center justify-between gap-2 font-semibold text-sm text-slate-900 dark:text-white"
                  >
                    <span>{item.q}</span>
                    <ChevronDown
                      className={`w-4 h-4 transition-transform ${openFaq === idx ? 'rotate-180' : ''}`}
                    />
                  </button>
                  {openFaq === idx && (
                    <div className="px-5 pb-4 text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
                      {item.a}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div
            id="contact"
            className="rounded-2xl bg-white dark:bg-[#072217] border border-slate-200 dark:border-emerald-800/70 p-6 sm:p-8"
          >
            <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400 text-sm font-semibold mb-1">
              <Mail className="w-4 h-4" /> Contact Project Team
            </div>
            <h2 className="text-2xl font-bold text-slate-900 dark:text-white mb-4">Get in Touch</h2>
            <form onSubmit={handleContact} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Full Name
                </label>
                <input
                  type="text"
                  value={contactForm.name}
                  onChange={(e) => setContactForm({ ...contactForm, name: e.target.value })}
                  className="w-full rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 px-3.5 py-2.5 text-sm text-slate-900 dark:text-white"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Email
                </label>
                <input
                  type="email"
                  value={contactForm.email}
                  onChange={(e) => setContactForm({ ...contactForm, email: e.target.value })}
                  className="w-full rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 px-3.5 py-2.5 text-sm text-slate-900 dark:text-white"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 dark:text-slate-300 mb-1">
                  Message
                </label>
                <textarea
                  rows={3}
                  value={contactForm.message}
                  onChange={(e) => setContactForm({ ...contactForm, message: e.target.value })}
                  className="w-full rounded-xl border border-slate-200 dark:border-emerald-800 bg-slate-50 dark:bg-emerald-950/60 px-3.5 py-2.5 text-sm text-slate-900 dark:text-white"
                />
              </div>
              <button
                type="submit"
                className="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-semibold text-sm transition"
              >
                Send Message
              </button>
            </form>
          </div>
        </div>
      </section>
    </div>
  );
};
