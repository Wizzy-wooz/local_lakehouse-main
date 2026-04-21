{{ config(materialized='table') }}

select
    from_iso8601_timestamp(snapshot_ts_utc) as snapshot_ts_utc,
    cast(source_page as integer) as source_page,
    player_id,
    nullif(trim(player_name), '') as player_name,
    try_cast(player_level as integer) as player_level,
    nullif(trim(guild_name), '') as guild_name,
    nullif(networth_raw, '') as networth_raw,
    try_cast(networth_value as double) as networth_value,
    nullif(investments_raw, '') as investments_raw,
    try_cast(investments_value as double) as investments_value,
    try_cast(help_count as integer) as help_count,
    try_cast(bounty_count as integer) as bounty_count,
    try_cast(collection_count as integer) as collection_count,
    try_cast(mastered_count as integer) as mastered_count,
    try_cast(prestige_count as integer) as prestige_count,
    nullif(vip_status, '') as vip_status,
    case
        when lower(coalesce(vip_status, '')) in ('yes', 'true', '1') then true
        when lower(coalesce(vip_status, '')) in ('no', 'false', '0') then false
        else null
    end as is_vip
from {{ ref('titansdb_players') }}
