{{ config(materialized='table') }}

select
    from_iso8601_timestamp(snapshot_ts_utc) as snapshot_ts_utc,
    cast(source_page as integer) as source_page,
    guild_id,
    nullif(trim(guild_name), '') as guild_name,
    try_cast(guild_level as integer) as guild_level,
    nullif(networth_raw, '') as networth_raw,
    try_cast(networth_value as double) as networth_value,
    nullif(population_raw, '') as population_raw,
    try_cast(population_current as integer) as population_current,
    try_cast(population_capacity as integer) as population_capacity,
    nullif(join_status, '') as join_status,
    nullif(join_min_level_raw, '') as join_min_level_raw,
    try_cast(join_min_level as integer) as join_min_level,
    nullif(join_min_invest_raw, '') as join_min_invest_raw,
    try_cast(join_min_invest_value as double) as join_min_invest_value,
    nullif(lb_banned_note, '') as lb_banned_note
from {{ ref('titansdb_guilds') }}
