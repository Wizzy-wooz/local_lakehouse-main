{{ config(materialized='table') }}

select
    from_iso8601_timestamp(snapshot_ts_utc) as snapshot_ts_utc,
    item_uid,
    nullif(trim(item_name), '') as item_name,
    try_cast(tier as integer) as tier,
    nullif(item_type_code, '') as item_type_code,
    try_cast(xp as integer) as xp,
    try_cast(value as bigint) as value,
    try_cast(atk as integer) as atk,
    try_cast(def as integer) as def,
    try_cast(hp as integer) as hp,
    try_cast(eva as double) as eva,
    try_cast(crit as double) as crit,
    nullif(element_affinity, '') as element_affinity,
    nullif(resource1, '') as resource1,
    nullif(resource2, '') as resource2,
    nullif(resource3, '') as resource3
from {{ ref('titansdb_items') }}
