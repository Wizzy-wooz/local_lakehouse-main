{{ config(materialized='table') }}

with ranked_players as (
    select
        player_id,
        player_name,
        player_level,
        guild_name,
        is_vip,
        snapshot_ts_utc,
        row_number() over (
            partition by player_id
            order by snapshot_ts_utc desc, source_page asc
        ) as rn
    from {{ ref('stg_titansdb_players') }}
)
select
    player_id,
    player_name,
    player_level,
    guild_name,
    is_vip,
    snapshot_ts_utc as last_seen_snapshot_ts_utc
from ranked_players
where rn = 1
