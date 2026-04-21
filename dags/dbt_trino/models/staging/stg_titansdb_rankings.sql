{{ config(materialized='table') }}

select
    from_iso8601_timestamp(snapshot_ts_utc) as snapshot_ts_utc,
    nullif(metric_name, '') as metric_name,
    cast(source_page as integer) as source_page,
    try_cast(rank_position as integer) as rank_position,
    player_id,
    nullif(trim(player_name), '') as player_name,
    try_cast(player_level as integer) as player_level,
    nullif(trim(guild_name), '') as guild_name,
    nullif(metric_value_raw, '') as metric_value_raw,
    try_cast(metric_value as double) as metric_value
from {{ ref('titansdb_rankings') }}
