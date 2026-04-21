{{ config(materialized='table') }}

select
    e.snapshot_ts_utc,
    e.event_date,
    e.guild_id,
    e.guild_numeric_id,
    coalesce(g.guild_name, e.guild_name) as guild_name,
    e.player_id,
    coalesce(p.player_name, e.player_name) as player_name,
    e.player_previous_name,
    e.membership_action
from {{ ref('stg_titansdb_guild_membership_events') }} e
left join {{ ref('dim_player') }} p
    on e.player_id = p.player_id
left join {{ ref('dim_guild') }} g
    on e.guild_id = g.guild_id
