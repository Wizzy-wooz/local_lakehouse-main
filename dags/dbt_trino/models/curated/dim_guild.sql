{{ config(materialized='table') }}

with ranked_guilds as (
    select
        guild_id,
        guild_name,
        guild_level,
        networth_value,
        population_current,
        population_capacity,
        join_status,
        join_min_level,
        join_min_invest_value,
        snapshot_ts_utc,
        row_number() over (
            partition by guild_id
            order by snapshot_ts_utc desc, source_page asc
        ) as rn
    from {{ ref('stg_titansdb_guilds') }}
)
select
    guild_id,
    guild_name,
    guild_level,
    networth_value,
    population_current,
    population_capacity,
    join_status,
    join_min_level,
    join_min_invest_value,
    snapshot_ts_utc as last_seen_snapshot_ts_utc
from ranked_guilds
where rn = 1
