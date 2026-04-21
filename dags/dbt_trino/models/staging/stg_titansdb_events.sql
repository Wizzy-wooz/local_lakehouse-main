{{ config(materialized='table') }}

select
    from_iso8601_timestamp(snapshot_ts_utc) as snapshot_ts_utc,
    event_slug,
    nullif(event_type, '') as event_type,
    nullif(trim(event_name), '') as event_name,
    nullif(date_range_raw, '') as date_range_raw,
    try_cast(start_date as date) as start_date,
    try_cast(end_date as date) as end_date,
    case
        when lower(cast(is_live as varchar)) in ('true', 'yes', '1') then true
        when lower(cast(is_live as varchar)) in ('false', 'no', '0') then false
        else null
    end as is_live
from {{ ref('titansdb_events') }}
