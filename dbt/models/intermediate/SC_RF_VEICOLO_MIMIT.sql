select *
from {{ ref('WK_VEICOLO_MIMIT') }}
where DE_MOTIVO_SCARTO is not null
