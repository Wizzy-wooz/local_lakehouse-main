{{ config(materialized='table') }}

select
    from_iso8601_timestamp(snapshot_ts_utc) as snapshot_ts_utc,
    guild_id,
    try_cast(guild_numeric_id as integer) as guild_numeric_id,
    nullif(trim(guild_name), '') as guild_name,
    try_cast(event_date as date) as event_date,
    player_id,
    nullif(trim(player_name), '') as player_name,
    nullif(trim(player_previous_name), '') as player_previous_name,
    lower(nullif(trim(membership_action), '')) as membership_action
from {{ ref('titansdb_guild_membership_events') }}
