-- Per-center chat: customer <-> approved center, opened from the center card
-- in the centers section (no repair request needed).
-- One conversation per (center_id, user_id): user_id is the customer, the
-- center side is the account that owns the technicians row.
-- Run this once in the Supabase SQL editor (project czwndaulnxvmncbtzsao).

create table if not exists public.center_messages (
  id uuid default gen_random_uuid() primary key,
  center_id integer not null references public.technicians(id) on delete cascade,
  user_id uuid not null references auth.users on delete cascade,
  sender_id uuid references auth.users on delete set null,
  sender_name text,
  sender_role text not null default 'customer'
    check (sender_role in ('customer', 'center', 'admin')),
  body text not null,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null
);
create index if not exists idx_center_messages_thread
  on public.center_messages(center_id, user_id, created_at);
alter table public.center_messages enable row level security;

drop policy if exists "Allow participants read center_messages" on public.center_messages;
create policy "Allow participants read center_messages" on public.center_messages
for select using (
  user_id = auth.uid()
  or exists (select 1 from public.technicians t
             where t.id = center_messages.center_id and t.user_id = auth.uid())
  or lower(trim(auth.jwt() ->> 'email')) = 'snsr19344@gmail.com'
);

drop policy if exists "Allow participants insert center_messages" on public.center_messages;
create policy "Allow participants insert center_messages" on public.center_messages
for insert with check (
  sender_id = auth.uid()
  and (
    user_id = auth.uid()
    or exists (select 1 from public.technicians t
               where t.id = center_messages.center_id and t.user_id = auth.uid())
  )
);
