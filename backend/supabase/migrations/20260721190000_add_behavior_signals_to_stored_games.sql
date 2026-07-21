alter table public.stored_games
add column if not exists behavior_signals_json jsonb;

notify pgrst, 'reload schema';
