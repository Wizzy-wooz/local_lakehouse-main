{{ config(materialized='table') }}

with ranked_items as (
    select
        item_uid,
        item_name,
        tier,
        item_type_code,
        xp,
        value,
        atk,
        def,
        hp,
        eva,
        crit,
        element_affinity,
        resource1,
        resource2,
        resource3,
        snapshot_ts_utc,
        row_number() over (
            partition by item_uid
            order by snapshot_ts_utc desc
        ) as rn
    from {{ ref('stg_titansdb_items') }}
)
select
    item_uid,
    item_name,
    tier,
    item_type_code,
    xp,
    value,
    atk,
    def,
    hp,
    eva,
    crit,
    element_affinity,
    resource1,
    resource2,
    resource3,
    snapshot_ts_utc as last_seen_snapshot_ts_utc
from ranked_items
where rn = 1
