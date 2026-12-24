{{ config(enabled=env_var('TCO_SCENARI_ATTIVI', 'false') == 'true') }}

select *
from {{ ref('WK_SCENARIO_CONTROLLO') }}
where DE_MOTIVO_SCARTO is not null
