-- For a clone of the original 32-table schema ONLY. No DDL is run by the app.
-- Confirm both referenced tables, column types and FK names in the catalog.
-- Orphans cause validation to fail and the transaction to roll back.
BEGIN;
SET LOCAL lock_timeout = '4s';
DO $ev$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='public.refunds'::regclass AND conname='refunds_processed_by_user_id_fkey') THEN
    ALTER TABLE public.refunds ADD CONSTRAINT refunds_processed_by_user_id_fkey
      FOREIGN KEY (processed_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL ON UPDATE CASCADE NOT VALID;
    ALTER TABLE public.refunds VALIDATE CONSTRAINT refunds_processed_by_user_id_fkey;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid='public.host_verifications'::regclass AND conname='host_verifications_reviewed_by_user_id_fkey') THEN
    ALTER TABLE public.host_verifications ADD CONSTRAINT host_verifications_reviewed_by_user_id_fkey
      FOREIGN KEY (reviewed_by_user_id) REFERENCES public.users(id) ON DELETE SET NULL ON UPDATE CASCADE NOT VALID;
    ALTER TABLE public.host_verifications VALIDATE CONSTRAINT host_verifications_reviewed_by_user_id_fkey;
  END IF;
END;
$ev$;
COMMIT;
