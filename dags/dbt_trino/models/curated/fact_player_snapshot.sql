{{ config(materialized='table') }}

select
    snapshot_ts_utc,
    player_id,
    player_name,
    player_level,
    guild_name,
    is_vip,
    networth_value,
    investments_value,
    help_count,
    bounty_count,
    collection_count,
    mastered_count,
    prestige_count
from {{ ref('stg_titansdb_players') }}
