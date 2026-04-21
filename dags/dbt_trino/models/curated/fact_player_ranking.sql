{{ config(materialized='table') }}

select
    r.snapshot_ts_utc,
    cast(r.snapshot_ts_utc as date) as snapshot_date_utc,
    r.metric_name,
    r.rank_position,
    r.player_id,
    coalesce(p.player_name, r.player_name) as player_name,
    coalesce(p.guild_name, r.guild_name) as guild_name,
    r.player_level,
    r.metric_value
from {{ ref('stg_titansdb_rankings') }} r
left join {{ ref('dim_player') }} p
    on r.player_id = p.player_id
