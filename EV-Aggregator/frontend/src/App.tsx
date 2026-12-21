import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import { AuthProvider } from './context/AuthContext';
import { NotificationProvider } from './context/NotificationContext';
import { PublicLayout } from './layouts/PublicLayout';
import { DashboardLayout } from './layouts/DashboardLayout';
import { RoleRoute } from './routes/ProtectedRoute';

import { LandingPage } from './pages/LandingPage';
import { VerifyEmailPage, ForgotPasswordPage, LoginPage, RegisterPage } from './pages/AuthPages';

import { UserDashboardPage } from './pages/user/UserDashboardPage';
import { StationDiscoveryPage } from './pages/user/StationDiscoveryPage';
import { RecommendationsPage } from './pages/user/RecommendationsPage';
import { BookingPage } from './pages/user/BookingPage';
import { MyBookingsPage } from './pages/user/MyBookingsPage';
import { ActiveSessionPage } from './pages/user/ActiveSessionPage';
import { CostCalculatorPage } from './pages/user/CostCalculatorPage';
import { PaymentsAndReceiptsPage } from './pages/user/PaymentsAndReceiptsPage';
import { VehiclesPage } from './pages/user/VehiclesPage';

import { HostDashboardPage } from './pages/host/HostDashboardPage';
import { HostChargersPage } from './pages/host/HostChargersPage';
import { HostBookingsAndSessionsPage } from './pages/host/HostBookingsAndSessionsPage';
import { HostVerificationPage } from './pages/host/HostVerificationPage';
import { HostEarningsAndPricingPage } from './pages/host/HostEarningsAndPricingPage';
import { HostMLAndEnergyPage } from './pages/host/HostMLAndEnergyPage';

import { AdminDashboardPage, AdminSectionPage } from './pages/admin/AdminPages';
import {
  AssistantPage,
  NotificationsPage,
  ProfilePage,
  ReviewsPage,
  SettingsPage,
  SupportPage,
} from './pages/shared/SharedPages';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export const App: React.FC = () => (
  <QueryClientProvider client={queryClient}>
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <NotificationProvider>
            <BrowserRouter>
              <Routes>
                {/* Public Routes */}
                <Route element={<PublicLayout />}>
                  <Route path="/" element={<LandingPage />} />
                  <Route path="/stations" element={<div className="max-w-7xl mx-auto px-4 sm:px-6 py-8"><StationDiscoveryPage /></div>} />
                  <Route path="/login" element={<LoginPage />} />
                  <Route path="/register" element={<RegisterPage isHost={false} />} />
                  <Route path="/host-register" element={<RegisterPage isHost />} />
                  <Route path="/verify-email" element={<VerifyEmailPage />} />
                  <Route path="/forgot-password" element={<ForgotPasswordPage />} />
                </Route>

                {/* EV User Routes */}
                <Route element={<RoleRoute allowedRoles={['ev_user']} />}>
                  <Route element={<DashboardLayout />}>
                    <Route path="/user/dashboard" element={<UserDashboardPage />} />
                    <Route path="/user/chargers" element={<StationDiscoveryPage defaultView="list" />} />
                    <Route path="/user/chargers/public" element={<StationDiscoveryPage publicFirst />} />
                    <Route path="/user/map" element={<StationDiscoveryPage defaultView="map" />} />
                    <Route path="/user/recommendations" element={<RecommendationsPage />} />
                    <Route path="/user/book" element={<BookingPage />} />
                    <Route path="/user/book/:stationId" element={<BookingPage />} />
                    <Route path="/user/bookings" element={<MyBookingsPage />} />
                    <Route path="/user/history" element={<MyBookingsPage historyOnly />} />
                    <Route path="/user/sessions/active" element={<ActiveSessionPage />} />
                    <Route path="/user/sessions/:sessionId" element={<ActiveSessionPage />} />
                    <Route path="/user/calculator" element={<CostCalculatorPage />} />
                    <Route path="/user/payments" element={<PaymentsAndReceiptsPage mode="pay" />} />
                    <Route path="/user/transactions" element={<PaymentsAndReceiptsPage mode="transactions" />} />
                    <Route path="/user/receipts" element={<PaymentsAndReceiptsPage mode="receipts" />} />
                    <Route path="/user/vehicles" element={<VehiclesPage />} />
                    <Route path="/user/favorites" element={<StationDiscoveryPage favoritesOnly />} />
                    <Route path="/user/reviews" element={<ReviewsPage />} />
                    <Route path="/user/assistant" element={<AssistantPage />} />
                    <Route path="/user/notifications" element={<NotificationsPage />} />
                    <Route path="/user/profile" element={<ProfilePage />} />
                    <Route path="/user/settings" element={<SettingsPage />} />
                    <Route path="/user/support" element={<SupportPage />} />
                  </Route>
                </Route>

                {/* Charging Host Routes */}
                <Route element={<RoleRoute allowedRoles={['charging_host']} />}>
                  <Route element={<DashboardLayout />}>
                    <Route path="/host/dashboard" element={<HostDashboardPage />} />
                    <Route path="/host/chargers" element={<HostChargersPage mode="list" />} />
                    <Route path="/host/chargers/new" element={<HostChargersPage mode="new" />} />
                    <Route path="/host/schedule" element={<HostChargersPage mode="schedule" />} />
                    <Route path="/host/verification" element={<HostVerificationPage />} />
                    <Route path="/host/bookings/requests" element={<HostBookingsAndSessionsPage mode="requests" />} />
                    <Route path="/host/bookings/accepted" element={<HostBookingsAndSessionsPage mode="accepted" />} />
                    <Route path="/host/sessions/active" element={<HostBookingsAndSessionsPage mode="sessions" />} />
                    <Route path="/host/history" element={<HostBookingsAndSessionsPage mode="history" />} />
                    <Route path="/host/earnings" element={<HostEarningsAndPricingPage mode="earnings" />} />
                    <Route path="/host/analytics" element={<HostEarningsAndPricingPage mode="earnings" />} />
                    <Route path="/host/transactions" element={<HostEarningsAndPricingPage mode="transactions" />} />
                    <Route path="/host/pricing" element={<HostEarningsAndPricingPage mode="pricing" />} />
                    <Route path="/host/demand-prediction" element={<HostMLAndEnergyPage mode="ml" />} />
                    <Route path="/host/energy" element={<HostMLAndEnergyPage mode="energy" />} />
                    <Route path="/host/solar" element={<HostMLAndEnergyPage mode="solar" />} />
                    <Route path="/host/assistant" element={<AssistantPage />} />
                    <Route path="/host/reviews" element={<ReviewsPage />} />
                    <Route path="/host/notifications" element={<NotificationsPage />} />
                    <Route path="/host/profile" element={<ProfilePage />} />
                    <Route path="/host/settings" element={<SettingsPage />} />
                    <Route path="/host/support" element={<SupportPage />} />
                  </Route>
                </Route>

                {/* Administrator Routes */}
                <Route element={<RoleRoute allowedRoles={['admin']} />}>
                  <Route element={<DashboardLayout />}>
                    <Route path="/admin/assistant" element={<AssistantPage />} />
                    <Route path="/admin/dashboard" element={<AdminDashboardPage />} />
                    <Route path="/admin/users" element={<AdminSectionPage section="users" />} />
                    <Route path="/admin/verifications" element={<AdminSectionPage section="verifications" />} />
                    <Route path="/admin/stations" element={<AdminSectionPage section="stations" />} />
                    <Route path="/admin/bookings" element={<AdminSectionPage section="bookings" />} />
                    <Route path="/admin/payments" element={<AdminSectionPage section="payments" />} />
                    <Route path="/admin/reviews" element={<AdminSectionPage section="reviews" />} />
                    <Route path="/admin/support" element={<AdminSectionPage section="support" />} />
                    <Route path="/admin/analytics" element={<AdminSectionPage section="analytics" />} />
                    <Route path="/admin/audit-logs" element={<AdminSectionPage section="audit" />} />
                    <Route path="/admin/settings" element={<AdminSectionPage section="settings" />} />
                    <Route path="/admin/notifications" element={<NotificationsPage />} />
                  </Route>
                </Route>

                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </BrowserRouter>
          </NotificationProvider>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  </QueryClientProvider>
);

export default App;
