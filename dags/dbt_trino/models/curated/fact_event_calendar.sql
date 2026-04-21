{{ config(materialized='table') }}

select
    snapshot_ts_utc,
    event_slug,
    event_type,
    event_name,
    date_range_raw,
    start_date,
    end_date,
    is_live,
    case
        when start_date is not null and end_date is not null
            then date_diff('day', start_date, end_date) + 1
        else null
    end as duration_days
from {{ ref('stg_titansdb_events') }}
