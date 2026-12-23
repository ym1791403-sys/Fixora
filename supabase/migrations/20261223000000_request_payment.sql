-- ByteForce: payment method/status on repair requests.
-- No gateway is configured yet: card/wallet stay 'pending' until a real
-- provider (e.g. Paymob/Fawry) is wired server-side with webhooks.
-- Run this once in the Supabase SQL editor (project czwndaulnxvmncbtzsao).

alter table public.repair_requests
  add column if not exists payment_method text,
  add column if not exists payment_status text default 'unpaid',
  add column if not exists payment_amount numeric,
  add column if not exists payment_reference text,
  add column if not exists payment_updated_at timestamp with time zone;

alter table public.repair_requests
  drop constraint if exists repair_requests_payment_method_check;
alter table public.repair_requests
  add constraint repair_requests_payment_method_check
  check (payment_method is null or payment_method in ('cash', 'card', 'wallet', 'bank_transfer'));

alter table public.repair_requests
  drop constraint if exists repair_requests_payment_status_check;
alter table public.repair_requests
  add constraint repair_requests_payment_status_check
  check (payment_status is null or payment_status in ('unpaid', 'pending', 'paid', 'failed', 'refunded'));
