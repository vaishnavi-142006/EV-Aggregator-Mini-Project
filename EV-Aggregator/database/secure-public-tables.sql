-- Review before applying. Intended for a dedicated EV Aggregator project.
-- Keep the Supabase Data API disabled while provisioning. The trusted backend
-- must connect through an authorized server role. RLS has no public policies.
BEGIN;
DO $ev$
DECLARE
  n text;
  principal text;
BEGIN
  FOREACH n IN ARRAY ARRAY[
    'audit_logs',
    'bookings',
    'charger_availability',
    'charger_connectors',
    'charging_sessions',
    'charging_stations',
    'chat_messages',
    'conversations',
    'demand_predictions',
    'energy_records',
    'favorites',
    'host_earnings',
    'host_verifications',
    'hosts',
    'knowledge_documents',
    'notification_preferences',
    'notifications',
    'password_reset_tokens',
    'payments',
    'platform_settings',
    'pricing_history',
    'pricing_settings',
    'refresh_tokens',
    'refunds',
    'reserved_slots',
    'reviews',
    'roles',
    'support_tickets',
    'user_profiles',
    'users',
    'vehicles',
    'verification_documents'
  ] LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', n);
    EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.%I FROM PUBLIC', n);
    FOREACH principal IN ARRAY ARRAY['anon','authenticated'] LOOP
      IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=principal) THEN
        EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.%I FROM %I',n,principal);
      END IF;
    END LOOP;
  END LOOP;
END;
$ev$;
COMMIT;
